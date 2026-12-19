"""Read-only interpreter and dependency checks shared by Lofyn installers."""
from __future__ import annotations

import argparse
import importlib
import importlib.metadata
import json
import platform
import re
import struct
import sys
from pathlib import Path

PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)\s*==\s*([^\s;#]+)$")
IMPORTS = (
    "sqlite3", "fastapi", "uvicorn", "pydantic", "requests",
    "numpy", "chromadb", "onnxruntime", "fitz", "docx", "pptx",
    "openpyxl", "python_multipart", "webview","rank_bm25",
)


def read_pins(path: Path) -> dict[str, str]:
    pins: dict[str, str] = {}
    for lineno, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = PIN.fullmatch(line)
        if not match:
            raise ValueError(
                f"{path.name}:{lineno}: expected a pinned package (name==version). "
                "Review this file before using the installer."
            )
        name, version = match.groups()
        normalized = re.sub(r"[-_.]+", "-", name).lower()
        if normalized in pins:
            raise ValueError(f"Duplicate requirement: {name}")
        pins[normalized] = version
    if not pins:
        raise ValueError("requirements.txt is empty.")
    return pins


def check_requirements(path: Path) -> dict:
    pins = read_pins(path)
    missing, mismatches = [], []
    for name, wanted in pins.items():
        try:
            actual = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            missing.append({"name": name, "required": wanted})
            continue
        if actual != wanted:
            mismatches.append({"name": name, "required": wanted, "installed": actual})
    return {
        "required_count": len(pins),
        "missing": missing,
        "mismatches": mismatches,
        "matches": not missing and not mismatches,
    }


def check_imports() -> dict:
    failures = []
    for name in IMPORTS:
        try:
            importlib.import_module(name)
        except Exception as exc:
            failures.append({"module": name, "error": f"{type(exc).__name__}: {exc}"})
    return {"import_count": len(IMPORTS), "failures": failures, "passed": not failures}


def verify_backend() -> int:
    """Verify the real installed entry point with the selected interpreter."""
    import traceback

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    try:
        module = importlib.import_module("backend.api")
        if not callable(getattr(module, "app", None)):
            raise RuntimeError("backend.api.app is not callable")
    except Exception:
        traceback.print_exc()
        return 1
    print("PASS: Installed backend entry point imported successfully.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--requirements", type=Path)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--backend", action="store_true")
    args = parser.parse_args()
    if args.backend:
        return verify_backend()
    data = {
        "executable": sys.executable,
        "prefix": sys.prefix,
        "base_prefix": sys.base_prefix,
        "is_venv": sys.prefix != sys.base_prefix,
        "version": platform.python_version(),
        "major": sys.version_info.major,
        "minor": sys.version_info.minor,
        "bits": struct.calcsize("P") * 8,
        "machine": platform.machine(),
    }
    try:
        if args.requirements:
            data["dependencies"] = check_requirements(args.requirements)
        if args.smoke:
            # Capture third-party import chatter to keep stdout valid JSON.
            import contextlib
            with contextlib.redirect_stdout(sys.stderr):
                data["smoke"] = check_imports()
    except (OSError, ValueError) as exc:
        data["error"] = str(exc)
        print(json.dumps(data))
        return 2
    print(json.dumps(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
