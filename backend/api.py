from backend.document_processor import SUPPORTED_FILE_TYPES
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from pathlib import Path
import requests
import uuid
from backend import model_registry
from backend.runtime_identity import installation_id
from backend.operations import (
    OperationCancelled, OperationMiddleware, registry, check_cancelled,
    progress, ollama_post,
)

from backend.folder_processor import prepare_folder_files
from backend.folder_ingestion import ingest_folder
from backend.project_structure import generate_project_structure
from backend.exact_retrieval import resolve_exact_retrieval
from backend.context_formatter import (
    format_document_context,
    format_source_availability,
)

from backend.source_validator import (
    validate_section_references
)

from backend.citation_normalizer import normalize_citations
from backend.response_quality import analyze_response_quality

from backend.token_utils import (
    estimate_tokens,
    estimate_messages_tokens,
)

from backend.context_manager import (
    build_adaptive_context_messages,
    build_continuation_tail_context,
)

from backend.follow_up import prepare_contextual_request

from backend.query_router import (
    QueryType,
    route_query,
    is_structure_query,
    has_ambiguous_file_reference,
    is_full_document_query,
    is_multi_document_query,
)

from backend.full_document import resolve_full_document, load_full_document
from backend.document_analyzer import analyze_document

from backend.prompts import (
    ASSISTANT_IDENTITY,
    GENERAL_CHAT_SYSTEM_PROMPT,
    ANSWER_QUALITY_RULES,
    EVIDENCE_GROUNDING_RULES,
    RAG_SYSTEM_RULES,
    EXACT_RETRIEVAL_RULES,
    HYBRID_RETRIEVAL_RULES,
    compose_system_prompt,
)

from backend.multi_document import (
    MultiDocumentStrategy,
    resolve_multi_documents,
    load_multi_documents,
    plan_multi_document_analysis,
    analyze_multi_documents_direct,
    analyze_multi_documents_targeted,
    analyze_multi_documents_comprehensive,
    build_multi_document_public_metadata,
)

from backend.database import (
    initialize_db,
    create_conversation,
    rename_conversation,
    MAX_CONVERSATION_TITLE_LENGTH,
    add_message,
    get_conversation,
    get_conversations,
    get_messages,
    delete_conversation,
    add_document,
    get_documents,
    get_document,
    update_document_status,
    delete_document_record,
    add_folder,
    get_folder,
    get_folders,
    get_folder_documents,
    update_folder_status,
    delete_folder_record,
)

from backend.rag import (
    index_document,
    delete_document_vectors,
    retrieve_hybrid_chunks,
)

app = FastAPI(title="Lofyn API")
app.add_middleware(OperationMiddleware)


@app.post("/api/operations")
def reserve_operation():
    return registry.reserve().snapshot()


@app.get("/api/operations/{operation_id}")
def operation_status(operation_id: str):
    return registry.status(operation_id)


@app.post("/api/operations/{operation_id}/cancel")
def cancel_operation(operation_id: str):
    return registry.cancel(operation_id)


def save_chat_message(*args, **kwargs):
    check_cancelled()
    return add_message(*args, **kwargs)


BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

app.mount(
    "/static",
    StaticFiles(directory=str(FRONTEND_DIR)),
    name="static"
)

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "qwen2.5:1.5b"

DOCUMENT_DIR = BASE_DIR / "data" / "documents"
DOCUMENT_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILE_SIZE = 25 * 1024 * 1024  # 25 MB
MAX_FOLDER_SIZE = 100 * 1024 * 1024  # 100 MB
MAX_FOLDER_FILES = 100
MAX_SUBMITTED_FILES = 500

# Model context configuration.
CHAT_CONTEXT_WINDOW = 4096
CHAT_SAFETY_MARGIN = 256

# Maximum previous conversation turns for RAG.
RAG_HISTORY_MAX_TURNS = 1

def calculate_generation_budget(
    retrieval_mode: str,
    retrieved_chunks: list[dict]
) -> int:
    """Choose an output token budget based on retrieved content."""

    if retrieval_mode == "exact" and retrieved_chunks:

        section_keys = set()

        for chunk in retrieved_chunks:

            document_id = chunk["document_id"]

            if chunk.get("page_number") is not None:
                section = ("page", chunk["page_number"])

            elif chunk.get("slide_number") is not None:
                section = ("slide", chunk["slide_number"])

            elif chunk.get("cell_number") is not None:
                section = ("cell", chunk["cell_number"])

            else:
                section = ("file", document_id)

            section_keys.add((document_id, section))

        section_count = len(section_keys)

        return min(
            1024,
            max(512, section_count * 256)
        )

    if retrieval_mode == "hybrid" and retrieved_chunks:
        return 768

    return 768

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=20000)
    conversation_id: int | None = None
    model: str | None = None
    folder_id: str | None = None


class RenameConversationRequest(BaseModel):
    title: str = Field(min_length=1, max_length=MAX_CONVERSATION_TITLE_LENGTH)


class ChatResponse(BaseModel):
    response: str
    conversation_id: int
    analysis: dict | None = None


def validate_selected_model(request: ChatRequest) -> str:
    try:
        models = model_registry.list_local_chat_models()
    except model_registry.ModelRegistryError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    selected_model = request.model or model_registry.preferred_model(
        models, fallback=MODEL_NAME
    )
    if not selected_model or selected_model not in {model["name"] for model in models}:
        raise HTTPException(
            status_code=400,
            detail="The requested model is not installed or verified for local chat. Refresh models."
        )
    return selected_model

