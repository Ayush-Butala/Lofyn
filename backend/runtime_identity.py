"""Identity shared by the local API and desktop launcher."""
import hashlib
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def installation_id(root=ROOT):
    normalized = os.path.normcase(str(Path(root).resolve()))
    return hashlib.sha256(os.fsencode(normalized)).hexdigest()
