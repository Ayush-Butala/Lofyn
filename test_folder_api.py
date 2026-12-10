import requests
import tempfile
from pathlib import Path
from contextlib import ExitStack
import json


BASE_URL = "http://127.0.0.1:8000"
CONVERSATION_ID = 25


sample_files = {
    "Test_Project/main.py":
        "from src.utils import add\nprint(add(5, 3))",

    "Test_Project/README.md":
        "# Test Project\nA simple Python calculator.",

    "Test_Project/src/utils.py":
        "def add(a, b):\n    return a + b",

    "Test_Project/.env":
        "TEST_VALUE=placeholder"
}


with tempfile.TemporaryDirectory() as temp_dir:

    root = Path(temp_dir)

    for relative_path, content in sample_files.items():

        file_path = root / relative_path

        file_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        file_path.write_text(
            content,
            encoding="utf-8"
        )

    with ExitStack() as stack:

        files = []
        data = [
            ("folder_name", "Test_Project")
        ]

        for relative_path in sample_files:

            file_path = root / relative_path

            opened_file = stack.enter_context(
                open(file_path, "rb")
            )

            files.append((
                "files",
                (
                    file_path.name,
                    opened_file,
                    "application/octet-stream"
                )
            ))

            data.append((
                "relative_paths",
                relative_path
            ))

        response = requests.post(
            f"{BASE_URL}/api/conversations/"
            f"{CONVERSATION_ID}/folders",
            files=files,
            data=data,
            timeout=300
        )

        print("Status code:", response.status_code)

        result = response.json()

        print(json.dumps(result, indent=4))

        response.raise_for_status()

        assert result["success"] is True

        folder = result["folder"]

        assert folder["status"] == "ready"
        assert folder["total_files"] == 4
        assert folder["successful_count"] == 3
        assert folder["failed_count"] == 0
        assert folder["skipped_count"] == 1

        print("\nAll folder upload API tests passed.")