const chatForm = document.getElementById("chat-form");
const messageInput = document.getElementById("message-input");
const sendButton = document.getElementById("send-button");
const modelSelect = document.getElementById("model-select");
const messages = document.getElementById("messages");
const welcome = document.getElementById("welcome");
const newChatButton = document.getElementById("new-chat");
const conversationList = document.getElementById("conversation-list");

// Save selected model whenever the user changes it
modelSelect.addEventListener("change", () => {
    localStorage.setItem("ayushai_selected_model", modelSelect.value);
});

function scrollToLatest() {
    requestAnimationFrame(() => {
        const chatArea = document.getElementById("chat-area");

        chatArea.scrollTo({
            top: chatArea.scrollHeight,
            behavior: "smooth"
        });
    });
}

let currentConversationId = null;
let isBusy = false;

async function apiRequest(url, options = {}) {
    const response = await fetch(url, options);

    if (!response.ok) {
        let detail = `Request failed (${response.status})`;

        try {
            const errorData = await response.json();
            detail = errorData.detail || detail;
        } catch {
            // Use the fallback message.
        }

        throw new Error(detail);
    }

    return response.json();
}


function renderInlineMarkdown(parent, text) {
    const pattern =
        /(\*\*[^*]+\*\*|__[^_]+__|`[^`]+`|\*[^*\n]+\*|_[^_\n]+_)/g;

    let lastIndex = 0;

    for (const match of text.matchAll(pattern)) {
        if (match.index > lastIndex) {
            parent.appendChild(
                document.createTextNode(
                    text.slice(lastIndex, match.index)
                )
            );
        }

        const token = match[0];
        let element;
        let content;

        if (token.startsWith("**") || token.startsWith("__")) {
            element = document.createElement("strong");
            content = token.slice(2, -2);
        } else if (token.startsWith("`")) {
            element = document.createElement("code");
            content = token.slice(1, -1);
        } else {
            element = document.createElement("em");
            content = token.slice(1, -1);
        }

        element.textContent = content;
        parent.appendChild(element);
        lastIndex = match.index + token.length;
    }

    if (lastIndex < text.length) {
        parent.appendChild(
            document.createTextNode(text.slice(lastIndex))
        );
    }
}


function renderMarkdown(container, markdown) {
    container.replaceChildren();

    const lines = markdown.replace(/\r\n?/g, "\n").split("\n");
    let i = 0;

    while (i < lines.length) {
        const line = lines[i];

        if (!line.trim()) {
            i++;
            continue;
        }

        // Code blocks surrounded by triple backticks
        if (line.trim().startsWith("```")) {
            const language = line.trim().slice(3).trim();
            const codeLines = [];
            i++;

            while (
                i < lines.length &&
                !lines[i].trim().startsWith("```")
            ) {
                codeLines.push(lines[i]);
                i++;
            }

            if (i < lines.length) i++;

            const pre = document.createElement("pre");
            const code = document.createElement("code");

            if (/^[a-zA-Z0-9_+-]+$/.test(language)) {
                code.className = `language-${language}`;
            }

            code.textContent = codeLines.join("\n");
            pre.appendChild(code);
            container.appendChild(pre);
            continue;
        }

        // Horizontal lines
        if (/^\s*(---+|\*\*\*+|___+)\s*$/.test(line)) {
            container.appendChild(document.createElement("hr"));
            i++;
            continue;
        }

        // Headings: #, ##, ###, etc.
        const heading = line.match(/^\s{0,3}(#{1,6})\s+(.+)$/);

        if (heading) {
            const element = document.createElement(
                `h${heading[1].length}`
            );

            renderInlineMarkdown(element, heading[2]);
            container.appendChild(element);
            i++;
            continue;
        }

        // Ordered and unordered lists
        // const listMatch = line.match(
        //     /^\s*([-*+]|\d+[.)])\s+(.+)$/
        // );

        // if (listMatch) {
        //     const ordered = /^\d/.test(listMatch[1]);
        //     const list = document.createElement(ordered ? "ol" : "ul");

        //     while (i < lines.length) {
        //         const itemMatch = lines[i].match(
        //             /^\s*([-*+]|\d+[.)])\s+(.+)$/
        //         );

        //         if (
        //             !itemMatch ||
        //             /^\d/.test(itemMatch[1]) !== ordered
        //         ) {
        //             break;
        //         }

        //         const item = document.createElement("li");
        //         renderInlineMarkdown(item, itemMatch[2]);
        //         list.appendChild(item);
        //         i++;
        //     }

        //     container.appendChild(list);
        //     continue;
        // }

        
        // Ordered and unordered lists
        const listMatch = line.match(
            /^\s*([-*+]|\d+[.)])\s+(.+)$/
        );

        if (listMatch) {
            const ordered = /^\d/.test(listMatch[1]);
            const list = document.createElement(ordered ? "ol" : "ul");

            // Preserve the starting number if the model uses one other than 1.
            if (ordered) {
                list.start = Number.parseInt(listMatch[1], 10);
            }

            while (i < lines.length) {
                const itemMatch = lines[i].match(
                    /^\s*([-*+]|\d+[.)])\s+(.+)$/
                );

                if (
                    !itemMatch ||
                    /^\d/.test(itemMatch[1]) !== ordered
                ) {
                    break;
                }

                const item = document.createElement("li");
                renderInlineMarkdown(item, itemMatch[2]);
                list.appendChild(item);
                i++;
            }

            container.appendChild(list);
            continue;
        }


        // Normal text
        const paragraph = document.createElement("p");
        renderInlineMarkdown(paragraph, line.trim());
        container.appendChild(paragraph);
        i++;
    }
}

