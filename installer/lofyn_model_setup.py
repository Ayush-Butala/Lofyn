"""Plan or install explicitly chosen local Lofyn models. Cross-platform core."""
from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import requests
from backend import model_registry as registry


def load_catalog() -> dict:
    data = json.loads(registry.CATALOG_PATH.read_text(encoding="utf-8-sig"))
    if data.get("SchemaVersion") != 1 or data["Embedding"]["Tag"] != registry.EMBEDDING_TAG:
        raise ValueError("Unsupported Lofyn model catalogue.")
    return data


def embedding_present(names: set[str]) -> bool:
    return registry.EMBEDDING_TAG in names or registry.EMBEDDING_TAG + ":latest" in names


def prepare_plan(catalog: dict, selected: list[str], default: str,
                 names: set[str], ram_gib: float) -> dict:
    if not math.isfinite(ram_gib) or ram_gib <= 0:
        raise ValueError("Detected RAM is invalid.")
    if not selected or len(set(selected)) != len(selected):
        raise ValueError("Select at least one chat model, without duplicates.")
    if default not in selected:
        raise ValueError("Default model must be selected.")
    options = {model["Tag"]: model for model in catalog["Models"]}
    missing = []
    for tag in selected:
        if tag not in options:
            raise ValueError(f"Unknown model catalogue tag: {tag}")
        if tag not in names:
            if ram_gib < float(options[tag]["MinRamGiB"]):
                raise ValueError(f"{tag} exceeds the installer RAM recommendation.")
            missing.append({
                "tag": tag,
                "size_gb": float(options[tag]["SizeGB"]),
            })
    if not embedding_present(names):
        entry = catalog["Embedding"]
        missing.insert(0, {"tag": entry["Tag"], "size_gb": float(entry["SizeGB"])})
    return {
        "selected_models": selected,
        "default_model": default,
        "missing_models": missing,
        "download_gb": round(sum(model["size_gb"] for model in missing), 3),
    }


def ensure_free_space(model_dir: Path, download_gb: float) -> None:
    if download_gb <= 0:
        return
    path = model_dir
    while not path.exists() and path.parent != path:
        path = path.parent
    # Catalogue sizes are estimates; allow 10% plus 1 GiB headroom.
    needed = int(download_gb * 1_000_000_000 * 1.1 + 1024**3)
    free = shutil.disk_usage(path).free
    if free < needed:
        raise ValueError(
            f"Insufficient model storage: {free / 1024**3:.2f} GiB free; "
            f"estimated {needed / 1024**3:.2f} GiB needed including headroom."
        )


def pull_model(tag: str) -> None:
    print(f"Downloading {tag}...", flush=True)
    last_update = 0.0
    success = False
    try:
        with registry.local_session() as session:
            with session.post(
                registry.OLLAMA_BASE + "/api/pull",
                json={"model": tag, "stream": True, "insecure": False},
                stream=True, timeout=(5, 180), allow_redirects=False,
            ) as response:
                response.raise_for_status()
                if response.status_code != 200:
                    raise registry.ModelRegistryError(f"Pull returned HTTP {response.status_code}.")
                for line in response.iter_lines():
                    if not line:
                        continue
                    update = json.loads(line)
                    if not isinstance(update, dict):
                        raise registry.ModelRegistryError('Invalid download status response.')
                    if update.get("error"):
                        raise registry.ModelRegistryError(str(update["error"]))
                    status = str(update.get("status", "Downloading"))
                    if status == "success":
                        success = True
                        print(f"PASS: {tag} downloaded.", flush=True)
                    elif time.monotonic() - last_update >= 2:
                        total, completed = update.get("total"), update.get("completed")
                        if isinstance(total, (int, float)) and total > 0 and isinstance(completed, (int, float)):
                            print(f"  {status[:100]}: {completed / total * 100:.1f}% (current layer)", flush=True)
                        else:
                            print(f"  {status[:100]}", flush=True)
                        last_update = time.monotonic()
    except (requests.RequestException, ValueError) as exc:
        raise registry.ModelRegistryError(f"Download interrupted for {tag}: {exc}") from exc
    if not success:
        raise registry.ModelRegistryError(f"No successful completion reported for {tag}. Rerun model setup.")


def verify_embedding() -> int:
    response = registry.request_json(
        "POST", "/api/embed",
        payload={"model": registry.EMBEDDING_TAG, "input": "Lofyn setup verification", "keep_alive": 0},
        timeout=(5, 180),
    )
    vectors = response.get("embeddings")
    if not isinstance(vectors, list) or len(vectors) != 1:
        raise registry.ModelRegistryError("Embedding smoke test returned no vector.")
    vector = vectors[0]
    if not isinstance(vector, list) or not vector or not all(
        isinstance(value, (int, float)) and math.isfinite(value) for value in vector
    ):
        raise registry.ModelRegistryError("Embedding smoke test returned an invalid vector.")
    return len(vector)


def execute_plan(plan: dict, model_dir: Path, *, existing_only: bool) -> None:
    missing = plan["missing_models"]
    if existing_only and missing:
        raise ValueError("ExistingOnly blocked model downloads. Nothing downloaded or saved.")
    ensure_free_space(model_dir, plan["download_gb"])
    for item in missing:
        tag = item["tag"]
        names = registry.installed_names()
        present = embedding_present(names) if tag == registry.EMBEDDING_TAG else tag in names
        if present:
            print(f"Reuse: {tag}")
            continue
        pull_model(tag)

    names = registry.installed_names()
    if not embedding_present(names):
        raise registry.ModelRegistryError("Required embedding model is missing.")
    if not set(plan["selected_models"]) <= names:
        raise registry.ModelRegistryError("Some selected models are not installed.")
    # Capability verification is deliberately not a full accuracy benchmark.
    available = {model["name"] for model in registry.list_local_chat_models()}
    if not set(plan["selected_models"]) <= available:
        raise registry.ModelRegistryError("Some selected models do not support verified local chat.")
    dimensions = verify_embedding()
    registry.save_model_settings(plan["selected_models"], plan["default_model"])
    print(f"PASS: Selected chat models available; embedding vector has {dimensions} dimensions.")
    print(f"Default model saved: {plan['default_model']}")
    print("ALL MODEL SETUP CHECKS PASSED")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", action="append", required=True)
    parser.add_argument("--default", required=True)
    parser.add_argument("--ram-gib", required=True, type=float)
    parser.add_argument("--model-dir", required=True, type=Path)
    parser.add_argument("--install", action="store_true")
    parser.add_argument("--existing-only", action="store_true")
    args = parser.parse_args()
    try:
        if args.existing_only and not args.install:
            raise ValueError("--existing-only requires --install.")
        catalog = load_catalog()
        plan = prepare_plan(catalog, args.model, args.default, registry.installed_names(), args.ram_gib)
        print("\n========== LOFYN MODEL PLAN ==========")
        print(json.dumps(plan, indent=2))
        print(f"Model storage location (estimated): {args.model_dir}")
        if args.install:
            execute_plan(plan, args.model_dir, existing_only=args.existing_only)
        else:
            print("PLAN ONLY: no model downloads or settings changes.")
        return 0
    except (OSError, ValueError, registry.ModelRegistryError) as exc:
        print(f"MODEL SETUP FAILED: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Model setup cancelled. Existing models were not removed. Rerun to resume.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
