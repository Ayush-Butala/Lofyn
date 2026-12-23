"""Cancellation tests: local simulated HTTP, no Ollama/model downloads."""
import asyncio
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.operations import (
    Operation, OperationCancelled, OperationMiddleware, OperationRegistry,
    check_cancelled, current_operation, interruptible, progress, registry,
    _local_request,
)


class RegistryTests(unittest.TestCase):
    def test_stop_before_request(self):
        reg = OperationRegistry()
        op = reg.reserve()
        reg.cancel(op.id)
        with self.assertRaises(OperationCancelled):
            reg.claim(op.id)
        self.assertFalse(reg.operations)

    def test_stop_only_targets_matching_request(self):
        reg = OperationRegistry()
        a, b = reg.claim(), reg.claim()
        reg.cancel(a.id)
        self.assertTrue(a.cancelled.is_set())
        self.assertFalse(b.cancelled.is_set())
        reg.finish(a)
        self.assertEqual(reg.cancel(a.id)["status"], "finished")

    def test_shutdown_cancels_and_rejects_new_work(self):
        reg = OperationRegistry()
        a, b = reg.claim(), reg.reserve()
        reg.shutdown()
        self.assertTrue(a.cancelled.is_set() and b.cancelled.is_set())
        with self.assertRaises(OperationCancelled):
            reg.claim()
        reg.finish(a)
        reg.reopen()
        self.assertFalse(reg.claim().cancelled.is_set())

    def test_single_use_reservation(self):
        reg = OperationRegistry()
        op = reg.reserve()
        self.assertIs(reg.claim(op.id), op)
        with self.assertRaises(Exception):
            reg.claim(op.id)
        reg.finish(op)
        with self.assertRaises(Exception):
            reg.claim(op.id)


class TransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_cancel_inflight_task_waits_for_cleanup(self):
        op = Operation()
        entered = asyncio.Event()
        cleaned = asyncio.Event()

        async def work():
            entered.set()
            try:
                await asyncio.sleep(60)
            finally:
                cleaned.set()

        pending = asyncio.create_task(interruptible(work(), op))
        await asyncio.wait_for(entered.wait(), 2)
        op.cancelled.set()
        with self.assertRaises(OperationCancelled):
            await asyncio.wait_for(pending, 2)
        self.assertTrue(cleaned.is_set())

    async def test_local_request_returns_complete_response(self):
        async def handler(reader, writer):
            try:
                header = await reader.readuntil(b"\r\n\r\n")
                length = next((int(line.split(b":", 1)[1]) for line in header.split(b"\r\n")
                               if line.lower().startswith(b"content-length:")), 0)
                await reader.readexactly(length)
                body = b'{"done":true}'
                writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: " +
                             str(len(body)).encode() + b"\r\nConnection: close\r\n\r\n" + body)
                await writer.drain()
            finally:
                writer.close()
                await writer.wait_closed()
        server = await asyncio.start_server(handler, "127.0.0.1", 0)
        try:
            port = server.sockets[0].getsockname()[1]
            response = await _local_request(Operation(), "POST",
                f"http://127.0.0.1:{port}/api/chat", json={"model": "test"}, timeout=3)
            self.assertEqual(response.json(), {"done": True})
        finally:
            server.close()
            await server.wait_closed()

    async def test_local_socket_is_closed_before_reply(self):
        # A real listening loopback server withholds its reply for a long time.
        # Cancellation must close the connection rather than wait for a timeout.
        received, disconnected = asyncio.Event(), asyncio.Event()
        async def handler(reader, writer):
            try:
                header = await reader.readuntil(b"\r\n\r\n")
                length = next((int(line.split(b":", 1)[1]) for line in header.split(b"\r\n")
                               if line.lower().startswith(b"content-length:")), 0)
                await reader.readexactly(length)
                received.set()
                if not await reader.read(1):
                    disconnected.set()
            finally:
                writer.close()
                await writer.wait_closed()
        server = await asyncio.start_server(handler, "127.0.0.1", 0)
        try:
            port = server.sockets[0].getsockname()[1]
            op = Operation()
            task = asyncio.create_task(_local_request(
                op, "POST", f"http://127.0.0.1:{port}/api/chat",
                json={"model": "test"}, timeout=60,
            ))
            await asyncio.wait_for(received.wait(), 3)
            op.cancelled.set()
            with self.assertRaises(OperationCancelled):
                await asyncio.wait_for(task, 3)
            await asyncio.wait_for(disconnected.wait(), 3)
        finally:
            server.close()
            await server.wait_closed()


class MiddlewareTests(unittest.TestCase):
    def setUp(self):
        registry.reopen()
        self.started = threading.Event()
        self.cleaned = threading.Event()
        app = FastAPI()
        app.add_middleware(OperationMiddleware)

        @app.post("/api/chat")
        def chat():
            self.started.set()
            try:
                progress("Test operation", file_label="1/2: file.txt")
                while True:
                    check_cancelled()
                    time.sleep(0.01)
            finally:
                self.cleaned.set()

        @app.post("/reserve")
        def reserve():
            return registry.reserve().snapshot()

        @app.post("/cancel/{identifier}")
        def cancel(identifier: str):
            return registry.cancel(identifier)

        self.app = app

    def test_sync_worker_cancellation_and_cleanup(self):
        with TestClient(self.app) as client, ThreadPoolExecutor(1) as executor:
            op = client.post("/reserve").json()["id"]
            pending = executor.submit(client.post, "/api/chat",
                                      headers={"X-Lofyn-Operation": op}, json={})
            try:
                self.assertTrue(self.started.wait(2))
                self.assertIn("1/2: file.txt", registry.status(op)["progress"])
                self.assertEqual(client.post("/cancel/" + op).json()["status"], "stopping")
                response = pending.result(timeout=3)
                self.assertEqual(response.status_code, 409)
                self.assertEqual(response.json()["detail"], "Operation cancelled.")
                self.assertTrue(self.cleaned.is_set())
                self.assertEqual(registry.cancel(op)["status"], "finished")
            finally:
                registry.cancel(op)

    def test_close_cancels_untagged_legacy_request(self):
        with TestClient(self.app) as client, ThreadPoolExecutor(1) as executor:
            pending = executor.submit(client.post, "/api/chat", json={})
            try:
                self.assertTrue(self.started.wait(2))
                registry.shutdown()
                self.assertEqual(pending.result(timeout=3).status_code, 409)
                self.assertTrue(self.cleaned.is_set())
            finally:
                registry.shutdown()
                registry.reopen()

    def test_cancel_before_body(self):
        with TestClient(self.app) as client:
            op = client.post("/reserve").json()["id"]
            client.post("/cancel/" + op)
            response = client.post("/api/chat", headers={"X-Lofyn-Operation": op}, json={})
            self.assertEqual(response.status_code, 409)
            self.assertFalse(self.started.is_set())


if __name__ == "__main__":
    unittest.main()