def execute_multi_document_analysis(
    question: str,
    documents: list[dict],
    model: str,
    conversation_id: int,
    folder_id: str | None = None,
    selected_document_ids: list[str] | None = None,
) -> dict:
    """Select and execute the appropriate analysis strategy."""

    if selected_document_ids is None:
        selection = resolve_multi_documents(
            question=question,
            documents=documents,
            folder_id=folder_id
        )
    else:
        # Follow-ups have already resolved the precise document pair.
        # Revalidate their IDs against the current ready/folder scope.
        scoped = {
            doc["id"]: doc
            for doc in documents
            if doc.get("status") == "ready"
            and (folder_id is None or doc.get("folder_id") == folder_id)
        }
        if (
            len(selected_document_ids) != 2
            or len(set(selected_document_ids)) != 2
            or any(doc_id not in scoped for doc_id in selected_document_ids)
        ):
            return {
                "answer": (
                    "The previously referenced documents are not available "
                    "in the current scope. Please specify the documents."
                ),
                "analysis": None,
            }
        selection = {
            "message": None,
            "documents": [scoped[doc_id] for doc_id in selected_document_ids],
            "selection_mode": "follow_up",
        }

    if selection["message"] is not None:
        return {
            "answer": selection["message"],
            "analysis": None,
        }

    selected_documents = selection["documents"]

    loading_result = load_multi_documents(
        selected_documents
    )

    if not loading_result["can_analyze"]:

        failed_names = [
            document["source_name"]
            for document in loading_result[
                "failed_documents"
            ]
        ]

        answer = (
            "I could not load all selected documents "
            "for multi-document analysis."
        )

        if failed_names:

            answer += (
                "\n\n**Unavailable documents:**\n"
                + "\n".join(
                    f"- {name}"
                    for name in failed_names
                )
            )

        answer += (
            "\n\nPlease re-upload the unavailable "
            "documents or select a smaller collection."
        )

        return {
            "answer": answer,
            "analysis": None,
        }

    loaded_documents = loading_result["documents"]

    plan = plan_multi_document_analysis(
        question=question,
        documents=loaded_documents
    )

    if plan["requires_clarification"]:

        return {
            "answer": plan["message"],
            "analysis": None,
        }

    strategy = MultiDocumentStrategy(
        plan["strategy"]
    )

    print("\n========== MULTI-DOCUMENT PLAN ==========")

    print("STRATEGY:", strategy.value)

    print("OPERATION:", plan["operation"])

    print("DOCUMENTS:", len(loaded_documents))

    print(
        "ESTIMATED DOCUMENT TOKENS:",
        plan["estimated_document_tokens"]
    )

    print(
        "AVAILABLE DOCUMENT TOKENS:",
        plan["available_document_tokens"]
    )

    print("=========================================\n")

    if strategy == MultiDocumentStrategy.DIRECT_COMBINED:

        result = analyze_multi_documents_direct(
            question=question,
            documents=loaded_documents,
            model=model
        )

    elif strategy == MultiDocumentStrategy.TARGETED_RETRIEVAL:

        result = analyze_multi_documents_targeted(
            question=question,
            documents=loaded_documents,
            model=model,
            conversation_id=conversation_id,
            folder_id=folder_id
        )

    elif strategy == MultiDocumentStrategy.COMPREHENSIVE:

        result = analyze_multi_documents_comprehensive(
            question=question,
            documents=loaded_documents,
            model=model
        )

    else:

        raise ValueError(
            "Unsupported multi-document analysis strategy."
        )

    # Normalize citations before generating public metadata.
    result = {
        **result,
        "answer": normalize_citations(
            result["answer"]
        ),
    }

    metadata = build_multi_document_public_metadata(
        result
    )

    metadata["quality"] = analyze_response_quality(
        result["answer"]
    )

    metadata["selection_mode"] = selection[
        "selection_mode"
    ]

    metadata["plan"] = plan

    answer = result["answer"]

    if metadata["warnings"]:

        answer += (
            "\n\n**Analysis notices:**\n"
            + "\n".join(
                f"- {warning}"
                for warning in metadata["warnings"]
            )
        )

    return {
        "answer": answer,
        "analysis": metadata,
    }

@app.on_event("startup")
def startup():
    initialize_db()


@app.get("/")
def home():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "application": "Lofyn",
        "installation_id": installation_id(),
    }


@app.get("/api/models")
def list_models():
    try:
        models = model_registry.list_local_chat_models()
    except model_registry.ModelRegistryError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    return {
        "models": models,
        "default_model": model_registry.preferred_model(models, fallback=MODEL_NAME),
    }


@app.get("/api/conversations")
def list_conversations():
    return {"conversations": get_conversations()}


@app.post("/api/conversations")
def new_conversation():
    conversation_id = create_conversation()

    return {
        "id": conversation_id,
        "title": "New conversation"
    }


@app.patch("/api/conversations/{conversation_id}")
def update_conversation_title(conversation_id: int, request: RenameConversationRequest):
    try:
        conversation = rename_conversation(conversation_id, request.title)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))

    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")

    return {"conversation": conversation}


@app.get("/api/conversations/{conversation_id}/messages")
def list_messages(conversation_id: int):
    if get_conversation(conversation_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )

    return {
        "conversation_id": conversation_id,
        "messages": get_messages(conversation_id, include_analysis=True)
    }


# ---------------------------------------------------------
# DOCUMENT UPLOAD
# ---------------------------------------------------------