function addMessage(role, content, isError = false) {
    const message = document.createElement("div");
    message.className = `message ${role}`;

    if (isError) {
        message.classList.add("error");
    }

    if (role === "assistant") {
        const label = document.createElement("span");
        label.className = "message-label";
        label.textContent = "AYUSHAI";
        message.appendChild(label);
    }

    
    const text = document.createElement("div");
    text.className = "message-content";

    if (role === "assistant") {
        renderMarkdown(text, content);
    } else {
        text.textContent = content;
    }

    message.appendChild(text);


    messages.appendChild(message);
    scrollToLatest();

    return message;
}

function showWelcome() {
    welcome.hidden = false;
    messages.replaceChildren();
}

function showConversation() {
    welcome.hidden = true;
}

function setBusy(busy) {
    isBusy = busy;
    sendButton.disabled = busy;
    messageInput.disabled = busy;
    newChatButton.disabled = busy;

    conversationList
        .querySelectorAll(".delete-chat")
        .forEach((button) => {
            button.disabled = busy;
        });

    conversationList
        .querySelectorAll(".conversation-item")
        .forEach((button) => {
            button.disabled = busy;
        });
}

async function loadConversations() {
    try {
        const data = await apiRequest("/api/conversations");

        conversationList.replaceChildren();

        for (const conversation of data.conversations) {
            const item = document.createElement("div");
            item.className = "conversation-item";

            if (conversation.id === currentConversationId) {
                item.classList.add("active");
            }

            const openButton = document.createElement("button");
            openButton.className = "open-chat";
            openButton.textContent = conversation.title;
            openButton.title = conversation.title;
            openButton.disabled = isBusy;

            openButton.addEventListener("click", () => {
                openConversation(conversation.id);
            });

            const deleteButton = document.createElement("button");
            deleteButton.className = "delete-chat";
            deleteButton.textContent = "×";
            deleteButton.title = "Delete conversation";
            deleteButton.setAttribute(
                "aria-label",
                `Delete ${conversation.title}`
            );
            deleteButton.disabled = isBusy;

            deleteButton.addEventListener("click", (event) => {
                event.stopPropagation();
                removeConversation(conversation.id, conversation.title);
            });

            item.append(openButton, deleteButton);
            conversationList.appendChild(item);
        }
    } catch (error) {
        console.error("Could not load conversations:", error);
    }
}


