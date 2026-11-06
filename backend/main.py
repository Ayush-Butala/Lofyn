
import requests

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "qwen2.5:1.5b"


def chat_with_ollama(message):
    payload = {
        "model": MODEL_NAME,
        "messages": [
            {"role": "user", "content": message}
        ],
        "stream": False
    }

    response = requests.post(
        OLLAMA_URL,
        json=payload,
        timeout=120
    )

    response.raise_for_status()

    result = response.json()
    return result["message"]["content"]


if __name__ == "__main__":
    prompt = input("You: ")

    try:
        answer = chat_with_ollama(prompt)
        print("\nAyushAI:", answer)

    except requests.RequestException as error:
        print("Could not connect to Ollama:", error)
