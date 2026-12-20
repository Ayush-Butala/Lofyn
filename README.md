<p>
  <img src="frontend/lofyn.png" alt="Lofyn logo" width="76">
</p>

# Lofyn

**A local AI workspace for conversations, documents and code.**

Lofyn runs AI models on your own computer through Ollama. Ask questions, work with files, compare reports, and explore code projects without sending each prompt or document to a hosted AI service.

Originally developed as **AyushAI**, the project was renamed to Lofyn for its public release.

**If you find Lofyn useful, consider giving the [GitHub repository a star](https://github.com/Ayush-Butala/Lofyn).** It helps more people discover the project.

[Installation](#installation-windows) · [Using Lofyn](#using-lofyn) · [Model guide](models/README.md) · [Benchmarks](docs/BENCHMARKS.md) · [How it works](#how-it-works) · [Limitations](#limitations) · [Uninstall](#uninstalling-lofyn)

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

**No programming knowledge, Git account or paid AI subscription is required.** You can download Lofyn as a ZIP file and follow the same setup as developers.

Before you start:

- This release is intended for Windows 11 x64. Broader Windows, macOS and Linux support is not yet validated.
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

**I want to switch to a model I already downloaded.**

Open Lofyn, click the Model dropdown at the top right of the workspace, and select an installed chat model. No setup commands are needed.

**I want to download another model or retry an incomplete download.**

Open the Lofyn folder in File Explorer, type `powershell` in the address bar, and press Enter. Run Step 4 again:

```powershell
powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File .\installer\lofyn_models.ps1 -Install -RequireSelection
```

Choose the additional models you want, confirm the default, and wait for setup to finish. Existing downloads are reused where available. You do not have to download all models or reinstall the application. Reopen Lofyn or refresh its model list.

**I know the exact Ollama model tag and want to install it manually.**

With Ollama installed and running, open PowerShell. For example, to add a small coding model:

```powershell
ollama pull qwen2.5-coder:3b
```

This is an example, not a required download. Find other exact tags, estimated RAM requirements and official links in the [model guide](models/README.md). Refresh the model list or reopen Lofyn after downloading. Models outside our catalogue are not all tested.

**I want to see what models are installed.**

```powershell
ollama list
```

**I want to free up storage by removing a model.**

First close Lofyn, then run this example only if you actually want to remove that model:

```powershell
ollama rm qwen2.5-coder:3b
```

Replace the example tag with the exact model you want to remove. This removes shared Ollama model files, which can affect other Ollama applications, but does not delete your conversations. Keep at least one chat model and do not remove `nomic-embed-text` if you want document analysis. The embedding model does not appear as a chat choice.

**I want to use Lofyn without internet.**

Complete the initial software and model downloads first. After that, open Lofyn normally; supported local chat, document analysis and conversation history do not require an online AI service.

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

## Uninstalling Lofyn

You can remove Lofyn whenever you want. The Windows source release does not require a dedicated uninstaller. Choose whether to remove only Lofyn or also its optional shared dependencies and AI models.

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

```powershell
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
