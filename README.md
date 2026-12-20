<p>
  <img src="frontend/lofyn.png" alt="Lofyn logo" width="76">
</p>

# Lofyn

**A local AI workspace for conversations, documents and code.**

Lofyn runs AI models on your own computer through Ollama. Ask questions, work with files, compare reports, and explore code projects without sending each prompt or document to a hosted AI service.

Originally developed as **AyushAI**, the project was renamed to Lofyn for its public release.

[Installation](#installation-windows) · [Using Lofyn](#using-lofyn) · [Model guide](models/README.md) · [Benchmarks](docs/BENCHMARKS.md) · [How it works](#how-it-works) · [Limitations](#limitations)

## Screenshots

### Local workspace

![Lofyn workspace](docs/images/lofyn-home.png)

### AI conversations and code

![Lofyn chat and code rendering](docs/images/lofyn-chat.png)

### Document analysis

![Lofyn document analysis](docs/images/lofyn-documents.png)

## What you can do

- Chat with locally installed language models and switch between them.
- Keep conversations, rename them, return to previous chats, and ask follow-up questions.
- Upload documents and ask questions about their contents, including specific pages and sections where supported.
- Index folders, compare multiple documents, inspect project structure, and ask how source files work together.
- Use source references and analysis details when available, with warnings when evidence or citations are incomplete.
- Copy complete responses or individual code blocks, and display formatted answers with tables, lists and code.
- Work in a standalone Windows desktop window with light, dark and system appearance settings.
- Continue normal supported workflows offline after the required software and models are available locally.

## Who is Lofyn for?

### Students and learners

- Upload lecture notes, textbooks and study materials.
- Generate summaries, explanations and revision questions.
- Understand difficult topics and request examples.
- Ask follow-up questions based on your uploaded notes.
- Study offline without requiring a hosted AI service.

### Developers

- Upload an existing code project folder.
- Understand project structure and relationships between files.
- Receive code explanations, debugging assistance and improvement suggestions.
- Generate code snippets using specialized coding models.
- Work with code locally without sending it to a hosted AI service.

### Professionals and researchers

- Summarize reports and long documents.
- Compare information across multiple files.
- Retrieve specific facts, pages and sections.
- Explore locally stored documents and technical materials.

Lofyn provides AI assistance, not guaranteed answers or autonomous code editing.
Always verify important information and generated code.

## Why Lofyn?

Lofyn is intended for people who want a local workspace rather than a cloud-dependent assistant.

| Advantage | What it means |
| --- | --- |
| Local inference | Your normal chat and document requests are processed on your computer by Ollama. |
| Model choice | Select a lightweight general model, a coding model or a reasoning model according to your hardware. |
| Document-aware chat | Ask about your own files rather than relying only on a language model's pretrained knowledge. |
| Persistent workspace | Conversations, attached-file information, indexes and local settings remain available between launches. |
| Lightweight interface | HTML, CSS and JavaScript in a native WebView window; no bundled Electron runtime. |
| No required hosted AI subscription | Normal supported inference does not require a cloud AI account, an AI API key, or a pay-per-message service. |
| Inspectable implementation | Backend, retrieval, prompts, model setup and tests are available in this repository. |

Lofyn does not claim better accuracy or speed than every other AI assistant. Hosted models may be substantially faster or more capable, and other local tools may have broader features. Choose Lofyn when local processing, control over models and a document-focused workflow matter more than those trade-offs.

## Release status

**v0.1.0 — initial Windows source release.**

The desktop application, local chat, model switching, file/folder upload, conversation persistence, taskbar branding and offline operation were exercised on Windows 11 x64. The development/test machine used an Intel Core i5-1135G7 processor, Intel Iris Xe integrated graphics and approximately 12 GB RAM (11.65 GiB detected). The primary evaluated chat model is `qwen2.5:3b`.

The installation method below uses separate setup commands. A single graphical `LofynSetup.exe` installer is **experimental and not supported for this release**; its source is retained for future development. Clean-machine testing and broader platform compatibility remain future work. macOS and Linux are not supported distribution targets in this release.

## System requirements

| Component | Guidance |
| --- | --- |
| Operating system | Windows 11, x64; other versions and architectures have not been validated. |
| RAM | About 8 GB for the smallest catalogue models; around 12 GB is a practical starting point for the recommended 3B model. Larger models need more. |
| CPU / GPU | A 64-bit processor. A dedicated GPU is not required for the tested small-model workflow; hardware and model determine performance. |
| Free disk | Allow several GiB for Python and dependencies, plus the selected model downloads, indexes and documents. The setup checks available space. |
| Software | Compatible 64-bit Python 3.10–3.12, Ollama and Microsoft Edge WebView2 Runtime. The setup scripts can reuse compatible installations and attempt to install missing components using WinGet. |
| Internet | Required for first-time downloads of missing prerequisites/models. Normal supported use can be offline once setup completes. |

See the [model guide](models/README.md) before choosing large models. Download size is not the same as RAM required to run a model.

## Installation (Windows)

Use the following steps in order. Do not run the experimental EXE installer for this release.

### 1. Download the project

If you do not use Git, open the [Lofyn GitHub repository](https://github.com/Ayush-Butala/Lofyn), select **Code → Download ZIP**, extract the archive into a folder you intend to keep, and open PowerShell in the extracted project folder (the one containing `requirements.txt` and `README.md`).

Alternatively, if Git is installed:

```powershell
git clone https://github.com/Ayush-Butala/Lofyn.git
cd Lofyn
```

### 2. Prepare the local AI engine and Python environment

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\installer\lofyn_setup.ps1 -Install
```

The script creates or reuses the project-specific `.venv`, checks pinned Python dependencies, checks Ollama, and attempts to install missing components. Compatible existing components are reused. Installation may take several minutes and may request your approval. If WinGet is not available or a prerequisite installation fails, install the missing component from its official source and retry:

- [Python for Windows](https://www.python.org/downloads/windows/)
- [Ollama](https://ollama.com/download)

### 3. Prepare the desktop runtime

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\installer\lofyn_desktop_setup.ps1 -Install
```

This checks the native desktop dependencies, including WebView2. If WebView2 cannot be installed automatically, use the [official Microsoft WebView2 download](https://developer.microsoft.com/microsoft-edge/webview2/).

### 4. Select your AI models

```powershell
powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File .\installer\lofyn_models.ps1 -Install -RequireSelection
```

A model selection window will show compatible catalogue suggestions, approximate download sizes and hardware guidance. Choose at least one chat model and a default model. Existing models are reused; missing selections and the required document embedding model are downloaded. For approximately 12 GB RAM, start with `qwen2.5:3b`.

Some machines may need manual troubleshooting. Check the terminal output, finish each step successfully before continuing, and allow downloads to complete. The execution-policy option applies to that PowerShell process; it does not permanently change your system's policy. Run scripts only from a source you trust.

### 5. Create the desktop shortcut

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\installer\create_lofyn_shortcut.ps1
```

Launch **Lofyn** from the desktop or Start menu. There is no need to open PowerShell for everyday use. Close Lofyn when finished; the launcher stops its own backend. Ollama can continue as a shared local engine.

You can also launch the app from the project root:

```powershell
.\.venv\Scripts\python.exe .\launcher\lofyn_launcher.py
```

If the native window cannot start, the launcher includes a browser fallback:

```powershell
.\.venv\Scripts\python.exe .\launcher\lofyn_launcher.py --browser
```

Do not start a second backend while the desktop launcher owns port 8000.

## Using Lofyn

### Chat

Start a conversation, choose an available chat model from the model selector, and type a question. Use the sidebar to find, rename or reopen saved conversations. Copy a response with **Copy response**, or copy a code block separately.

### Documents and folders

1. Start or open a conversation.
2. Use **Files** or **Folder** to attach content, and wait until indexing finishes.
3. Choose a search scope in the Documents panel if you want to restrict the evidence.
4. Ask a specific question. For example: “Explain page 3 of the report”, “Compare annual revenue in both reports”, or “How do main.py and utils.py work together?”
5. Inspect source/analysis information when available. A citation warning or partial coverage warning means the answer needs additional verification.

Examples tested include text-based PDFs, plain text, Markdown and Python project files. The backend checks eligible file types and upload limits; extraction support varies by format and content.

### Changing or adding models

You can install several models and switch between available chat models. Run the model selection command again or use Ollama directly, then refresh the application/model list. The required embedding model is used internally for search and is not a chat choice. The [model guide](models/README.md) contains the full catalogue and manual download instructions.

### Optional less-filtered models

Lofyn also offers optional Dolphin-family models: TinyDolphin, Dolphin Phi, Dolphin Mistral, DolphinCoder, Dolphin Llama 3, Dolphin 3, Dolphin Mixtral and MegaDolphin. Several are described by their publishers as uncensored or designed for reduced filtering.

The [Dolphin model guide](models/README.md#dolphin-model-family-optional) covers all eight families (11 primary size variants), from lightweight 8 GB systems to high-memory workstations. Select an appropriate model in the setup window or install its exact tag using Ollama. These models are not default recommendations and have not been benchmarked in Lofyn. Less filtering does not guarantee unrestricted answers, correctness or safety.

## How it works

```text
Desktop window (pywebview / WebView2)
        |
HTML + CSS + JavaScript interface
        |
FastAPI backend (local HTTP)
        |
        +-- Conversation management -> SQLite
        |
        +-- Query routing and context budget
        |       |
        |       +-- General chat / follow-up resolution
        |       +-- Exact page or section retrieval
        |       +-- Hybrid semantic + keyword retrieval
        |       +-- Full / multi-document analysis
        |
        +-- Document processing -> Chunks + metadata
        |       |
        |       +-- ChromaDB + Ollama text embeddings
        |       +-- BM25 keyword ranking + rank fusion
        |
        +-- Prompt assembly -> Ollama -> Selected language model
                |
                +-- Response formatting, citation checks,
                    coverage and response-quality diagnostics
```

**Retrieval-augmented generation (RAG)** connects a language model to local documents. Instead of sending every file to the model for every question, the backend selects relevant evidence, combines semantic and keyword search, and assembles the prompt within a context budget. Exact references can use targeted retrieval. Larger full-document and multi-document tasks can be analyzed in stages when direct analysis does not fit. These strategies help manage limited context; they do not guarantee that all relevant information was found or correctly interpreted.

Recent complete conversation turns are selected within an estimated context budget. Follow-up resolution can retain the relevant topic and resolve some references to prior answers or documents. History is not unlimited model memory.

## Technology stack

| Layer | Technology |
| --- | --- |
| Desktop | Python, pywebview, Microsoft WebView2 |
| Frontend | HTML, CSS, vanilla JavaScript |
| Local API | FastAPI, Uvicorn |
| Inference and embeddings | Ollama, selected local chat models, nomic-embed-text |
| Conversation database | SQLite |
| Semantic search | ChromaDB |
| Keyword search | rank-bm25 (BM25Plus) |
| Retrieval | Semantic/keyword rank fusion, exact reference routing, focused retrieval |
| Installation helpers | Windows PowerShell, Python |
| Testing | pytest, unittest, synthetic local API benchmarks |

## Repository structure

```text
Lofyn/
  backend/             API, document processing, RAG, storage and model registry
  frontend/            Desktop web interface and application assets
  launcher/            Desktop window and local backend lifecycle
  installer/           Source setup, model catalogue and experimental packaging
  models/README.md     Model selection and hardware guidance
  docs/BENCHMARKS.md   Benchmark procedure and available measured results
  manual_tests/        Manual checks
  test_*.py            Automated tests
  benchmark_lofyn.py   Reproducible local benchmark harness
  requirements.txt     Pinned Python dependencies
```

## Local data, privacy and portability

Conversation and document-related data, indexes and application settings are stored under the installation's local `data/` directory. Ollama manages model files separately in its configured model storage. The development checkout and a separate installation have distinct conversation databases.

- Normal supported chat and document analysis use the local backend and Ollama rather than a hosted inference API.
- Setup, model downloads and opening external model links may require internet access.
- The app is not a security sandbox or an encrypted vault. Protect your OS account, backups and storage. The API is intended for local use; do not expose it to other machines without an appropriate security design.
- Before backing up data, close the app. Keep your local data outside Git. When moving to another computer, rebuild the Python environment and install or configure Ollama and its models there. Copying the entire app to USB/SSD is not a guaranteed plug-and-play setup across machines; full portable distribution is a future goal.
- Local files can still exist in backups or shared model storage after app removal. Do not assume deletion is forensic erasure.

## Limitations

- Output accuracy depends on the selected model and retrieved evidence. Models may hallucinate, miscalculate, repeat themselves, omit citations or produce incorrect code; verify important answers.
- Limited context windows mean large documents may need staged analysis and older chat turns may be excluded. Coverage and citation diagnostics are not independent verification of correctness or exhaustive semantic analysis.
- This release focuses on supported text workflows. Scanned/image-only PDFs and graphical content may not be extractable without OCR or vision capability, which is not a supported workflow here.
- Upload limits are 25 MiB per file and up to 100 eligible files / 100 MiB per folder (subject to file eligibility and resources).
- CPU-only generation and large document analysis may take tens of seconds or longer depending on the machine, the model and the question. Model changes may incur loading time. No universal latency or accuracy guarantee is made.
- Hardware recommendations are estimates. Installing a model does not establish that it will run well or that its capabilities are fully exposed by Lofyn.
- Internet browsing, cloud features, autonomous external actions, and a cross-platform one-click installer are not part of the supported v0.1.0 workflow.
- Broader fresh-machine, model and platform testing is still needed.

## Testing and benchmarks

Automated tests cover retrieval, context budgeting, citation normalization, multi-document coverage, follow-ups, database/workspace functionality and the Windows launcher/setup components. The last Windows launcher/model/setup regression suite reported **60 passing tests**. Static or mocked setup tests do not establish reliable fresh-machine installation; the graphical packaging remains experimental.

See [BENCHMARKS.md](docs/BENCHMARKS.md) for the reproducible benchmark method. In the initial single-run benchmark on the development laptop using `qwen2.5:3b`, all 12 API requests completed and all 12 expected factual checks passed. Conversation recall took 3.34 seconds, exact-page retrieval took 6.95 seconds, and targeted multi-document comparison took 36.93 seconds. Total measured benchmark wall time was 145.48 seconds. These are workload-specific observations, not a general accuracy claim.

## Troubleshooting

| Problem | What to try |
| --- | --- |
| No local models are listed | Confirm Ollama is running and a chat model is installed; run the model selection step and refresh. |
| A setup step fails | Read the terminal error and logs under `data/setup_logs/`. Retry that step after resolving its prerequisite. Do not delete an existing environment or data blindly. |
| Desktop window cannot launch | Check logs under `data/launcher_logs/`, verify WebView2 and the Python environment, or try the browser fallback. |
| Port 8000 is already in use | Close the other Lofyn instance or the development Uvicorn server. The launcher does not force-stop unrelated services. |
| Models are slow or out of memory | Close memory-heavy applications, select a smaller model, or shorten the request. |
| Document answers are incomplete | Check indexing status and scope, ask for a specific section, and verify against the original file. |

## Roadmap

- Wider installation and model compatibility testing.
- Reliable graphical Windows installer.
- macOS and Linux packaging.
- Improved performance measurement, model management and portable storage workflow.

## Feedback and attribution

Developed by **Ayush Butala**. Issues and reproducible bug reports are welcome through [GitHub Issues](https://github.com/Ayush-Butala/Lofyn/issues). Include the operating system, model tag, relevant error and steps to reproduce; remove private document contents and personal details from logs before sharing.

Lofyn depends on third-party software and models, including Ollama. Those components have their own licenses and terms. 

© 2026 Ayush Butala
