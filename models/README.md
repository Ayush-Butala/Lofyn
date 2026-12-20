# Lofyn model guide

Lofyn uses models installed through Ollama rather than bundling its own language model. Choose one model to start, or install several for different tasks and switch between them in the app.

[Return to Lofyn](../README.md) · [Benchmarks](../docs/BENCHMARKS.md)

## Choose by your available hardware

These are **Lofyn planning estimates**, based on physical system RAM with space for the operating system and runtime, not official Ollama requirements or guaranteed compatibility. The setup window filters catalogue suggestions against detected RAM. A dedicated GPU can improve performance, but VRAM, compute capabilities, quantization, context length and background processes matter. Model download size describes disk/network usage, not the memory needed to run it.

| Detected physical RAM (GiB) | General chat | Coding | Reasoning |
| --- | --- | --- | --- |
| 7.5–10.99 | `qwen2.5:1.5b` | `qwen2.5-coder:1.5b` | `deepseek-r1:1.5b` |
| 11–14.99 | `qwen2.5:3b` | `qwen2.5-coder:3b` | `phi4-mini:3.8b` |
| 15–22.99 | `qwen2.5:7b` | `qwen2.5-coder:7b` | `deepseek-r1:7b` |
| 23–59.99 | `qwen2.5:14b` | `qwen2.5-coder:14b` | `deepseek-r1:14b` |
| 60+ | `qwen2.5:32b` | `qwen2.5-coder:32b` | `deepseek-r1:32b` |

Start smaller if you use CPU-only inference or have other applications open. A nominal 8 GB or 16 GB computer may report less usable RAM. Below 7.5 GiB, the catalogue has no automatic recommendation. Larger alternative models appear in the full table below.

**Recommended starting point:** `qwen2.5:3b` for around 12 GB RAM and `qwen2.5:1.5b` for a more constrained computer.

Only Qwen 2.5 3B is marked as previously benchmarked in Lofyn's catalogue. This is not a claim that every suggested model has been tested. Published release timing figures are tracked separately in the benchmark document.

## Full model catalogue

Links lead to the corresponding official Ollama model family. Sizes and RAM estimates are taken from Lofyn's local [model catalogue](../installer/model_catalog.json), and are approximate; tags and quantizations can change.