@app.post("/api/conversations/{conversation_id}/documents")
def upload_document(
    conversation_id: int,
    file: UploadFile = File(...)
):
    if get_conversation(conversation_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )

    check_cancelled()
    original_filename = Path(file.filename or "").name
    file_type = Path(original_filename).suffix.lower().lstrip(".")

    if file_type not in SUPPORTED_FILE_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: .{file_type}"
        )

    if not original_filename:
        raise HTTPException(
            status_code=400,
            detail="Invalid filename."
        )

    document_id = str(uuid.uuid4())

    conversation_dir = DOCUMENT_DIR / f"conversation_{conversation_id}"
    conversation_dir.mkdir(parents=True, exist_ok=True)

    stored_path = conversation_dir / f"{document_id}.{file_type}"

    total_size = 0
    record_created = False

    try:
        progress("Saving file", file_label=original_filename)
        # Save the uploaded file in chunks while enforcing the size limit.
        with open(stored_path, "wb") as destination:
            while True:
                check_cancelled()
                chunk = file.file.read(1024 * 1024)

                if not chunk:
                    break

                total_size += len(chunk)

                if total_size > MAX_FILE_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail="File exceeds the 25 MB upload limit."
                    )

                destination.write(chunk)

        if total_size == 0:
            raise HTTPException(
                status_code=400,
                detail="The uploaded file is empty."
            )

        check_cancelled()
        # Register the document in SQLite.
        add_document(
            document_id=document_id,
            conversation_id=conversation_id,
            filename=original_filename,
            stored_path=str(stored_path),
            file_type=file_type,
            status="uploading"
        )
        record_created = True

        # Extract, chunk, embed and store the document.
        try:
            result = index_document(
                file_path=stored_path,
                file_type=file_type,
                document_id=document_id,
                conversation_id=conversation_id,
                filename=original_filename
            )

            check_cancelled()
            update_document_status(document_id, "ready")

            return {
                "success": True,
                "document": {
                    **result,
                    "status": "ready"
                }
            }

        except Exception as error:
            # Remove any vectors created before indexing failed.
            cleanup_error = None

            try:
                delete_document_vectors(document_id)
            except Exception as cleanup_exception:
                cleanup_error = cleanup_exception

            cancelled = isinstance(error, OperationCancelled)
            update_document_status(document_id, "cancelled" if cancelled and cleanup_error is None else "failed")
            if cancelled and cleanup_error is None:
                raise

            detail = f"Document indexing failed: {error}"

            if cleanup_error:
                detail += f". Vector cleanup also failed: {cleanup_error}"

            raise HTTPException(
                status_code=500,
                detail=detail
            )

    except HTTPException:
        # Invalid or oversized uploads are removed.
        if not record_created:
            stored_path.unlink(missing_ok=True)
        raise

    except Exception as error:
        if not record_created:
            stored_path.unlink(missing_ok=True)

        raise HTTPException(
            status_code=500,
            detail=f"Document upload failed: {error}"
        )

    finally:
        file.file.close()


# ---------------------------------------------------------
# FOLDER UPLOAD
# ---------------------------------------------------------

@app.post("/api/conversations/{conversation_id}/folders")
def upload_folder(
    conversation_id: int,
    folder_name: str = Form(...),
    files: list[UploadFile] = File(...),
    relative_paths: list[str] = Form(...)
):
    folder_id = str(uuid.uuid4())

    saved_files = []
    folder_created = False
    ingestion_started = False

    try:
        if get_conversation(conversation_id) is None:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found."
            )

        folder_name = folder_name.strip()

        if (
            not folder_name
            or len(folder_name) > 255
            or folder_name in {".", ".."}
            or any(
                char in folder_name
                for char in ("/", "\\", ":", "\x00")
            )
        ):
            raise HTTPException(
                status_code=400,
                detail="Invalid folder name."
            )

        if len(files) != len(relative_paths):
            raise HTTPException(
                status_code=400,
                detail="Files and relative paths do not match."
            )

        if len(files) > MAX_SUBMITTED_FILES:
            raise HTTPException(
                status_code=413,
                detail="Too many submitted files."
            )

        prepared = prepare_folder_files(relative_paths)

        if prepared["included_count"] == 0:
            raise HTTPException(
                status_code=400,
                detail="No supported files found in the folder."
            )

        if prepared["included_count"] > MAX_FOLDER_FILES:
            raise HTTPException(
                status_code=413,
                detail="Folder exceeds the 100 eligible file limit."
            )

        # Match each original path with its uploaded file.
        file_lookup = {}

        for relative_path, uploaded_file in zip(
            relative_paths, files
        ):
            file_lookup.setdefault(
                relative_path,
                uploaded_file
            )

        conversation_dir = (
            DOCUMENT_DIR / f"conversation_{conversation_id}"
        )

        conversation_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        total_folder_size = 0

        # Save eligible files before starting indexing.
        for file_info in prepared["included_files"]:
            progress("Saving file", file_label=file_info["relative_path"])

            uploaded_file = file_lookup[
                file_info["original_path"]
            ]

            file_type = file_info["file_type"]

            stored_path = conversation_dir / (
                f"{uuid.uuid4()}.{file_type}"
            )

            saved_files.append({
                "relative_path": file_info["relative_path"],
                "stored_path": str(stored_path)
            })

            file_size = 0

            with open(stored_path, "wb") as destination:

                while True:
                    check_cancelled()

                    chunk = uploaded_file.file.read(
                        1024 * 1024
                    )

                    if not chunk:
                        break

                    file_size += len(chunk)
                    total_folder_size += len(chunk)

                    if file_size > MAX_FILE_SIZE:
                        raise HTTPException(
                            status_code=413,
                            detail=(
                                f"{file_info['relative_path']} "
                                "exceeds the 25 MB file limit."
                            )
                        )

                    if total_folder_size > MAX_FOLDER_SIZE:
                        raise HTTPException(
                            status_code=413,
                            detail=(
                                "Folder exceeds the "
                                "100 MB upload limit."
                            )
                        )

                    destination.write(chunk)

        check_cancelled()
        # Register the folder after upload validation.
        add_folder(
            folder_id=folder_id,
            conversation_id=conversation_id,
            folder_name=folder_name
        )

        folder_created = True

        # Index the saved files.
        ingestion_started = True

        result = ingest_folder(
            folder_id=folder_id,
            conversation_id=conversation_id,
            files=saved_files
        )

        # Restore the original preparation statistics.
        result["total_files"] = prepared["total_files"]
        result["skipped_count"] = prepared["skipped_count"]
        result["skipped_files"] = prepared["skipped_files"]

        result["folder_name"] = folder_name
        result["total_size_bytes"] = total_folder_size

        return {
            "success": result["successful_count"] > 0,
            "folder": result
        }

    except OperationCancelled:
        if folder_created:
            ready = any(doc["status"] == "ready" for doc in get_folder_documents(folder_id))
            update_folder_status(folder_id, "partial" if ready else "cancelled")
        raise

    except HTTPException:
        raise

    except Exception as error:

        if folder_created:
            ready = any(doc["status"] == "ready" for doc in get_folder_documents(folder_id))
            update_folder_status(folder_id, "partial" if ready else "failed")

        print(f"Folder upload failed: {error}")

        raise HTTPException(
            status_code=500,
            detail="Folder upload or indexing failed."
        )

    finally:

        try:
            # Preserve files that have database records.
            # Remove unregistered files left by failed uploads.
            registered_paths = set()

            if ingestion_started:
                registered_paths = {
                    document["stored_path"]
                    for document in get_folder_documents(folder_id)
                }

            for saved_file in saved_files:

                if saved_file["stored_path"] not in registered_paths:

                    Path(
                        saved_file["stored_path"]
                    ).unlink(missing_ok=True)

        finally:
            for uploaded_file in files:
                uploaded_file.file.close()

