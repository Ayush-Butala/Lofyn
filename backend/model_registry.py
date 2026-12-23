"""Local Ollama model discovery and persistent default model selection."""
from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path

import requests
from backend.operations import current_operation, cancellable_request

ROOT = Path(__file__).resolve().parent.parent
SETTINGS_PATH = ROOT / "data" / "lofyn_settings.json"
CATALOG_PATH = ROOT / "installer" / "model_catalog.json"
OLLAMA_BASE = "http://127.0.0.1:11434"
EMBEDDING_TAG = "nomic-embed-text"

# Cache model capabilities, not the list of installed models. A changed digest
# or model size invalidates the entry; TTL handles metadata changes.
_CAPABILITY_CACHE: dict[tuple[str, str, int], tuple[float, bool]] = {}
_CACHE_TTL = 120


class ModelRegistryError(RuntimeError):
    pass


def local_session() -> requests.Session:
    """Never route local model API requests through environment proxies."""
    session = requests.Session()
    session.trust_env = False
    return session


def request_json(method: str, route: str, *, payload=None, timeout=10) -> dict:
    try:
        if current_operation.get() is not None:
            response = cancellable_request(method, OLLAMA_BASE + route, json=payload, timeout=timeout)
        else:
            with local_session() as session:
                response = session.request(
                    method, OLLAMA_BASE + route, json=payload, timeout=timeout,
                    allow_redirects=False,
                )
        response.raise_for_status()
        if response.status_code != 200:
            raise ModelRegistryError(f"Ollama returned HTTP {response.status_code}.")
        result = response.json()
        if not isinstance(result, dict):
            raise ModelRegistryError("Unexpected Ollama response format.")
        if result.get("error"):
            raise ModelRegistryError(str(result["error"]))
        return result
    except (requests.RequestException, ValueError) as exc:
        raise ModelRegistryError(f"Ollama local API request failed: {exc}") from exc


def installed_model_entries() -> list[dict]:
    result = request_json("GET", "/api/tags")
    models = result.get("models")
    if not isinstance(models, list):
        raise ModelRegistryError("Ollama returned an invalid model list.")
    return [
        dict(model, name=model["name"])
        for model in models
        if isinstance(model, dict)
        and isinstance(model.get("name"), str)
        and model["name"]
    ]


def installed_names() -> set[str]:
    return {entry["name"] for entry in installed_model_entries()}


def is_embedding_model(name: str) -> bool:
    return name.split("/")[-1].split(":")[0].lower() == EMBEDDING_TAG


def looks_remote(entry: dict) -> bool:
    name = str(entry.get("name") or entry.get("model") or "").lower()
    tag = name.rsplit(":", 1)[-1]
    return bool(
        entry.get("remote_host") or entry.get("remote_model")
        or tag == "cloud" or tag.endswith("-cloud") or name.endswith(":cloud")
    )


def is_chat_capable(entry: dict) -> bool:
    name = entry["name"]
    if is_embedding_model(name) or looks_remote(entry):
        return False
    size = entry.get("size")
    if not isinstance(size, int) or size <= 0:
        return False
    digest = entry.get("digest")
    key = (name, str(digest or ""), size)
    now = time.monotonic()
    cached = _CAPABILITY_CACHE.get(key) if digest else None
    if cached and now - cached[0] < _CACHE_TTL:
        return cached[1]
    data = request_json("POST", "/api/show", payload={"model": name})
    caps = data.get("capabilities")
    if not isinstance(caps, list):
        raise ModelRegistryError(
            f"Ollama did not report capabilities for {name}. Update Ollama if needed."
        )
    allowed = "completion" in caps and not looks_remote(dict(data, name=name))
    if digest:
        if len(_CAPABILITY_CACHE) >= 256:
            _CAPABILITY_CACHE.clear()
        _CAPABILITY_CACHE[key] = (now, allowed)
    return allowed


def list_local_chat_models() -> list[dict]:
    available, failures = [], []
    for entry in installed_model_entries():
        try:
            if is_chat_capable(entry):
                available.append({"name": entry["name"], "size": entry["size"]})
        except ModelRegistryError as exc:
            failures.append(str(exc))
    if not available and failures:
        raise ModelRegistryError(f"No local chat model could be verified: {failures[0]}")
    return available


def read_settings(path: Path = SETTINGS_PATH) -> dict:
    if not path.exists():
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
        if isinstance(value, dict):
            return value
    except (OSError, ValueError):
        pass
    return {}


def preferred_model(models: list[dict], *, fallback="qwen2.5:1.5b",
                    settings_path: Path = SETTINGS_PATH) -> str | None:
    names = {model["name"] for model in models}
    configured = read_settings(settings_path).get("default_model")
    if isinstance(configured, str) and configured in names:
        return configured
    if fallback in names:
        return fallback
    if "qwen2.5:3b" in names:
        return "qwen2.5:3b"
    if models:
        return min(models, key=lambda entry: (entry["size"], entry["name"]))["name"]
    return None


def save_model_settings(selected: list[str], default: str, path: Path = SETTINGS_PATH) -> None:
    if not selected or default not in selected:
        raise ValueError("Default model must be one of the selected chat models.")
    existing = read_settings(path)
    if path.exists() and not existing:
        # Distinguish valid empty JSON object from an unreadable/corrupt file.
        try:
            raw = json.loads(path.read_text(encoding="utf-8-sig"))
            if not isinstance(raw, dict):
                raise ValueError("Settings must contain a JSON object.")
        except (OSError, ValueError) as exc:
            raise ModelRegistryError(f"Cannot safely update existing settings: {exc}") from exc
    existing.update({"default_model": default, "selected_models": selected})
    path.parent.mkdir(parents=True, exist_ok=True)
    # Same-directory temporary file, then atomic replacement.
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent,
            prefix=".lofyn-settings-", suffix=".tmp", delete=False,
        ) as handle:
            temp_path = Path(handle.name)
            json.dump(existing, handle, indent=2)
            handle.write("\n")
        os.replace(temp_path, path)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()