| Model (official page) | Purpose | Download (GB) | Min RAM estimate (GiB) | Best for | Notes |
| --- | --- | ---: | ---: | --- | --- |
| [`qwen2.5:1.5b`](https://ollama.com/library/qwen2.5) | General | 0.986 | 7.5 | Basic chat and short document questions | Fast and small; weaker on complex tasks. |
| [`gemma3:1b`](https://ollama.com/library/gemma3) | General | 0.806 | 7.5 | Small text assistant and writing | Text model; very compact. |
| [`llama3.2:1b`](https://ollama.com/library/llama3.2) | General | 1.3 | 7.5 | Lightweight everyday conversations | Small model; may struggle with complex analysis. |
| [`qwen2.5-coder:1.5b`](https://ollama.com/library/qwen2.5-coder) | Coding | 0.986 | 7.5 | Small coding tasks and explanations | Specialized coding model; verify generated code. |
| [`deepseek-r1:1.5b`](https://ollama.com/library/deepseek-r1) | Reasoning | 1.1 | 7.5 | Math, logic and multi-step reasoning | Reasoning model; output handling and performance require Lofyn integration testing. |
| [`dolphin-phi:2.7b`](https://ollama.com/library/dolphin-phi) | Less filtered | 1.6 | 7.5 | Basic conversation and short prompts | Small Phi-based model; the listed tag has a 2K context window. Optional; not benchmarked in Lofyn. |
| [`tinydolphin:1.1b`](https://ollama.com/library/tinydolphin) | Less filtered | 0.637 | 7.5 | Lightweight experimental chat | TinyLlama-based Dolphin experiment; limited capability. Optional; not benchmarked in Lofyn. |
| [`qwen2.5:3b`](https://ollama.com/library/qwen2.5) | General | 1.9 | 11 | General chat and document analysis | Lofyn release benchmark model; can still make mistakes or omit citations. |
| [`llama3.2:3b`](https://ollama.com/library/llama3.2) | General | 2 | 11 | Everyday chat and writing | Alternative to Qwen. |
| [`qwen2.5-coder:3b`](https://ollama.com/library/qwen2.5-coder) | Coding | 1.9 | 11 | Programming, debugging and code explanation | Specialized coding model; verify generated code. |
| [`phi4-mini:3.8b`](https://ollama.com/library/phi4-mini) | Reasoning | 2.5 | 11 | Compact math and logical reasoning | Model-specific output quality has not been benchmarked in Lofyn. |
| [`qwen2.5:7b`](https://ollama.com/library/qwen2.5) | General | 4.7 | 15 | More demanding general text tasks | CPU generation may be slower. |
| [`gemma3:4b`](https://ollama.com/library/gemma3) | General | 3.4 | 15 | Writing, summarization and multilingual chat | Lofyn supports text workflows; image input is not part of this release. |
| [`qwen2.5-coder:7b`](https://ollama.com/library/qwen2.5-coder) | Coding | 4.7 | 15 | More complex code reasoning and edits | Specialized coding model; verify generated code. |
| [`deepseek-r1:7b`](https://ollama.com/library/deepseek-r1) | Reasoning | 4.7 | 15 | Math, logic and multi-step reasoning | Reasoning model; output handling and performance require Lofyn integration testing. |
| [`dolphin-llama3:8b`](https://ollama.com/library/dolphin-llama3) | Less filtered | 4.7 | 15 | Conversation, instructions and coding | Dolphin 2.9 based on Llama 3. Optional; not benchmarked in Lofyn. |
| [`dolphin-mistral:7b`](https://ollama.com/library/dolphin-mistral) | Less filtered | 4.1 | 15 | General chat and coding | Mistral-based less-filtered model. Optional; not benchmarked in Lofyn. |
| [`dolphin3:8b`](https://ollama.com/library/dolphin3) | Less filtered | 4.9 | 15 | General chat, coding and mathematics | Dolphin 3 based on Llama 3.1; Lofyn's context budget still applies. Optional; not benchmarked in Lofyn. |
| [`dolphincoder:7b`](https://ollama.com/library/dolphincoder) | Less filtered | 4.2 | 15 | Programming and debugging | StarCoder2-based coding fine-tune. Optional; not benchmarked in Lofyn. |
| [`qwen2.5:14b`](https://ollama.com/library/qwen2.5) | General | 9 | 23 | Larger general-purpose model | CPU generation may be slow. |
| [`gemma3:12b`](https://ollama.com/library/gemma3) | General | 8.2 | 23 | Larger writing and summarization tasks | Lofyn supports text workflows; image input is not part of this release. |
| [`qwen2.5-coder:14b`](https://ollama.com/library/qwen2.5-coder) | Coding | 9 | 23 | Larger coding and debugging tasks | Specialized coding model; verify generated code. |
| [`deepseek-r1:14b`](https://ollama.com/library/deepseek-r1) | Reasoning | 9 | 23 | Math, logic and multi-step reasoning | Reasoning model; output handling and performance require Lofyn integration testing. |
| [`dolphincoder:15b`](https://ollama.com/library/dolphincoder) | Less filtered | 9.1 | 23 | Larger programming tasks | StarCoder2-based coding fine-tune; may be slow on CPU. Optional; not benchmarked in Lofyn. |
| [`gemma3:27b`](https://ollama.com/library/gemma3) | General | 17 | 47 | Large general-purpose writing and analysis | Suitable GPU recommended; image input not supported by Lofyn. |
| [`dolphin-mixtral:8x7b`](https://ollama.com/library/dolphin-mixtral) | Less filtered | 26 | 47 | Advanced programming tasks | Mixture-of-experts model; substantial memory needed. Optional; not benchmarked in Lofyn. |
| [`qwen2.5:32b`](https://ollama.com/library/qwen2.5) | General | 20 | 60 | Complex general-purpose text tasks | Large model; a suitable GPU is strongly recommended. |
| [`qwen2.5-coder:32b`](https://ollama.com/library/qwen2.5-coder) | Coding | 20 | 60 | Advanced coding and code reasoning | Specialized coding model; verify generated code. |
| [`deepseek-r1:32b`](https://ollama.com/library/deepseek-r1) | Reasoning | 20 | 60 | Math, logic and multi-step reasoning | Reasoning model; output handling and performance require Lofyn integration testing. |
| [`dolphin-llama3:70b`](https://ollama.com/library/dolphin-llama3) | Less filtered | 40 | 60 | Larger general-purpose tasks | Large model; suitable GPU acceleration recommended. Optional; not benchmarked in Lofyn. |
| [`dolphin-mixtral:8x22b`](https://ollama.com/library/dolphin-mixtral) | Less filtered | 80 | 120 | Large coding and general tasks | Mixture-of-experts model; workstation-class memory required. Optional; not benchmarked in Lofyn. |
| [`megadolphin:120b`](https://ollama.com/library/megadolphin) | Less filtered | 68 | 120 | Large experimental chat model | Interleaved Dolphin model; workstation-class memory required. Optional; not benchmarked in Lofyn. |

## Dolphin model family (optional)

Dolphin is a family of locally runnable models. Several publishers describe their Dolphin fine-tunes as uncensored or designed for reduced filtering; this does not guarantee that every request will be answered. TinyDolphin and MegaDolphin are experimental models. These options may produce inaccurate or inappropriate responses, and are not recommended defaults. None has been benchmarked in Lofyn.

### Choose Dolphin by RAM

| Nominal RAM tier | Additional Dolphin choices |
| --- | --- |
| 8 GB | `tinydolphin:1.1b`, `dolphin-phi:2.7b` |
| 16 GB | `dolphin-mistral:7b`, `dolphincoder:7b`, `dolphin-llama3:8b`, `dolphin3:8b` |
| 24 GB | `dolphincoder:15b` |
| 48 GB | `dolphin-mixtral:8x7b` |
| 64 GB | `dolphin-llama3:70b` |
| 128 GB | `megadolphin:120b`, `dolphin-mixtral:8x22b` |

Higher RAM tiers also include the smaller models. These tiers and the detected-memory cutoffs in the full catalogue are conservative estimates, not measured requirements. Large models need substantial memory and disk space; appropriate GPU acceleration is recommended. Actual memory usage depends on quantization, context, hardware and other running applications. Download size is not the RAM requirement.

All eight main Ollama Dolphin families and their primary size tags are listed in the full catalogue above, with official links and download sizes. Version-specific and quantization-specific aliases are not duplicated. The [Ollama model library](https://ollama.com/search?q=dolphin) has further variants; check their individual terms and requirements. Model capabilities are not a guarantee that Lofyn exposes every feature.

To manually add one optional model, for example:

```powershell
ollama pull dolphin-phi:2.7b
```

Refresh the model list or reopen Lofyn. You can keep multiple models installed and switch between them without downloading every model in the table.

## Required embedding model

| Model | Approximate download | Role |
| --- | ---: | --- |
| [`nomic-embed-text`](https://ollama.com/library/nomic-embed-text) | 0.274 GB | Document indexing and semantic search (not a chat model) |

The embedding model turns document text and queries into vectors for semantic retrieval. It is installed by the model setup script and is not shown as a chat model. Do not remove it if you want to use document analysis.

## Install and switch models

### Graphical selector (recommended on Windows)

From the project root, with the dependencies prepared:

```powershell
powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File .\installer\lofyn_models.ps1 -Install -RequireSelection
```

Choose one or more models and a default. The script plans downloads, checks the estimated disk and RAM requirements, reuses installed models and verifies the embedding model. A first download requires internet access.

### Manual installation

With Ollama installed and running, open a terminal and pull the exact tags you want:

```powershell
ollama pull qwen2.5:3b
ollama pull qwen2.5-coder:3b
ollama pull nomic-embed-text
```

The coding model is optional. You do not need to download every suggested model. To see installed models:

```powershell
ollama list
```

Refresh the model list in Lofyn or reopen the app after adding a model. Lofyn aims to list installed local chat-capable models; embedding-only and inappropriate remote/cloud model entries are excluded. Models outside the catalogue may work when they meet that contract, but are not all validated. Vision, tools or other special capabilities advertised by model publishers are not necessarily supported by Lofyn.

Multiple chat models can be installed, but switching models does not mean that all of them must be loaded into RAM simultaneously. Different models may take time to load, and downloaded model files occupy shared Ollama disk storage. Some layers may be shared between models, so the total disk change need not exactly match the sum of advertised sizes.

If you no longer need a particular model:

```powershell
ollama rm qwen2.5-coder:3b
```

This removes the specified shared Ollama model, potentially affecting other local Ollama applications. It is not a way to delete conversation history. Do not remove required models while they are in use.

## What the categories mean

- **General:** everyday chat, explanation, writing and document analysis.
- **Coding:** specialized programming assistance, debugging and code explanation. Always review and test generated code.
- **Reasoning:** math, logic and multi-step tasks; these models can be slower and their output handling may need further integration testing.
- **Less filtered:** optional community models with fewer built-in content restrictions. They are not recommended as defaults, can produce inappropriate or unreliable answers, and are not evidence of higher accuracy.

Models are distributed by their respective publishers. Review applicable model licenses, terms and limitations before downloading or redistributing them. Lofyn does not claim ownership of those model weights.