# ---------------------------------------------------------
# LIST FOLDERS
# ---------------------------------------------------------

@app.get("/api/conversations/{conversation_id}/folders")
def list_folders(conversation_id: int):

    if get_conversation(conversation_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )

    return {
        "conversation_id": conversation_id,
        "folders": get_folders(conversation_id)
    }


# ---------------------------------------------------------
# LIST FOLDER DOCUMENTS
# ---------------------------------------------------------

@app.get("/api/folders/{folder_id}/documents")
def list_folder_documents(folder_id: str):

    folder = get_folder(folder_id)

    if folder is None:
        raise HTTPException(
            status_code=404,
            detail="Folder not found."
        )

    documents = get_folder_documents(folder_id)

    for document in documents:
        document.pop("stored_path", None)

    return {
        "folder": folder,
        "documents": documents
    }

# ---------------------------------------------------------
# DELETE FOLDER
# ---------------------------------------------------------

@app.delete("/api/folders/{folder_id}")
def remove_folder(folder_id: str):

    folder = get_folder(folder_id)

    if folder is None:
        raise HTTPException(
            status_code=404,
            detail="Folder not found."
        )

    if folder["status"] == "uploading":
        raise HTTPException(
            status_code=409,
            detail="Folder is currently being indexed."
        )

    documents = get_folder_documents(folder_id)

    try:
        for document in documents:

            # Remove ChromaDB vectors.
            delete_document_vectors(document["id"])

            # Remove the physical file.
            stored_path = Path(document["stored_path"])
            stored_path.unlink(missing_ok=True)

        # Delete the folder and associated document records.
        deleted = delete_folder_record(folder_id)

        if not deleted:
            raise RuntimeError(
                "Could not delete folder record."
            )

        return {
            "deleted": True,
            "folder_id": folder_id,
            "documents_deleted": len(documents)
        }

    except Exception as error:

        print(f"Folder deletion failed: {error}")

        raise HTTPException(
            status_code=500,
            detail="Folder deletion failed."
        )

# ---------------------------------------------------------
# LIST DOCUMENTS
# ---------------------------------------------------------

@app.get("/api/conversations/{conversation_id}/documents")
def list_documents(conversation_id: int):
    if get_conversation(conversation_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )

    documents = get_documents(conversation_id)

    # Do not expose internal PC file paths to the frontend.
    for document in documents:
        document.pop("stored_path", None)

    return {
        "conversation_id": conversation_id,
        "documents": documents
    }


# ---------------------------------------------------------
# DELETE ONE DOCUMENT
# ---------------------------------------------------------

