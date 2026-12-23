<p>
  <img src="frontend/lofyn.png" alt="Lofyn logo" width="76">
</p>

# Lofyn

**A local AI workspace for conversations, documents and code.**

Lofyn runs AI models on your own computer through Ollama. Ask questions, work with files, compare reports, and explore code projects without sending each prompt or document to a hosted AI service.

Originally developed as **AyushAI**, the project was renamed to Lofyn for its public release.

**If you find Lofyn useful, consider giving the [GitHub repository a star](https://github.com/Ayush-Butala/Lofyn).** It helps more people discover the project.

> **Coming in v0.2.0?** Hugging Face integration, built-in model
> discovery and one-click model downloads.
>
> ⭐ Star the repository if you'd like to see these features.
> Community interest will help shape Lofyn's future development.

[Windows setup](#installation-windows) · [macOS / Linux setup](#run-locally-on-macos-or-linux) · [Updating](#updating-lofyn) · [Using Lofyn](#using-lofyn) · [Model guide](models/README.md) · [Benchmarks](docs/BENCHMARKS.md) · [How it works](#how-it-works) · [Limitations](#limitations) · [Changelog](#changelog) · [Uninstall](#uninstalling-lofyn)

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
- Resume a truncated chat response with **Continue generating** when its generation-limit notice appears. Adaptive generation budgeting allows up to 2,048 output tokens when context space permits.
- Stop an ongoing response or cancel document and folder indexing without having to force-close the application during normal cancellable work.
- View indexing progress and retain successfully indexed files when an operation is cancelled.
- Work in a standalone Windows desktop window with light, dark and system appearance settings. A manual local-browser setup is also available to try on macOS and Linux (experimental).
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

| Advantage                          | What it means                                                                                                |
| ---------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| Local inference                    | Your normal chat and document requests are processed on your computer by Ollama.                             |
| Model choice                       | Select a lightweight general model, a coding model or a reasoning model according to your hardware.          |
| Document-aware chat                | Ask about your own files rather than relying only on a language model's pretrained knowledge.                |
| Persistent workspace               | Conversations, attached-file information, indexes and local settings remain available between launches.      |
| Lightweight interface              | HTML, CSS and JavaScript in a Windows WebView window or a local browser; no bundled Electron runtime.        |
| No required hosted AI subscription | Normal supported inference does not require a cloud AI account, an AI API key, or a pay-per-message service. |
| Inspectable implementation         | Backend, retrieval, prompts, model setup and tests are available in this repository.                         |

Lofyn does not claim better accuracy or speed than every other AI assistant. Hosted models may be substantially faster or more capable, and other local tools may have broader features. Choose Lofyn when local processing, control over models and a document-focused workflow matter more than those trade-offs.

## Release status

**v0.1.2 — Cancellation & Responsiveness Update (December 23, 2026).**

This release addresses feedback from early users who wanted more control when local models or document indexing took a long time.

- **Stop generating** interrupts active chat and document analysis requests.
- **Cancel indexing** stops an upload/indexing operation while preserving files that have already been indexed.
- **Live indexing status** shows the current file, processing stage or embedding batch, when available.
- **Safer desktop shutdown** requests cancellation of active work before closing Lofyn's own backend, without terminating the shared Ollama engine.

The v0.1.1 adaptive response budget and **Continue generating** remain available. All 80 tests and 11 subtests in the targeted Windows regression run passed, and the development machine's manual cancellation and recovery checks were completed successfully.

Already using Lofyn? See the [update instructions](#updating-lofyn). For the full change history, see the [changelog](#changelog).

The desktop application, local chat, model switching, file/folder upload, conversation persistence, taskbar branding and offline operation were exercised on Windows 11 x64. The development/test machine used an Intel Core i5-1135G7 processor, Intel Iris Xe integrated graphics and approximately 12 GB RAM (11.65 GiB detected). The primary evaluated chat model is `qwen2.5:3b`.

The Windows installation method below uses separate setup commands. A single graphical `LofynSetup.exe` installer is **experimental and not supported for this release**; its source is retained for future development. Clean-machine testing and broader platform compatibility remain future work.

| Platform                                    | How to run Lofyn                                    | Status                                 |
| ------------------------------------------- | --------------------------------------------------- | -------------------------------------- |
| Windows 11 x64                              | Desktop application or local browser                | Tested on the development machine      |
| Windows 10 and other Windows configurations | Windows source setup                                | Not validated                          |
| macOS                                       | Manually start the backend and open a local browser | Experimental; not validated end to end |
| Linux                                       | Manually start the backend and open a local browser | Experimental; not validated end to end |

The browser setup reuses Lofyn's FastAPI backend, frontend and local Ollama engine. Native macOS and Linux desktop packages, installation scripts and full platform support are not yet provided.

## System requirements

| Component        | Guidance                                                                                                                                                                                                                                                                                                                          |
| ---------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Operating system | Windows 11 x64 is the tested platform. macOS and Linux users can try the experimental local-browser setup; other configurations have not been validated.                                                                                                                                                                          |
| RAM              | About 8 GB for the smallest catalogue models; around 12 GB is a practical starting point for the recommended 3B model. Larger models need more.                                                                                                                                                                                   |
| CPU / GPU        | A 64-bit processor. A dedicated GPU is not required for the tested small-model workflow; hardware and model determine performance.                                                                                                                                                                                                |
| Free disk        | Allow several GiB for Python and dependencies, plus the selected model downloads, indexes and documents. The Windows setup checks available space; check it manually on other platforms.                                                                                                                                          |
| Software         | Compatible 64-bit Python 3.10–3.12 and Ollama. On Windows, the desktop app also requires Microsoft Edge WebView2 Runtime. The Windows setup scripts can reuse compatible installations and attempt to install missing components using WinGet. The experimental macOS/Linux browser setup does not require WebView2 or pywebview. |
| Internet         | Required for first-time downloads of missing prerequisites/models. Normal supported use can be offline once setup completes.                                                                                                                                                                                                      |

See the [model guide](models/README.md) before choosing large models. Download size is not the same as RAM required to run a model.

## Installation (Windows)

**No programming knowledge, Git account or paid AI subscription is required.** You can download Lofyn as a ZIP file and follow the same setup as developers.

Before you start:

- These desktop setup instructions are intended for Windows 11 x64; broader Windows support is not yet validated. macOS and Linux users should follow the [manual browser setup](#run-locally-on-macos-or-linux) instead.
- Allow internet access for the first setup and model downloads, and have sufficient free disk space.
- Around 8 GB RAM is a starting point for small models; for around 12 GB, we suggest `qwen2.5:3b`. See the [model guide](models/README.md).
- This is a source release. The experimental EXE installer is not supported.

### 1. Download Lofyn

Choose **one** of these options. You do not need both.

#### Option A — Download ZIP (recommended if you don't use Git)

1. Open the [Lofyn GitHub repository](https://github.com/Ayush-Butala/Lofyn).
2. Click the green **Code** button, then **Download ZIP**. Or use the [direct ZIP download](https://github.com/Ayush-Butala/Lofyn/archive/refs/heads/main.zip).
3. Open your Downloads folder, right-click the ZIP file and select **Extract All**.
4. Open the extracted folder and move it somewhere you want to keep Lofyn permanently. Do not run setup from inside the ZIP.
5. Open the actual project folder containing `README.md`, `requirements.txt` and the `installer` folder. This may be a second folder inside the extracted folder.
6. Click the address bar at the top of File Explorer. Type `powershell` and press Enter. A PowerShell window opens in that folder.

#### Option B — Clone with Git (if you already have Git installed)

Open PowerShell in the folder where you want to keep the project, then run:

```powershell
git clone https://github.com/Ayush-Butala/Lofyn.git
cd Lofyn
```

**Both options continue with Step 2.** Keep the PowerShell window open. For each command below, copy the entire line, paste it into PowerShell, and press Enter. Run one step at a time and wait until it finishes successfully.

### 2. Prepare the local AI engine and Python environment

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\installer\lofyn_setup.ps1 -Install
```

This prepares Python and the required packages, and checks Ollama, the software that runs your AI models. It reuses compatible existing components and attempts to install missing prerequisites. Downloads may take several minutes and setup may ask for approval.

If automatic installation of a prerequisite fails, use the official download for [Python for Windows](https://www.python.org/downloads/windows/) or [Ollama](https://ollama.com/download) as applicable, then repeat Step 2.

The execution-policy option applies only to the PowerShell process running the script. It does not permanently change your computer's policy. Review and run scripts only from sources you trust.

### 3. Prepare the desktop application

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\installer\lofyn_desktop_setup.ps1 -Install
```

This prepares the components required to open Lofyn in its own desktop window. If WebView2 installation fails, use the [official Microsoft WebView2 download](https://developer.microsoft.com/microsoft-edge/webview2/) and retry Step 3.

### 4. Choose and download your AI models

```powershell
powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File .\installer\lofyn_models.ps1 -Install -RequireSelection
```

1. Wait for the model selection window to appear.
2. Choose at least one chat model from the suggestions for your RAM.
3. Choose a default model, then confirm the selection.
4. Wait until the model downloads and checks finish.

Start with just one chat model. For around 8 GB RAM, try `qwen2.5:1.5b`. For around 12 GB RAM, try `qwen2.5:3b`. Larger models need more memory and storage. See the [full model guide](models/README.md) for coding, reasoning and optional less-filtered models.

The setup also downloads the required document embedding model, if missing. Existing models are reused. Do not close the setup while a download is in progress. If a step fails, read its displayed error and records under `data/setup_logs/` before trying again. An interrupted download can be retried by repeating Step 4.

### 5. Create a desktop shortcut

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\installer\create_lofyn_shortcut.ps1
```

**You're ready!** Find Lofyn on your desktop and double-click its icon. You can close the PowerShell window after setup has completed. You do not need to repeat the installation steps every time you open Lofyn.

Once setup is complete, supported chat and document workflows run offline. Closing Lofyn stops the backend it owns; Ollama remains a shared local engine.

If the shortcut fails, open PowerShell in the project folder as in Step 1 and try launching the desktop app manually:

```powershell
.\.venv\Scripts\python.exe .\launcher\lofyn_launcher.py
```

If the native window cannot start, try the browser fallback:

```powershell
.\.venv\Scripts\python.exe .\launcher\lofyn_launcher.py --browser
```

Do not start a second backend while another Lofyn instance owns port 8000.

## Run locally on macOS or Linux

**Experimental browser-based setup.** Lofyn is not limited to the Windows desktop window: you can try hosting its FastAPI server on your own computer and opening the interface in a normal web browser. The backend, conversation database, document retrieval and Ollama inference remain local. This is not cloud hosting.

Native macOS and Linux packages are not available yet, and these instructions have not been validated end to end on either operating system. Python package availability, CPU architecture, SQLite and Ollama compatibility may vary. The Windows PowerShell scripts, graphical model selector and desktop launcher are not required for this setup. Do not run them on macOS or Linux.

### 1. Install Python and Ollama

- **macOS:** Install a compatible [Python for macOS](https://www.python.org/downloads/macos/) version and [Ollama for macOS](https://ollama.com/download/mac). Open the Ollama app and complete its initial setup. See [Ollama's macOS requirements](https://docs.ollama.com/macos).
- **Linux:** Install a compatible Python version with virtual environment support (the `venv` package may be separate on some distributions). Follow the [official Ollama Linux installation instructions](https://docs.ollama.com/linux) for your distribution and hardware. Review the installer before running it.
- Install Git if you want to clone the repository or use Git-based updates. It is optional if you download the project as a ZIP.

Use 64-bit Python 3.10, 3.11 or 3.12 as a starting point. Open Terminal and check:

```bash
python3 --version
ollama --version
```

Make sure `python3` points to a compatible version. If necessary, use the path to your installed compatible interpreter (for example, `python3.12`) in the virtual environment command below.

### 2. Download Lofyn

If you have Git, open Terminal in the folder where you want to keep Lofyn and run:

```bash
git clone https://github.com/Ayush-Butala/Lofyn.git
cd Lofyn
```

Alternatively, [download the ZIP](https://github.com/Ayush-Butala/Lofyn/archive/refs/heads/main.zip), extract it and open Terminal in the extracted project folder. You must be in the folder containing `backend/`, `frontend/` and `requirements.txt` before continuing. You can use `cd` to navigate to that folder.

### 3. Create the Python environment and install backend dependencies

Run the following commands, one at a time:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

Install the browser-mode backend packages:

```bash
python -m pip install -c requirements.txt fastapi uvicorn pydantic requests httpx numpy chromadb onnxruntime pymupdf python-docx python-pptx openpyxl python-multipart rank-bm25
python -m pip check
```

The repository's `requirements.txt` was prepared on Windows. Using it as a [pip constraints file](https://pip.pypa.io/en/stable/user_guide/#constraints-files) applies the existing version pins to packages that are actually needed, rather than requesting every Windows-specific or desktop package. This is an experimental alternative to the Windows installer, not a separate validated cross-platform dependency lock. If a pinned package is incompatible with your OS or architecture, report the installation error instead of modifying your system Python or blindly changing package versions.

### 4. Start Ollama and download your local models

Ollama must be running on the same computer. On macOS, open the Ollama app. On Linux, the installed service may already be running. Check:

```bash
ollama list
```

If the local server is not running and you are not using the macOS app or a Linux service, start it in a separate terminal:

```bash
ollama serve
```

Leave that terminal open. Do not start a second Ollama server if one is already running.

In another terminal, download a chat model and the embedding model used for document search:

```bash
ollama pull qwen2.5:3b
ollama pull nomic-embed-text
```

For a lower-memory machine, use `ollama pull qwen2.5:1.5b` **instead of** the 3B chat model. Choose larger or specialized coding/reasoning models using the [model guide](models/README.md). Existing Ollama model downloads can be reused. An initial download requires internet access.

### 5. Start Lofyn locally

Return to Terminal in your Lofyn project folder, activate your environment if needed and run:

```bash
source .venv/bin/activate
python -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

When the terminal indicates the server has started, open [http://127.0.0.1:8000](http://127.0.0.1:8000) in your browser. Choose one of your installed local chat models. Try a short chat, then a document upload and a follow-up question to check the setup on your machine.

Keep the server terminal open while you use Lofyn. To stop it, press **Ctrl+C** in that terminal. On future launches, start Ollama if needed and repeat only Step 5; you do not need to reinstall Python, dependencies or models each time.

**Local access only:** keep the server bound to `127.0.0.1`. Do not expose the unauthenticated local API to the public internet or your network. Normal supported workflows can run offline once all required software and models have been downloaded.

If the backend fails to start, check the terminal error and report the operating system, CPU architecture, Python version and Ollama version via [GitHub Issues](https://github.com/Ayush-Butala/Lofyn/issues). Do not include private documents or conversation data.

## Updating Lofyn

These instructions update an existing **v0.1.0 or v0.1.1 source installation to v0.1.2** on the same computer. They preserve your existing workspace rather than creating a second installation. You do not need to reinstall Python, Ollama, download models again or recreate the Windows desktop shortcut.

The full Windows environment already includes HTTPX. If you previously installed only the minimal macOS/Linux browser dependencies, activate your existing virtual environment and run `python -m pip install -c requirements.txt httpx` after copying or pulling the updated source.

**Before updating:** close Lofyn and stop any manually started backend. Back up the project's `data/` folder to a safe location. If you have made personal source-code changes, back those up as well.

### If you installed using Git

Open a terminal inside your existing Lofyn project folder and run:

```bash
git status
git pull origin main
```

Run the pull when your working tree is clean; if Git reports local modifications or conflicts, preserve and resolve them before proceeding. After the update, reopen Lofyn using your existing launch method.

### If you downloaded the ZIP

1. [Download the latest ZIP](https://github.com/Ayush-Butala/Lofyn/archive/refs/heads/main.zip).
2. Extract it into a **separate temporary folder**, not over your existing installation.
3. Open the newly extracted project and copy its `backend/`, `frontend/` and `launcher/` folders into your existing Lofyn project folder. Merge the folders and replace the matching source files when prompted.
4. Copy the updated `README.md` and `requirements.txt` into the existing project folder. If you want to run the regression tests, also copy the test files from the new download (including `test_operation_cancellation.py`, `test_cancellation_integration.py` and `test_continue_button.js`).
5. Launch Lofyn from your original shortcut on Windows or restart your local browser server on macOS/Linux.

Do not delete or replace the entire original project folder, `data/` or `.venv/`. Your conversations, attached document copies and indexes remain in the existing project data directory; Ollama models are stored separately.

If the old interface is still visible after restarting, refresh the browser page or fully close and reopen the desktop app.

Future updates may change dependencies, storage or installer files, so always read the update instructions for the target release before applying them.

## Using Lofyn

### Chat

Start a conversation, choose an available chat model from the model selector, and type a question. Use the sidebar to find, rename or reopen saved conversations. Copy a response with **Copy response**, or copy a code block separately.

**Stopping work:** while a response is being prepared, click **Stop generating**. Lofyn cancels the active request and unlocks chat after cleanup. If the question was already saved, it remains in history; unfinished answers are not saved as complete responses. The draft is restored where possible.

**Long responses:** when the latest answer in a conversation is marked with the generation-limit notice, click **Continue generating** to request the next part using the selected model and document scope. Keep the original scope selected for the best continuity. The previous answer stays saved; the continuation is a separate chat response. If it reaches the limit again, the button can appear again. The button is not shown for normally completed answers or older turns. It also remains available when reopening a conversation whose latest response has the recognized notice.

Adaptive generation budgeting can use spare space in the existing 4,096-token context window for up to 2,048 output tokens on the general/exact/hybrid chat path. Full-document and multi-document analysis use separate generation strategies and budgets.

### Documents and folders

1. Start or open a conversation.
2. Use **Files** or **Folder** to attach content. Follow the indexing status and wait for the files you need to become ready.
3. Choose a search scope in the Documents panel if you want to restrict the evidence.
4. Ask a specific question. For example: “Explain page 3 of the report”, “Compare annual revenue in both reports”, or “How do main.py and utils.py work together?”
5. Inspect source/analysis information when available. A citation warning or partial coverage warning means the answer needs additional verification.

Examples tested include text-based PDFs, plain text, Markdown and Python project files. The backend checks eligible file types and upload limits; extraction support varies by format and content.

**Cancelling indexing:** click **Cancel indexing** during an upload or indexing operation. Successfully indexed files remain available. A file interrupted after registration is marked cancelled (or failed if cleanup fails); remove that file from the workspace and upload it again when ready. Unstarted files in a cancelled folder are not indexed. The status shows the current file, stage or embedding batch when available.

### Closing Lofyn during active work

Close the Windows desktop window normally. Lofyn requests cancellation of its active chat or indexing operations, finishes necessary cleanup and shuts down its own backend. The shared Ollama engine stays running for other applications. A native parsing or database operation may need to reach a safe stopping point first; shutdown is not guaranteed to be instantaneous.

### Changing or adding models

**I want to switch to a model I already downloaded.**

Open Lofyn, click the Model dropdown at the top right of the workspace, and select an installed chat model. No setup commands are needed.

**I want to download another model or retry an incomplete download.**

On Windows, open the Lofyn folder in File Explorer, type `powershell` in the address bar, and press Enter. Run Windows installation Step 4 again:

```powershell
powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File .\installer\lofyn_models.ps1 -Install -RequireSelection
```

Choose the additional models you want, confirm the default, and wait for setup to finish. Existing downloads are reused where available. You do not have to download all models or reinstall the application. Reopen Lofyn or refresh its model list.

On macOS or Linux, use the manual Ollama commands below in Terminal instead of the Windows model setup window.

**I know the exact Ollama model tag and want to install it manually.**

With Ollama installed and running, open PowerShell on Windows or Terminal on macOS/Linux. For example, to add a small coding model:

```bash
ollama pull qwen2.5-coder:3b
```

This is an example, not a required download. Find other exact tags, estimated RAM requirements and official links in the [model guide](models/README.md). Refresh the model list or reopen Lofyn after downloading. Models outside our catalogue are not all tested.

**I want to see what models are installed.**

```bash
ollama list
```

**I want to free up storage by removing a model.**

First close Lofyn, then run this example only if you actually want to remove that model:

```bash
ollama rm qwen2.5-coder:3b
```

Replace the example tag with the exact model you want to remove. This removes shared Ollama model files, which can affect other Ollama applications, but does not delete your conversations. Keep at least one chat model and do not remove `nomic-embed-text` if you want document analysis. The embedding model does not appear as a chat choice.

**I want to use Lofyn without internet.**

Complete the initial software and model downloads first. After that, open Lofyn normally; supported local chat, document analysis and conversation history do not require an online AI service.

### Optional less-filtered models

Lofyn also offers optional Dolphin-family models: TinyDolphin, Dolphin Phi, Dolphin Mistral, DolphinCoder, Dolphin Llama 3, Dolphin 3, Dolphin Mixtral and MegaDolphin. Several are described by their publishers as uncensored or designed for reduced filtering.

The [Dolphin model guide](models/README.md#dolphin-model-family-optional) covers all eight families (11 primary size variants), from lightweight 8 GB systems to high-memory workstations. Select an appropriate model in the Windows setup window or install its exact tag using Ollama on your platform. These models are not default recommendations and have not been benchmarked in Lofyn. Less filtering does not guarantee unrestricted answers, correctness or safety.

## How it works

```text
Windows desktop window (pywebview / WebView2) or local browser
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

From v0.1.1, general chat, exact retrieval and hybrid retrieval can expand the output budget using unused context while preserving selected evidence, selected conversation turns and the safety margin. For continuation, if the previous full turn cannot fit, the backend can try a bounded excerpt of the ending of the previous answer. Saved history is not shortened by this process.

From v0.1.2, active chat and indexing requests are tracked by a cancellation registry. The frontend sends a stop request for the active operation; cooperative checkpoints and cancellable HTTP transport allow the backend to interrupt work without killing the shared Ollama service. Completed indexing work is retained, while interrupted files are not marked ready.

## Technology stack

| Layer                    | Technology                                                                                   |
| ------------------------ | -------------------------------------------------------------------------------------------- |
| Desktop / browser        | Windows: Python, pywebview, Microsoft WebView2; experimental macOS/Linux: normal web browser |
| Frontend                 | HTML, CSS, vanilla JavaScript                                                                |
| Local API                | FastAPI, Uvicorn                                                                             |
| Inference and embeddings | Ollama, selected local chat models, nomic-embed-text                                         |
| Conversation database    | SQLite                                                                                       |
| Semantic search          | ChromaDB                                                                                     |
| Keyword search           | rank-bm25 (BM25Plus)                                                                         |
| Retrieval                | Semantic/keyword rank fusion, exact reference routing, focused retrieval                     |
| Installation helpers     | Windows PowerShell, Python                                                                   |
| Testing                  | pytest, unittest, JavaScript mock frontend checks, synthetic local API benchmarks            |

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
  test_*.py            Automated Python tests
  test_continue_button.js  Optional Node.js frontend test (not a runtime dependency)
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

## Uninstalling Lofyn

You can remove Lofyn whenever you want. The Windows source release does not require a dedicated uninstaller. Choose whether to remove only Lofyn or also its optional shared dependencies and AI models. macOS/Linux users should skip to [manual browser installation removal](#macos-and-linux-manual-browser-installation).

### A. Remove Lofyn and its local data

1. Close the Lofyn window. If you started a development server manually, stop that server from its own terminal using Ctrl+C. Close any Lofyn setup windows.
2. If you want to keep your chats, attachments, document indexes and settings, copy the project's `data` folder to a safe location first, while Lofyn is closed. Check for any other personal files you saved inside the project folder. **Deleting the project folder without a backup removes your local Lofyn data.**
3. Delete the Lofyn desktop shortcut, if present. To find its Start menu shortcut, press Win+R, type `shell:programs`, and press Enter. Remove only the Lofyn shortcut that points to this installation (check Properties if unsure). You can also unpin Lofyn from the taskbar or Start menu.
4. Open File Explorer, locate the Lofyn project folder that you extracted or cloned, and delete that folder after checking its contents. This removes the code, the project's isolated Python environment (`.venv`), local databases, app-managed document copies, indexes, settings and logs stored in that folder.
5. If you no longer need them, delete the original downloaded Lofyn ZIP and any other Lofyn copies or backups. You may remove the deleted Lofyn items from the Recycle Bin if you are sure you no longer need them.

Your original files outside Lofyn are not part of the project folder. Deleting this installation does not normally remove Ollama models or system-wide software.

### B. Optional: remove AI models and shared software

Ollama and its downloaded models are shared with other local AI applications. **Skip this part if you use them elsewhere or want to keep your models.**

Before uninstalling Ollama, make sure it is running and open PowerShell to see installed models:

```bash
ollama list
```

For example, to remove a model you no longer want:

```powershell
ollama rm qwen2.5:3b
```

Replace the example tag with the exact name from the list. Repeat only for models you actually want to remove. If you no longer use document search in any app that depends on the embedding model, you can remove it too:

```powershell
ollama rm nomic-embed-text
```

Once you have finished removing unwanted models, close Ollama from its system tray menu. If you installed Ollama exclusively for Lofyn and no longer want it, open **Windows Settings > Apps > Installed apps**, find **Ollama**, and choose **Uninstall**. You can similarly uninstall the specific standalone Python version installed solely for Lofyn if you know no other tool uses it. Keep Microsoft Edge WebView2 installed; Windows and other applications may depend on it.

After uninstalling Ollama, you may inspect these locations in File Explorer for remaining Ollama files. Do not remove them unless you want to delete all their contents and are sure no other installation or app needs them:

- `%USERPROFILE%\.ollama` — Ollama's usual user data and default model storage.
- `%LOCALAPPDATA%\Ollama` — Ollama logs and local application files.

If you set `OLLAMA_MODELS` to store model files elsewhere, check that custom location separately. Do not delete a shared drive or parent folder. See [Ollama's storage documentation](https://docs.ollama.com/faq) and [CLI reference](https://docs.ollama.com/cli).

If you used Lofyn's browser fallback, your browser may retain local preferences, cache and history. You can clear data for the matching local site in browser settings; do not clear unrelated sites or another application sharing the same local origin.

This is normal application removal, not forensic data erasure. Files may remain in backups, synced folders, other installations or system logs. Removing Lofyn does not require deleting shared system components.

### macOS and Linux (manual browser installation)

Stop the Lofyn server with Ctrl+C. Back up `data/` and any personal files you want to keep. Delete only the Lofyn project directory using your file manager; this removes its local virtual environment and data. Close the local browser tab and optionally clear site data for the corresponding local address. Ollama and its models are separate and shared; keep them if other tools use them. If you intentionally want to remove them, follow the [macOS](https://docs.ollama.com/macos) or [Linux](https://docs.ollama.com/linux) Ollama instructions for your installation method.

## Limitations

- Output accuracy depends on the selected model and retrieved evidence. Models may hallucinate, miscalculate, repeat themselves, omit citations or produce incorrect code; verify important answers.
- Limited context windows mean large documents may need staged analysis and older chat turns may be excluded. Coverage and citation diagnostics are not independent verification of correctness or exhaustive semantic analysis.
- Cancellation is cooperative: network requests are interrupted, but native file parsing, database writes and cleanup must reach a safe stopping point. Closing may therefore still take some time. An operation that has already committed can complete before a stop request arrives. Lofyn does not forcibly stop the shared Ollama engine.
- Output length is limited by the available context and generation budget. The v0.1.1 adaptive limit for the general/exact/hybrid chat path is up to 2,048 output tokens when space permits; it does not guarantee that every response can reach that length. Longer answers may need multiple continuations.
- AI-generated continuations can repeat material, omit details or lose context in long conversations, particularly when only the ending of the previous answer fits. Document scope changes can also affect continuations. The separate full-document and multi-document pipelines are not covered by this adaptive chat budget.
- This release focuses on supported text workflows. Scanned/image-only PDFs and graphical content may not be extractable without OCR or vision capability, which is not a supported workflow here.
- Upload limits are 25 MiB per file and up to 100 eligible files / 100 MiB per folder (subject to file eligibility and resources).
- CPU-only generation and large document analysis may take tens of seconds or longer depending on the machine, the model and the question. Model changes may incur loading time. No universal latency or accuracy guarantee is made.
- Hardware recommendations are estimates. Installing a model does not establish that it will run well or that its capabilities are fully exposed by Lofyn.
- Internet browsing, cloud features, autonomous external actions, and a cross-platform one-click installer are not part of the supported v0.1.2 workflow.
- The macOS and Linux manual local-browser setup is experimental, not a validated cross-platform release. Broader fresh-machine, model and platform testing is still needed.

## Testing and benchmarks

Automated tests cover retrieval, context budgeting, citation normalization, multi-document coverage, follow-ups, database/workspace functionality and the Windows launcher/setup components. The last Windows launcher/model/setup regression suite reported **60 passing tests**. Static or mocked setup tests do not establish reliable fresh-machine installation; the graphical packaging remains experimental.

### v0.1.2 verification

The targeted Windows regression run on December 23, 2026 reported **80 passing tests, 11 passing subtests and two non-blocking FastAPI deprecation warnings**. With the existing development virtual environment active and Lofyn closed, reproduce the run from the project root:

```bash
python -m pytest test_operation_cancellation.py test_cancellation_integration.py test_lofyn_launcher.py test_lofyn_desktop.py test_continue_button.py test_follow_up_integration.py -q
```

The cancellation tests exercise interruptible local HTTP requests, request-specific cancellation and cleanup, preservation of completed files during cancelled folder indexing, and continuation and launcher regressions. The optional frontend test can be run with `node test_continue_button.js`; Node.js is not a runtime dependency.

Manual checks on the Windows development laptop also passed: stopping generation, sending another question after cancellation, cancelling document and folder indexing, retaining completed files, closing during work and reopening the workspace. These results do not establish universal shutdown latency, fresh-machine installation reliability or end-to-end macOS/Linux compatibility.

The earlier v0.1.1 response-length and continuation regression run reported **75 passing tests and 11 passing subtests**.

See [BENCHMARKS.md](docs/BENCHMARKS.md) for the reproducible benchmark method. In the initial single-run benchmark on the development laptop using `qwen2.5:3b`, all 12 API requests completed and all 12 expected factual checks passed. Conversation recall took 3.34 seconds, exact-page retrieval took 6.95 seconds, and targeted multi-document comparison took 36.93 seconds. Total measured benchmark wall time was 145.48 seconds. These are workload-specific observations for the original v0.1.0 configuration, not a general accuracy claim or measured v0.1.1 latency. Longer generation budgets may increase response times; updated benchmarks are planned.

## Troubleshooting

| Problem                                          | What to try                                                                                                                                                                           |
| ------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| No local models are listed                       | Confirm Ollama is running and a local chat model is installed; run the Windows model selection step or `ollama pull` with the desired tag, then refresh.                              |
| A setup step fails                               | Read the terminal error and logs under `data/setup_logs/`. Retry that step after resolving its prerequisite. Do not delete an existing environment or data blindly.                   |
| Desktop window cannot launch                     | Check logs under `data/launcher_logs/`, verify WebView2 and the Python environment, or try the browser fallback.                                                                      |
| Port 8000 is already in use                      | Close the other Lofyn instance or the development Uvicorn server. The launcher does not force-stop unrelated services.                                                                |
| Models are slow or out of memory                 | Close memory-heavy applications, select a smaller model, or shorten the request.                                                                                                      |
| Document answers are incomplete                  | Check indexing status and scope, ask for a specific section, and verify against the original file.                                                                                    |
| A chat answer reaches its generation limit       | Click **Continue generating** on the latest truncated response, or ask a more specific question.                                                                                      |
| Stop or Cancel is still waiting                  | Allow the current native parsing, database write or cleanup to reach a safe stopping point. Lofyn does not forcibly stop the shared engine.                                           |
| An indexed file is marked cancelled or failed    | Remove the interrupted file and upload it again; files marked ready can still be used.                                                                                                |
| A macOS/Linux dependency or startup error occurs | Confirm the compatible Python version and active virtual environment, check the terminal error, and report the OS and architecture. Do not run the Windows installer as a workaround. |

## Roadmap

- Wider installation and model compatibility testing.
- Reliable graphical Windows installer.
- Validate the manual macOS and Linux local-browser setup across architectures, then develop native packaging.
- Updated benchmarks for adaptive generation, improved model management and portable storage workflow.

## Changelog

### v0.1.2 — December 23, 2026

- Added **Stop generating** for active chat and document analysis requests.
- Added **Cancel indexing**, file/stage and embedding-batch progress, and preservation of completed files.
- Added cooperative cancellation to the desktop shutdown workflow without terminating the shared Ollama service.
- Added local HTTP cancellation and interrupted-operation regression tests.
- Verified the targeted Windows regression suite (80 passing tests and 11 passing subtests), plus manual cancellation and workspace recovery checks.

Special thanks to the early testers who reported long response times and indexing operations that were difficult to interrupt.

### v0.1.1 — December 21, 2026

- Introduced adaptive generation budgeting for general, exact and hybrid chat requests, allowing up to 2,048 output tokens when context space permits.
- Added **Continue generating** for the latest response containing the generation-limit notice.
- Improved continuation handling by retaining the relevant previous answer or a bounded ending excerpt when necessary.
- Preserved the existing configured 4,096-token chat context window and safety margin.
- Increased the ordinary chat request timeout to accommodate potentially longer local responses.
- Added automated generation-budget and continuation regression tests.

Special thanks to the early testers who reported premature response truncation.

### v0.1.0 — Initial Windows source release

- Local, offline-capable AI conversations and multiple Ollama model support.
- Persistent chat history, document and folder analysis, and source-code exploration.
- Hybrid retrieval, exact references, and full-document/multi-document workflows.
- Windows desktop launcher, formatted responses, copy controls and light/dark/system themes.

## Feedback and attribution

Developed by **Ayush Butala**. Issues and reproducible bug reports are welcome through [GitHub Issues](https://github.com/Ayush-Butala/Lofyn/issues). Include the operating system, model tag, relevant error and steps to reproduce; remove private document contents and personal details from logs before sharing.

Lofyn depends on third-party software and models, including Ollama. Those components have their own licenses and terms.

© 2026 Ayush Butala
