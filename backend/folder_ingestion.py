import uuid
from pathlib import Path
from backend.operations import OperationCancelled, check_cancelled, progress

from backend.database import (
    add_document,
    update_document_status,
    get_folder,
    update_folder_status
)

from backend.rag import (
    index_document,
    delete_document_vectors
)

from backend.folder_processor import prepare_folder_files


def ingest_folder(folder_id, conversation_id, files):

    folder = get_folder(folder_id)

    if folder is None:
        raise ValueError("Folder does not exist.")

    if folder["conversation_id"] != conversation_id:
        raise ValueError(
            "Folder belongs to a different conversation."
        )

    if folder["status"] != "uploading":
        raise ValueError("Folder is not awaiting ingestion.")

    prepared = prepare_folder_files(
        [file["relative_path"] for file in files]
    )

    file_lookup = {}

    for file in files:
        file_lookup.setdefault(
            file["relative_path"],
            file["stored_path"]
        )

    successful_files = []
    failed_files = []

    for number, file in enumerate(prepared["included_files"], 1):
        progress("Preparing file", file_label=f"{number}/{prepared['included_count']}: {file['relative_path']}")

        document_id = str(uuid.uuid4())

        stored_path = file_lookup[file["original_path"]]

        record_created = False

        try:
            if not Path(stored_path).is_file():
                raise ValueError("Stored file does not exist.")

            add_document(
                document_id=document_id,
                conversation_id=conversation_id,
                filename=file["filename"],
                stored_path=str(stored_path),
                file_type=file["file_type"],
                folder_id=folder_id,
                relative_path=file["relative_path"]
            )

            record_created = True

            result = index_document(
                file_path=stored_path,
                file_type=file["file_type"],
                document_id=document_id,
                conversation_id=conversation_id,
                filename=file["filename"],
                folder_id=folder_id,
                relative_path=file["relative_path"]
            )

            check_cancelled()
            update_document_status(
                document_id,
                "ready"
            )

            successful_files.append({
                "document_id": document_id,
                "relative_path": file["relative_path"],
                "chunks_created": result["chunks_created"]
            })

        except OperationCancelled:
            if record_created:
                # A cancelled file is never exposed as ready. Retain the record
                # and source so the user can remove it normally.
                update_document_status(document_id, "cancelled")
                try:
                    delete_document_vectors(document_id)
                except Exception:
                    update_document_status(document_id, "failed")
                    raise
            raise

        except Exception as error:

            if record_created:
                update_document_status(
                    document_id,
                    "failed"
                )

                delete_document_vectors(document_id)

            failed_files.append({
                "relative_path": file["relative_path"],
                "error": str(error)
            })

    if not successful_files:
        status = "failed"

    elif failed_files:
        status = "partial"

    else:
        status = "ready"

    update_folder_status(folder_id, status)

    return {
        "folder_id": folder_id,
        "status": status,
        "total_files": prepared["total_files"],
        "successful_count": len(successful_files),
        "failed_count": len(failed_files),
        "skipped_count": prepared["skipped_count"],
        "successful_files": successful_files,
        "failed_files": failed_files,
        "skipped_files": prepared["skipped_files"]
    }