@app.delete("/api/documents/{document_id}")
def remove_document(document_id: str):
    document = get_document(document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    try:
        # Remove vectors first.
        delete_document_vectors(document_id)

        # Then remove the physical file.
        stored_path = Path(document["stored_path"])
        stored_path.unlink(missing_ok=True)

        # Finally remove the SQLite record.
        delete_document_record(document_id)

        return {
            "deleted": True,
            "document_id": document_id
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Document deletion failed: {error}"
        )


# ---------------------------------------------------------
# DELETE CONVERSATION AND ITS DOCUMENTS
# ---------------------------------------------------------

@app.delete("/api/conversations/{conversation_id}")
def remove_conversation(conversation_id: int):
    if get_conversation(conversation_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )

    documents = get_documents(conversation_id)

    try:
        # Remove each document's vectors and physical file.
        for document in documents:
            delete_document_vectors(document["id"])

            stored_path = Path(document["stored_path"])
            stored_path.unlink(missing_ok=True)

        # Remove the conversation folder if it is empty.
        conversation_dir = DOCUMENT_DIR / f"conversation_{conversation_id}"

        if conversation_dir.exists():
            conversation_dir.rmdir()

        # Delete the SQLite conversation record last.
        deleted = delete_conversation(conversation_id)

        if not deleted:
            raise Exception("Could not delete conversation from database.")

        return {
            "deleted": True,
            "conversation_id": conversation_id
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Conversation deletion failed: {error}"
        )


# ---------------------------------------------------------
# CHAT WITH RAG
# ---------------------------------------------------------

@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    progress("Preparing context")
    message = request.message.strip()

    if not message:
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty."
        )

    selected_folder = None

    if request.folder_id is not None:

        selected_folder = get_folder(request.folder_id)

        if selected_folder is None:
            raise HTTPException(
                status_code=404,
                detail="Folder not found."
            )

        if selected_folder["conversation_id"] != request.conversation_id:
            raise HTTPException(
                status_code=404,
                detail="Folder not found in this conversation."
            )

        if selected_folder["status"] not in {"ready", "partial"}:
            raise HTTPException(
                status_code=409,
                detail="Folder is not ready for retrieval."
            )

    # Use the selected conversation or create a new one.
    conversation_id = request.conversation_id

    if conversation_id is None:
        conversation_id = create_conversation()

    elif get_conversation(conversation_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )

    # Retrieve successfully indexed documents.
    ready_documents = [
        document
        for document in get_documents(conversation_id)
        if document["status"] == "ready"
    ]

    if request.folder_id is not None:
        ready_documents = [
            document
            for document in ready_documents
            if document.get("folder_id") == request.folder_id
        ]

    ready_document_ids = [
        document["id"]
        for document in ready_documents
    ]

    # Classify before saving the current message.
    previous_history = get_messages(conversation_id)
    available_folders = [
        folder for folder in get_folders(conversation_id)
        if folder["status"] in {"ready", "partial"}
        and (request.folder_id is None or folder["id"] == request.folder_id)
    ]
    query_route = route_query(
        message=message,
        documents=ready_documents,
        has_folder=bool(available_folders),
        has_history=bool(previous_history),
    )
    follow_up = prepare_contextual_request(
        message=message,
        history=previous_history,
        documents=ready_documents,
        has_folder=bool(available_folders),
    )

    retrieval_query = message
    generation_query = message
    retrieval_documents = ready_documents
    retrieval_document_ids = ready_document_ids

    if follow_up["is_follow_up"]:
        query_route = follow_up["route"]
        retrieval_query = follow_up["retrieval_query"]
        generation_query = follow_up["generation_query"]

        if follow_up["document_ids"] is not None:
            allowed_ids = set(follow_up["document_ids"])
            retrieval_documents = [
                doc for doc in ready_documents
                if doc["id"] in allowed_ids
            ]
            retrieval_document_ids = [
                doc["id"] for doc in retrieval_documents
            ]

        print("\n========== FOLLOW-UP RESOLUTION ==========")
        print("TYPE:", follow_up["follow_up_type"])
        print("RESOLVED:", follow_up["resolved"])
        print("REASON:", follow_up["reason"])
        print("ANCHOR DISTANCE:", follow_up["anchor_distance"])
        print("SCOPED DOCUMENTS:", len(retrieval_document_ids))
        print("==========================================")

    print("QUERY ROUTE:", query_route.value)

    # Save the user's message before requesting an answer.
    try:
        save_chat_message(conversation_id, "user", message)

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )

    # -----------------------------------------------------
    # CLARIFICATION RESPONSE
    # -----------------------------------------------------
    if query_route == QueryType.CLARIFICATION:
        clarification = None
        available_paths = "\n".join(
            "- " + (doc.get("relative_path") or doc["filename"])
            for doc in ready_documents
        )
        if follow_up["is_follow_up"]:
            clarification = follow_up["clarification"]
        elif has_ambiguous_file_reference(message, ready_documents):
            clarification = (
                "Multiple documents match your request. Please specify "
                "the exact file path.\n\nAvailable files:\n" + available_paths
            )
        elif is_structure_query(message):
            clarification = "No indexed project folder is available. Please upload a folder first."
        elif is_multi_document_query(message, ready_documents):
            clarification = "This request requires multiple documents. Please upload the required documents or select the appropriate folder."
        elif not ready_documents:
            clarification = "No indexed documents are available for this request. Please upload a document or folder first."
        elif is_full_document_query(message, ready_documents):
            selection = resolve_full_document(
                question=message,
                documents=ready_documents,
                folder_id=request.folder_id,
            )
            if selection["document"] is not None:
                query_route = QueryType.FULL_DOCUMENT
            else:
                clarification = selection["message"]
        else:
            clarification = "Could you clarify your request?"

        if clarification is not None:
            print("RETRIEVAL MODE: clarification")
            save_chat_message(conversation_id, "assistant", clarification)
            return ChatResponse(response=clarification, conversation_id=conversation_id)

    # -----------------------------------------------------
    # DIRECT PROJECT STRUCTURE RESPONSE
    # -----------------------------------------------------

    if query_route == QueryType.PROJECT_STRUCTURE:

        print("RETRIEVAL MODE: direct_structure")

        if request.folder_id is not None:

            folders = [selected_folder]

        else:

            folders = [
                folder
                for folder in get_folders(conversation_id)
                if folder["status"] in {"ready", "partial"}
            ]

        structures = []

        for folder in folders:

            folder_documents = get_folder_documents(
                folder["id"]
            )

            relative_paths = [
                document["relative_path"]
                for document in folder_documents
                if document["status"] == "ready"
                and document.get("relative_path")
            ]

            if relative_paths:

                structure = generate_project_structure(
                    relative_paths
                )

                structures.append(
                    f"**Folder: {folder['folder_name']}**\n\n"
                    f"```text\n{structure}\n```"
                )

        if structures:

            answer = (
                "Here is the directory structure of the "
                "successfully indexed files:\n\n"
                + "\n\n".join(structures)
            )

            save_chat_message(
                conversation_id,
                "assistant",
                answer
            )

            return ChatResponse(
                response=answer,
                conversation_id=conversation_id
            )

        answer = "No successfully indexed files are available in the selected folder scope."
        save_chat_message(conversation_id, "assistant", answer)
        return ChatResponse(response=answer, conversation_id=conversation_id)

    # -----------------------------------------------------
    # FULL DOCUMENT ANALYSIS
    # -----------------------------------------------------
    if query_route == QueryType.FULL_DOCUMENT:
        selection = resolve_full_document(
            question=message,
            documents=ready_documents,
            folder_id=request.folder_id,
        )
        if selection["document"] is None:
            answer = selection["message"] or "Please specify a document."
            save_chat_message(conversation_id, "assistant", answer)
            return ChatResponse(response=answer, conversation_id=conversation_id)

        selected_model = validate_selected_model(request)
        try:
            document = load_full_document(selection["document"])
        except FileNotFoundError:
            raise HTTPException(status_code=404, detail="The stored document is missing. Please upload it again.")
        except ValueError:
            raise HTTPException(status_code=422, detail="The document has no usable extractable text or is not ready.")
        except OperationCancelled:
            raise
        except Exception as error:
            print("DOCUMENT EXTRACTION FAILED:", type(error).__name__)
            raise HTTPException(status_code=500, detail="Could not extract the document text.")

        try:
            result = analyze_document(
                question=message,
                document=document,
                model=selected_model,
            )
        except requests.Timeout:
            raise HTTPException(status_code=504, detail="Document analysis timed out. Try a smaller document or faster model.")
        except requests.RequestException:
            raise HTTPException(status_code=502, detail="Could not communicate with Ollama during document analysis.")
        except ValueError:
            raise HTTPException(status_code=422, detail="Document analysis could not fit the available context or received invalid input.")
        except RuntimeError:
            raise HTTPException(status_code=502, detail="Document analysis could not finish reliably. Try a smaller document or another model.")
        except OperationCancelled:
            raise
        except Exception as error:
            print("DOCUMENT ANALYSIS FAILED:", type(error).__name__)
            raise HTTPException(status_code=500, detail="Document analysis failed.")

        answer = result["answer"]
        coverage = result["coverage"]
        if coverage["warnings"]:
            answer += "\n\n**Analysis notice:**\n" + "\n".join(
                f"- {warning}" for warning in coverage["warnings"]
            )

        analysis = {
            "analysis_mode": result["analysis_mode"],
            "document_id": document["document_id"],
            "filename": document["filename"],
            "relative_path": document.get("relative_path"),
            "coverage": coverage,
            "total_model_calls": result["total_model_calls"],
            "total_input_tokens": result["total_input_tokens"],
            "total_output_tokens": result["total_output_tokens"],
            "total_duration_seconds": result["total_duration_seconds"],
            "retried_batches": result.get("retried_batches", 0),
            "recovered_batches": result.get("recovered_batches", 0),
        }
        print("RETRIEVAL MODE:", result["analysis_mode"])
        print("DOCUMENT COVERAGE:", coverage)
        save_chat_message(conversation_id, "assistant", answer, analysis=analysis)
        return ChatResponse(
            response=answer,
            conversation_id=conversation_id,
            analysis=analysis,
        )

    # -----------------------------------------------------
    # MULTI-DOCUMENT ANALYSIS
    # -----------------------------------------------------

    if query_route == QueryType.MULTI_DOCUMENT:

        selected_model = validate_selected_model(request)

        try:

            result = execute_multi_document_analysis(
                question=generation_query,
                documents=ready_documents,
                model=selected_model,
                conversation_id=conversation_id,
                folder_id=request.folder_id,
                **(
                    {"selected_document_ids": follow_up["document_ids"]}
                    if follow_up["is_follow_up"] else {}
                ),
            )

        except requests.Timeout:

            raise HTTPException(
                status_code=504,
                detail=(
                    "Multi-document analysis timed out. "
                    "Try fewer documents or a faster model."
                )
            )

        except requests.RequestException:

            raise HTTPException(
                status_code=502,
                detail=(
                    "Could not communicate with Ollama "
                    "during multi-document analysis."
                )
            )

        except ValueError:

            raise HTTPException(
                status_code=422,
                detail=(
                    "Multi-document analysis received invalid "
                    "input or exceeded the available context."
                )
            )

        except RuntimeError:

            raise HTTPException(
                status_code=502,
                detail=(
                    "Multi-document analysis could not finish "
                    "reliably. Try fewer documents or another model."
                )
            )

        except OperationCancelled:
            raise
        except Exception as error:

            print(
                "MULTI-DOCUMENT ANALYSIS FAILED:",
                type(error).__name__
            )

            raise HTTPException(
                status_code=500,
                detail="Multi-document analysis failed."
            )

        answer = result["answer"]
        analysis = result["analysis"]

        print("RETRIEVAL MODE: multi_document")

        if analysis is not None:

            print(
                "MULTI-DOCUMENT STRATEGY:",
                analysis.get("strategy")
            )

            print(
                "MULTI-DOCUMENT COVERAGE:",
                analysis.get("coverage")
            )

        if analysis is None:
            save_chat_message(conversation_id, "assistant", answer)
        else:
            save_chat_message(conversation_id, "assistant", answer, analysis=analysis)

        return ChatResponse(
            response=answer,
            conversation_id=conversation_id,
            analysis=analysis
        )

    # Reuse previous_history captured before saving the current request.

    # -----------------------------------------------------
    # RAG: RETRIEVE RELEVANT DOCUMENT CHUNKS
    # -----------------------------------------------------

    retrieved_chunks = []
    retrieval_warnings = []
    retrieval_mode = "none"

    if query_route != QueryType.GENERAL_CHAT:
        try:

            if follow_up["is_follow_up"] and follow_up["exact_query"] is None:
                # An inherited filename is a scope, not a new request
                # to retrieve the entire file.
                exact_result = {"handled": False}
            else:
                exact_result = resolve_exact_retrieval(
                    question=follow_up["exact_query"] or message,
                    conversation_id=conversation_id,
                    documents=retrieval_documents,
                    folder_id=request.folder_id,
                )

            if (
                follow_up["exact_query"] is not None
                and not exact_result["handled"]
            ):
                response_text = (
                    "I could not retrieve the earlier document section. "
                    "Please specify the filename and section again."
                )
                save_chat_message(conversation_id, "assistant", response_text)
                return ChatResponse(
                    response=response_text, conversation_id=conversation_id
                )

            if exact_result["handled"]:

                retrieval_mode = "exact"

                retrieval_warnings = exact_result["warnings"]

                # Return clarification or unavailable-content
                # messages without calling the LLM.
                if exact_result["message"] is not None:

                    response_text = exact_result["message"]

                    if retrieval_warnings:

                        response_text += (
                            "\n\n" +
                            "\n".join(retrieval_warnings)
                        )

                    save_chat_message(
                        conversation_id,
                        "assistant",
                        response_text
                    )

                    return ChatResponse(
                        response=response_text,
                        conversation_id=conversation_id
                    )

                retrieved_chunks = exact_result["chunks"]

            elif retrieval_document_ids:

                retrieval_mode = "hybrid"

                retrieved_chunks = retrieve_hybrid_chunks(
                    question=retrieval_query,
                    conversation_id=conversation_id,
                    folder_id=request.folder_id,
                    allowed_document_ids=retrieval_document_ids,
                    n_results=6 if request.folder_id else 3
                )

            # A document follow-up must not silently answer from
            # general model knowledge when its evidence is unavailable.
            if follow_up["is_follow_up"] and not retrieved_chunks:
                response_text = (
                    "I could not retrieve relevant evidence for that "
                    "follow-up in the current document scope. Please "
                    "specify the document or section you mean."
                )
                save_chat_message(conversation_id, "assistant", response_text)
                return ChatResponse(
                    response=response_text,
                    conversation_id=conversation_id,
                )

        except OperationCancelled:
            raise
        except Exception as error:

            raise HTTPException(
                status_code=502,
                detail=f"Could not retrieve document context: {error}"
            )

    print("RETRIEVAL MODE:", retrieval_mode)
    print("RETRIEVED CHUNKS:", len(retrieved_chunks))

    # Temporary context safety limit.
    if retrieval_mode == "exact":

        context_characters = sum(
            len(chunk["text"])
            + len(
                chunk.get("relative_path")
                or chunk["filename"]
            )
            + 20
            for chunk in retrieved_chunks
        )

        if context_characters > 6000:

            response_text = (
                "The requested content is too large to "
                "process reliably in a single response. "
                "Please request a smaller page range "
                "or a more specific section."
            )

            if retrieval_warnings:

                response_text += (
                    "\n\n" +
                    "\n".join(retrieval_warnings)
                )

            save_chat_message(
                conversation_id,
                "assistant",
                response_text
            )

            return ChatResponse(
                response=response_text,
                conversation_id=conversation_id
            )

    # Generate structure for the selected or retrieved folders.
    relevant_folder_ids = {
        chunk["folder_id"]
        for chunk in retrieved_chunks
        if chunk.get("folder_id") is not None
    }

    if request.folder_id is not None and query_route != QueryType.GENERAL_CHAT:
        relevant_folder_ids.add(request.folder_id)

    project_structures = []

    for folder_id in sorted(relevant_folder_ids):

        folder = get_folder(folder_id)

        if folder is None:
            continue

        folder_documents = get_folder_documents(folder_id)

        relative_paths = [
            document["relative_path"]
            for document in folder_documents
            if document["status"] == "ready"
            and document.get("relative_path")
            and (
                not follow_up["is_follow_up"]
                or follow_up["document_ids"] is None
                or document["id"] in retrieval_document_ids
            )
        ]

        if relative_paths:

            structure = generate_project_structure(
                relative_paths
            )

            project_structures.append(
                f"Folder: {folder['folder_name']}\n"
                f"{structure}"
            )

    project_context = "\n\n".join(project_structures)

    # -----------------------------------------------------
    # CHECK SELECTED OLLAMA MODEL
    # -----------------------------------------------------

    selected_model = validate_selected_model(request)

    # -----------------------------------------------------
    # BUILD MODEL MESSAGES
    # -----------------------------------------------------

    # Prepare mandatory system messages.
    system_messages = []

    current_message = {
        "role": "user",
        "content": generation_query,
    }

    # Add document and project context when available.

    if retrieved_chunks or project_context:

        document_context = format_document_context(
            retrieved_chunks
        )

        source_availability = format_source_availability(
            retrieved_chunks
        )

        print("\nAVAILABLE SOURCES:")
        print(source_availability)

        if retrieval_warnings:

            document_context += (
                "\n\nRETRIEVAL WARNINGS:\n"
                + "\n".join(retrieval_warnings)
            )

        retrieval_rules = (
            EXACT_RETRIEVAL_RULES
            if retrieval_mode == "exact"
            else HYBRID_RETRIEVAL_RULES
        )

        system_prompt = {
            "role": "system",
            "content": compose_system_prompt(
                ASSISTANT_IDENTITY,
                ANSWER_QUALITY_RULES,
                EVIDENCE_GROUNDING_RULES,
                RAG_SYSTEM_RULES,
                retrieval_rules,
                (
                    "AVAILABLE SOURCES:\n"
                    f"{source_availability}"
                ),
                (
                    "PROJECT STRUCTURE:\n"
                    f"{project_context or 'Not available.'}"
                ),
                (
                    "DOCUMENT EXCERPTS:\n"
                    f"{document_context or 'Not available.'}"
                ),
            ),
        }

        system_messages.append(system_prompt)

    else:
        system_messages.append({
            "role": "system",
            "content": GENERAL_CHAT_SYSTEM_PROMPT,
        })

    # -----------------------------------------------------
    # SEND REQUEST TO OLLAMA
    # -----------------------------------------------------

    generation_budget = calculate_generation_budget(
        retrieval_mode=retrieval_mode,
        retrieved_chunks=retrieved_chunks
    )

    # Determine how much conversation history to retain.
    if follow_up["is_follow_up"]:
        # Keep the previous answer for conversational continuity.
        # The anchor or numbered point is separately budgeted as part
        # of the mandatory current model message.
        max_history_turns = 1
    elif retrieval_mode == "exact":
        max_history_turns = 0

    elif retrieved_chunks or project_context:
        max_history_turns = RAG_HISTORY_MAX_TURNS

    else:
        max_history_turns = None

    # Assemble the final model context.
    try:
        context_result = build_adaptive_context_messages(
            system_messages=system_messages,
            history=previous_history,
            current_message=current_message,
            context_window=CHAT_CONTEXT_WINDOW,
            output_tokens=generation_budget,
            safety_margin=CHAT_SAFETY_MARGIN,
            max_turns=max_history_turns,
        )

        if (
            follow_up["follow_up_type"] == "continuation"
            and follow_up["requires_previous_answer"]
            and context_result["history"]["selected_turns"] == 0
        ):
            context_result = build_continuation_tail_context(
                baseline=context_result,
                system_messages=system_messages,
                history=previous_history,
                current_message=current_message,
                context_window=CHAT_CONTEXT_WINDOW,
                output_tokens=generation_budget,
                safety_margin=CHAT_SAFETY_MARGIN,
            )

    except ValueError:

        response_text = (
            "The current request and available document "
            "context are too large to process reliably "
            "within the model's context window. "
            "Please shorten your request or select "
            "a smaller document section."
        )

        save_chat_message(
            conversation_id,
            "assistant",
            response_text
        )

        return ChatResponse(
            response=response_text,
            conversation_id=conversation_id
        )

    if (
        follow_up["requires_previous_answer"]
        and context_result["history"]["selected_turns"] == 0
    ):
        response_text = (
            "The previous answer is too large to include reliably in "
            "the model's context window. Please paste the specific "
            "part you want me to continue or modify."
        )
        save_chat_message(conversation_id, "assistant", response_text)
        return ChatResponse(
            response=response_text,
            conversation_id=conversation_id,
        )

    generation_budget = context_result["budget"]["output_tokens"]
    messages = context_result["messages"]

    # Context management diagnostics.
    print("\n========== CONTEXT MANAGEMENT ==========")

    print(
        "AVAILABLE HISTORY TURNS:",
        context_result["history"]["available_turns"]
    )

    print(
        "SELECTED HISTORY TURNS:",
        context_result["history"]["selected_turns"]
    )

    print(
        "EXCLUDED HISTORY TURNS:",
        context_result["history"]["excluded_turns"]
    )

    print(
        "HISTORY TOKEN BUDGET:",
        context_result["budget"]["available_history_tokens"]
    )

    print(
        "HISTORY TOKENS USED:",
        context_result["history"]["used_tokens"]
    )

    print(
        "ESTIMATED PROMPT TOKENS:",
        context_result["estimated_prompt_tokens"]
    )

    print(
        "TOTAL RESERVED TOKENS:",
        context_result["total_reserved_tokens"]
    )

    print(
        "REMAINING CONTEXT TOKENS:",
        context_result["remaining_context_tokens"]
    )

    print("========================================\n")

    payload = {
        "model": selected_model,
        "messages": messages,
        "stream": False,
        "options": {
            "num_predict": generation_budget,
            "temperature": 0.2,
            "num_ctx": CHAT_CONTEXT_WINDOW
        }
    }

    prompt_characters = sum(
        len(item.get("content", ""))
        for item in messages
    )

    print("\n========== CHAT PERFORMANCE ==========")
    print("MODEL:", selected_model)
    print("MESSAGES:", len(messages))
    print("PROMPT CHARACTERS:", prompt_characters)
    print(
        "ESTIMATED PROMPT TOKENS:",
        estimate_messages_tokens(messages)
    )
    print("GENERATION BUDGET:", generation_budget)
    print("======================================\n")

    try:
        progress("Generating response")
        result = ollama_post(requests.post,
            OLLAMA_URL,
            json=payload,
            timeout=600
        )

        result.raise_for_status()
        data = result.json()
        answer = data["message"]["content"]

        print("\n========== OLLAMA PERFORMANCE ==========")

        print(
            "TOTAL DURATION:",
            round(data.get("total_duration", 0) / 1e9, 2),
            "seconds"
        )

        print(
            "LOAD DURATION:",
            round(data.get("load_duration", 0) / 1e9, 2),
            "seconds"
        )

        print(
            "ACTUAL PROMPT TOKENS:",
            data.get("prompt_eval_count", 0)
        )

        print(
            "PROMPT PROCESSING TIME:",
            round(data.get("prompt_eval_duration", 0) / 1e9, 2),
            "seconds"
        )

        print(
            "GENERATED TOKENS:",
            data.get("eval_count", 0)
        )

        print(
            "GENERATION TIME:",
            round(data.get("eval_duration", 0) / 1e9, 2),
            "seconds"
        )

        print("DONE REASON:", data.get("done_reason"))

        print("========================================\n")

    except requests.RequestException as error:
        raise HTTPException(
            status_code=502,
            detail=f"Could not communicate with Ollama: {error}"
        )

    # Validate generated section references.
    invalid_references = []
    used_source_fallback = False

    if retrieval_mode == "exact" and retrieved_chunks:

        invalid_references = validate_section_references(
            answer=answer,
            retrieved_chunks=retrieved_chunks
        )

        print("\n========== SOURCE VALIDATION ==========")

        if invalid_references:

            print("STATUS: FAILED")
            print("INVALID REFERENCES:", invalid_references)

            used_source_fallback = True

            answer = (
                "I retrieved the requested source content, "
                "but the generated explanation contained "
                "unsupported section references.\n\n"
                "Instead of providing an unreliable explanation, "
                "here are the retrieved source excerpts.\n\n"
                "**Available sources:**\n\n"
                + format_source_availability(retrieved_chunks)
                + "\n\n**Retrieved content:**\n\n"
                + format_document_context(retrieved_chunks)
            )

        else:

            print("STATUS: PASSED")

        print("=======================================\n")

    # Detect incomplete generated responses.
    if (
        data.get("done_reason") == "length"
        and not used_source_fallback
    ):

        answer += (
            "\n\n**Response notice:** "
            "The response reached its generation limit. "
            "Ask me to continue from the last point, or ask a more specific question."
        )

    if retrieval_warnings:

        answer += (
            "\n\n**Retrieval notice:**\n"
            + "\n".join(
                f"- {warning}"
                for warning in retrieval_warnings
            )
        )

    # Save the assistant's response too.
    save_chat_message(conversation_id, "assistant", answer)

    return ChatResponse(
        response=answer,
        conversation_id=conversation_id
    )