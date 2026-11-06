
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from pathlib import Path
import requests

from backend.database import (
    initialize_db,
    create_conversation,
    add_message,
    get_conversation,
    get_conversations,
    get_messages,
    delete_conversation,
)

app = FastAPI(title="AyushAI API")

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

app.mount(
    "/static",
    StaticFiles(directory=str(FRONTEND_DIR)),
    name="static"
)

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "qwen2.5:1.5b"

# # Initial context limit: last 12 messages, including the latest.
# MAX_CONTEXT_MESSAGES = 12

# Approximate context budget for conversation history.
MAX_CONTEXT_TOKENS = 3000

# Rough estimate: one token per four characters.
CHARS_PER_TOKEN = 4


def estimate_tokens(text: str) -> int:
    """Estimate token count from text length."""
    return max(1, len(text) // CHARS_PER_TOKEN)


def select_context_messages(messages: list[dict]) -> list[dict]:
    """Keep the newest messages that fit the approximate token budget."""
    selected = []
    estimated_tokens = 0

    # Start with the newest message and work backwards.
    for message in reversed(messages):
        message_tokens = estimate_tokens(message["content"])

        if estimated_tokens + message_tokens > MAX_CONTEXT_TOKENS:
            # Always keep the newest message, even if it exceeds the budget.
            if not selected:
                selected.append(message)
            break

        selected.append(message)
        estimated_tokens += message_tokens

    # Restore chronological order for the model.
    selected.reverse()
    return selected


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=20000)
    conversation_id: int | None = None
    model: str | None = None

class ChatResponse(BaseModel):
    response: str
    conversation_id: int


@app.on_event("startup")
def startup():
    initialize_db()


@app.get("/")
def home():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.get("/api/models")
def list_models():
    try:
        result = requests.get(
            "http://localhost:11434/api/tags",
            timeout=10
        )
        result.raise_for_status()
        data = result.json()

        return {
            "models": [
                {
                    "name": model["name"],
                    "size": model["size"]
                }
                for model in data.get("models", [])
            ]
        }

    except requests.RequestException as error:
        raise HTTPException(
            status_code=502,
            detail=f"Could not retrieve Ollama models: {error}"
        )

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


@app.get("/api/conversations/{conversation_id}/messages")
def list_messages(conversation_id: int):
    if get_conversation(conversation_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )

    return {
        "conversation_id": conversation_id,
        "messages": get_messages(conversation_id)
    }


@app.delete("/api/conversations/{conversation_id}")
def remove_conversation(conversation_id: int):
    deleted = delete_conversation(conversation_id)

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )

    return {"deleted": True}


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    message = request.message.strip()

    if not message:
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty."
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

    # Save the user's message before requesting an answer.
    try:
        add_message(conversation_id, "user", message)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))

    # Retrieve recent messages for conversational context.
    history = get_messages(conversation_id)
    recent_messages = select_context_messages(history)

    selected_model = request.model or MODEL_NAME

    try:
        models_response = requests.get(
            "http://localhost:11434/api/tags",
            timeout=10
        )
        models_response.raise_for_status()

        available_models = {
            model["name"]
            for model in models_response.json().get("models", [])
        }

    except requests.RequestException as error:
        raise HTTPException(
            status_code=502,
            detail=f"Could not retrieve Ollama models: {error}"
        )

    if selected_model not in available_models:
        raise HTTPException(
            status_code=400,
            detail=f"Model '{selected_model}' is not installed in Ollama."
        )

    payload = {
        "model": selected_model,
        "messages": [
            {
                "role": item["role"],
                "content": item["content"]
            }
            for item in recent_messages
        ],
        "stream": False
    }

    try:
        result = requests.post(
            OLLAMA_URL,
            json=payload,
            timeout=180
        )

        result.raise_for_status()
        data = result.json()
        answer = data["message"]["content"]

    except requests.RequestException as error:
        raise HTTPException(
            status_code=502,
            detail=f"Could not communicate with Ollama: {error}"
        )

    # Save the assistant's response too.
    add_message(conversation_id, "assistant", answer)

    return ChatResponse(
        response=answer,
        conversation_id=conversation_id
    )
