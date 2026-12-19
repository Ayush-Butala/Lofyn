# Lofyn performance benchmarks

[Return to Lofyn](../README.md) · [Model guide](../models/README.md)

## Status

A fresh release benchmark has been completed using qwen2.5:3b. The measured results are provided below. This is not a comparison against cloud services or other local AI products.

The initial evaluated model is `qwen2.5:3b`. The development machine is Windows 11 x64, Intel Core i5-1135G7, Intel Iris Xe integrated graphics, and approximately 12 GB RAM (11.65 GiB detected). Actual benchmark reports should record the measured hardware and installed model metadata rather than assuming all machines have this configuration.

## Reproduce the benchmark

1. Complete Lofyn setup and ensure `qwen2.5:3b` and `nomic-embed-text` are installed through Ollama.
2. Close memory-heavy programs for consistency. Start the Lofyn desktop app (or the local API, but not both) and wait until it is ready.
3. In a second PowerShell terminal at the project root, use the existing environment to run:

```powershell
.\.venv\Scripts\python.exe -X utf8 benchmark_lofyn.py --model qwen2.5:3b --runs 1 --output-dir data/benchmark_results
```

For an expanded multi-document run, with an optional three-repeat comparison:

```powershell
.\.venv\Scripts\python.exe -X utf8 benchmark_lofyn.py --model qwen2.5:3b --runs 3 --comprehensive --output-dir data/benchmark_results
```

This can take considerably longer on CPU-only laptops. The default local API is `http://127.0.0.1:8000`; the harness accepts only a local HTTP base URL. The harness creates synthetic PDFs, reports, project folders and new conversations. It attempts to delete its own test conversations automatically; cleanup failures are reported. It does not need personal documents, and should not modify existing chats or model settings.

The output directory contains a timestamped run folder with `summary.md`, `summary.csv`, and `results.json`. Keep raw results local under `data/` and publish only reviewed measurements. To locate the latest summary:

```powershell
$latest = Get-ChildItem .\data\benchmark_results -Filter summary.md -Recurse |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1
if ($latest) { Get-Content $latest.FullName -Encoding UTF8 }
```

## Benchmark workloads

| Workload | What is evaluated |
| --- | --- |
| General chat | A simple arithmetic question with a known answer |
| Conversation memory | Remembering and recalling a synthetic project identifier |
| Document indexing | Ingestion of a small text PDF |
| Exact reference | Retrieving a verification code from a specific page |
| Hybrid retrieval | Answering a focused factual question from text |
| Full document | Checking whether the summary includes both expected verification codes |
| Folder/project indexing | Ingestion of generated multi-file project and report fixtures |
| Project structure | Identifying expected source files |
| Direct multi-document analysis | Explaining the relationship between small source files |
| Targeted comparison | Comparing facts across generated company reports |
| Comprehensive analysis (optional) | A broader multi-document synthesis |

## Interpreting the results

- **End-to-end request latency:** wall-clock time observed by the local benchmark client, including applicable retrieval and generation.
- **HTTP completion:** successful API responses, not proof of correct answers.
- **Factual checks:** limited expected-answer checks on synthetic fixtures, not a general accuracy score.
- **Analysis metadata:** returned strategy, document contribution, citation checks and other fields can help diagnose the response; they do not establish exhaustive semantic coverage.
- Indexing times and generation times measure different workloads; do not combine them into an unsupported throughput claim.
- A first response may include model loading, or the model may already have been loaded. A single trial is not a statistically reliable estimate; repeat runs to report variability.
- No first-token latency, tokens-per-second, peak RAM, GPU utilization, real-world document accuracy, or cross-product performance ranking is inferred from the harness unless explicitly measured and reported.
- Failures, factual-check misses, timeouts and incomplete cleanup must remain visible. Do not silently exclude them.

## Development verification

The final model/setup/launcher/desktop unit and static test suite reported **60 tests passed on Windows**. Earlier development regression runs included 196 passing tests (plus 18 subtests) and 67 standalone multi-document coverage checks. Those are test results from specific development runs, not independent proof of overall answer correctness or new-machine installer reliability.

To run the desktop-related regression suite:

```powershell
.\.venv\Scripts\python.exe -m unittest test_lofyn_model_setup test_lofyn_launcher test_lofyn_desktop test_lofyn_windows_branding test_lofyn_release_package -q
```

## Recorded performance

- Model: `qwen2.5:3b`
- Timestamp (UTC): 2026-12-19T20:51:23.603243+00:00
- CPU: 11th Gen Intel(R) Core(TM) i5-1135G7 @ 2.40GHz
- Logical CPUs: 8
- Physical RAM (GiB): 11.65
- Platform: Windows-10-10.0.26300-SP0
- Runs requested: 1
- Runs completed: 1
- Total measured run wall time: 145.48 s (including setup, excluding cleanup)

| Case | Successful / attempted | Fact checks passed | Median (s) | Min (s) | Max (s) | Observed strategy |
|---|---:|---:|---:|---:|---:|---|
| general_arithmetic | 1/1 | 1 | 11.512 | 11.512 | 11.512 | Not exposed |
| memory_setup | 1/1 | 1 | 3.052 | 3.052 | 3.052 | Not exposed |
| memory_recall | 1/1 | 1 | 3.342 | 3.342 | 3.342 | Not exposed |
| index_pdf | 1/1 | 1 | 3.276 | 3.276 | 3.276 | Not exposed |
| exact_page | 1/1 | 1 | 6.947 | 6.947 | 6.947 | Not exposed |
| hybrid_question | 1/1 | 1 | 7.376 | 7.376 | 7.376 | Not exposed |
| full_document | 1/1 | 1 | 15.528 | 15.528 | 15.528 | direct |
| index_project_folder | 1/1 | 1 | 6.635 | 6.635 | 6.635 | Not exposed |
| project_structure | 1/1 | 1 | 0.039 | 0.039 | 0.039 | Not exposed |
| multi_direct | 1/1 | 1 | 37.372 | 37.372 | 37.372 | direct_combined |
| index_reports_folder | 1/1 | 1 | 13.392 | 13.392 | 13.392 | Not exposed |
| multi_targeted | 1/1 | 1 | 36.927 | 36.927 | 36.927 | targeted_retrieval |

### Result summary

- Successful API requests: 12/12
- Expected factual checks passed: 12/12
- Synthetic benchmark conversations cleaned up: 4/4
- Comprehensive analysis mode was not included in this run.

These are single-run observations on the reported machine. They do not establish general model accuracy, statistical latency estimates or a performance advantage over other products.