async function openConversation(conversationId) {
    if (isBusy) return;

    try {
        const data = await apiRequest(
            `/api/conversations/${conversationId}/messages`
        );

        currentConversationId = conversationId;
        messages.replaceChildren();
        showConversation();

        for (const message of data.messages) {
            addMessage(message.role, message.content);
        }

        await loadConversations();

        // Scroll down after all messages have been loaded.
        scrollToLatest();

    } catch (error) {
        alert(`Could not open conversation: ${error.message}`);
    }
}


async function startNewConversation() {
    if (isBusy) return;

    try {
        const conversation = await apiRequest(
            "/api/conversations",
            { method: "POST" }
        );

        currentConversationId = conversation.id;
        showWelcome();
        await loadConversations();
        messageInput.focus();
    } catch (error) {
        alert(`Could not create conversation: ${error.message}`);
    }
}

async function removeConversation(conversationId, title) {
    if (isBusy) return;

    const confirmed = window.confirm(
        `Delete "${title}" and all its messages? This cannot be undone.`
    );

    if (!confirmed) return;

    try {
        await apiRequest(`/api/conversations/${conversationId}`, {
            method: "DELETE"
        });

        if (currentConversationId === conversationId) {
            currentConversationId = null;
            showWelcome();
        }

        await loadConversations();
    } catch (error) {
        alert(`Could not delete conversation: ${error.message}`);
    }
}



async function sendMessage(message) {
    if (isBusy || !message.trim()) return;

    showConversation();
    addMessage("user", message);
    setBusy(true);

    const waitingMessage = addMessage("assistant", "Thinking...");

    try {
        const payload = {
            message,
            model: modelSelect.value,
            ...(currentConversationId !== null
                ? { conversation_id: currentConversationId }
                : {})
        };

        const data = await apiRequest("/api/chat", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(payload)
        });

        currentConversationId = data.conversation_id;

        renderMarkdown(waitingMessage.lastChild, data.response);

        await loadConversations();
        scrollToLatest();

    } catch (error) {
        waitingMessage.classList.add("error");
        waitingMessage.lastChild.textContent =
            `Sorry, something went wrong: ${error.message}`;
    } finally {
        setBusy(false);
        messageInput.focus();
        scrollToLatest();
    }
}


chatForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const message = messageInput.value.trim();

    if (!message || isBusy) return;

    messageInput.value = "";
    messageInput.style.height = "auto";

    await sendMessage(message);
});

messageInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        chatForm.requestSubmit();
    }
});

messageInput.addEventListener("input", () => {
    messageInput.style.height = "auto";
    messageInput.style.height =
        `${Math.min(messageInput.scrollHeight, 150)}px`;
});

document.querySelectorAll(".suggestion").forEach((button) => {
    button.addEventListener("click", () => {
        sendMessage(button.dataset.prompt);
    });
});

newChatButton.addEventListener("click", startNewConversation);



async function loadModels() {
    modelSelect.disabled = true;

    try {
        const data = await apiRequest("/api/models");

        modelSelect.replaceChildren();

        if (!data.models || data.models.length === 0) {
            modelSelect.add(new Option("No models installed", ""));
            return;
        }

        // Get the previously selected model
        const savedModel = localStorage.getItem("ayushai_selected_model");

        // Check whether that model is still installed
        const modelNames = data.models.map(model => model.name);

        const selectedModel = modelNames.includes(savedModel)
            ? savedModel
            : modelNames[0];

        // Populate the dropdown
        for (const model of data.models) {
            modelSelect.add(new Option(model.name, model.name));
        }

        // Restore the previous selection
        modelSelect.value = selectedModel;

        // Save the selection
        localStorage.setItem("ayushai_selected_model", selectedModel);

        modelSelect.disabled = false;

    } catch (error) {
        modelSelect.replaceChildren(
            new Option("Models unavailable", "")
        );

        console.error("Could not load Ollama models:", error);
    }
}


async function initializeApp() {
    await Promise.all([
        loadConversations(),
        loadModels()
    ]);
    showWelcome();
}

initializeApp();
