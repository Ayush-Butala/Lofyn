"""Cooperative cancellation for local chat and ingestion requests.

A reservation lets Stop win even before the request body reaches FastAPI.
Cancellation is scoped to one request; never stop the shared Ollama process.
"""
from __future__ import annotations

import asyncio
from contextvars import ContextVar
from dataclasses import dataclass, field
import re
import threading
import time
import uuid

import httpx
from fastapi import HTTPException
from starlette.responses import JSONResponse


class OperationCancelled(HTTPException):
    def __init__(self):
        super().__init__(status_code=409, detail="Operation cancelled.")


@dataclass
class Operation:
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    cancelled: threading.Event = field(default_factory=threading.Event)
    created: float = field(default_factory=time.monotonic)
    running: bool = False
    label: str = "Preparing request"
    file_label: str = ""
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def progress(self, label, file_label=None):
        with self.lock:
            if file_label is not None:
                self.file_label = file_label
            self.label = label

    def snapshot(self):
        with self.lock:
            return {
                "id": self.id,
                "status": "stopping" if self.cancelled.is_set() else
                          "running" if self.running else "pending",
                "progress": " · ".join(filter(None, (self.file_label, self.label))),
            }


current_operation: ContextVar[Operation | None] = ContextVar("lofyn_operation", default=None)


class OperationRegistry:
    def __init__(self):
        self.lock = threading.Lock()
        self.operations: dict[str, Operation] = {}
        self.closing = False

    def _prune(self):
        now = time.monotonic()
        for key, op in list(self.operations.items()):
            if not op.running and now - op.created > 120:
                del self.operations[key]

    def reserve(self):
        with self.lock:
            self._prune()
            if self.closing:
                raise HTTPException(503, "Lofyn is closing.")
            if len(self.operations) >= 128:
                raise HTTPException(429, "Too many pending operations.")
            op = Operation()
            self.operations[op.id] = op
            return op

    def claim(self, identifier=None):
        with self.lock:
            self._prune()
            if self.closing:
                raise OperationCancelled()
            if identifier is None:
                if len(self.operations) >= 128:
                    raise HTTPException(429, "Too many pending operations.")
                op = Operation()
                self.operations[op.id] = op
            else:
                op = self.operations.get(identifier)
                if op is None or op.running:
                    raise HTTPException(409, "Operation expired or already started.")
            if op.cancelled.is_set():
                self.operations.pop(op.id, None)
                raise OperationCancelled()
            op.running = True
            return op

    def finish(self, op):
        with self.lock:
            if self.operations.get(op.id) is op:
                self.operations.pop(op.id)

    def status(self, identifier):
        with self.lock:
            self._prune()
            op = self.operations.get(identifier)
            if op is None:
                raise HTTPException(404, "Operation is no longer active.")
            return op.snapshot()

    def cancel(self, identifier):
        with self.lock:
            self._prune()
            op = self.operations.get(identifier)
            if op is None:
                # A completed request may win the race with Stop.
                return {"status": "finished"}
            op.cancelled.set()
            return op.snapshot()

    def shutdown(self):
        with self.lock:
            self.closing = True
            for op in self.operations.values():
                op.cancelled.set()

    def reopen(self):
        with self.lock:
            self.closing = False


registry = OperationRegistry()


def check_cancelled():
    op = current_operation.get()
    if op is not None and op.cancelled.is_set():
        raise OperationCancelled()


def progress(label, *, file_label=None):
    check_cancelled()
    op = current_operation.get()
    if op is not None:
        op.progress(label, file_label)


async def interruptible(awaitable, op):
    """Cancel async I/O (and await its cleanup) when the operation is stopped."""
    task = asyncio.ensure_future(awaitable)
    try:
        while True:
            if op.cancelled.is_set():
                raise OperationCancelled()
            done, _ = await asyncio.wait({task}, timeout=0.1)
            if done:
                if op.cancelled.is_set():
                    raise OperationCancelled()
                return task.result()
    finally:
        if not task.done():
            task.cancel()
        # Retrieve exceptions too, including on a simultaneous cancellation.
        await asyncio.gather(task, return_exceptions=True)


async def _local_request(op, method, url, *, json, timeout):
    async with httpx.AsyncClient(trust_env=False, follow_redirects=False, timeout=timeout) as client:
        return await interruptible(client.request(method, url, json=json), op)


def cancellable_request(method, url, *, json=None, timeout=120):
    """Synchronous adapter for existing requests-based backend code."""
    import requests
    op = current_operation.get()
    if op is None:
        return requests.request(method, url, json=json, timeout=timeout)
    check_cancelled()
    try:
        result = asyncio.run(_local_request(op, method, url, json=json, timeout=timeout))
    except httpx.TimeoutException as exc:
        raise requests.Timeout(str(exc)) from exc
    except httpx.RequestError as exc:
        raise requests.RequestException(str(exc)) from exc
    check_cancelled()
    response = requests.Response()
    response.status_code = result.status_code
    response._content = result.content
    response.headers.update(result.headers)
    response.url = str(result.url)
    response.encoding = result.encoding
    response.reason = result.reason_phrase
    return response


def ollama_post(original_post, url, *, json, timeout):
    # Direct library callers and existing unit tests retain their original
    # synchronous requests transport. HTTP operations receive cancellation.
    if current_operation.get() is None:
        return original_post(url, json=json, timeout=timeout)
    return cancellable_request("POST", url, json=json, timeout=timeout)


class OperationMiddleware:
    """Pure ASGI middleware: context propagates into FastAPI's sync workers."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "")
        if (scope["type"] != "http" or scope.get("method") != "POST"
                or not (path == "/api/chat" or re.fullmatch(
                    r"/api/conversations/[^/]+/(documents|folders)", path))):
            await self.app(scope, receive, send)
            return
        identifier = dict(scope.get("headers", [])).get(b"x-lofyn-operation")
        try:
            op = registry.claim(identifier.decode("ascii") if identifier is not None else None)
        except UnicodeDecodeError:
            await JSONResponse({"detail": "Invalid operation identifier."}, status_code=400)(scope, receive, send)
            return
        except HTTPException as exc:
            await JSONResponse({"detail": exc.detail}, status_code=exc.status_code)(scope, receive, send)
            return
        token = current_operation.set(op)

        async def receive_body():
            return await interruptible(receive(), op)

        try:
            await self.app(scope, receive_body, send)
        finally:
            current_operation.reset(token)
            registry.finish(op)
