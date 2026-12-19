"""Local AyushAI release benchmark (Python 3.10+, standard library only).

Run with the FastAPI server and Ollama already running:
    python -X utf8 benchmark_ayushai.py --model qwen2.5:3b

Uses only generated fixtures and newly-created conversations. By default
the benchmark deletes its own conversations after the run. It does not
read or delete your existing conversations or change model settings.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import re
import socket
import statistics
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, ProxyHandler


def local_url(value):
    parsed = urlsplit(value)
    if (parsed.scheme != "http" or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}
            or parsed.username or parsed.password or parsed.path not in {"", "/"}
            or parsed.query or parsed.fragment):
        raise argparse.ArgumentTypeError("Use a local HTTP API URL, e.g. http://127.0.0.1:8000")
    return value.rstrip("/")


class APIError(Exception):
    pass


class APITimeout(APIError):
    pass


class Client:
    def __init__(self, base, timeout):
        self.base, self.timeout = base, timeout
        self.opener = build_opener(ProxyHandler({}))

    def request(self, method, path, payload=None, multipart=None):
        headers = {"Accept": "application/json"}
        body = None
        if payload is not None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if multipart is not None:
            boundary = "AyushAI-" + uuid.uuid4().hex
            parts = []
            for field, value, filename, mime in multipart:
                parts.append(("--" + boundary + "\r\n").encode())
                disposition = f'Content-Disposition: form-data; name="{field}"'
                if filename:
                    disposition += f'; filename="{filename}"'
                parts.append((disposition + "\r\n").encode())
                if mime:
                    parts.append(("Content-Type: " + mime + "\r\n").encode())
                parts.append(b"\r\n")
                parts.append(value if isinstance(value, bytes) else value.encode("utf-8"))
                parts.append(b"\r\n")
            parts.append(("--" + boundary + "--\r\n").encode())
            body = b"".join(parts)
            headers["Content-Type"] = "multipart/form-data; boundary=" + boundary
        request = Request(self.base + path, data=body, headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            raise APIError(f"HTTP {error.code}: {detail[:400]}") from error
        except (TimeoutError, socket.timeout) as error:
            raise APITimeout("Request timed out; the backend may still be processing it.") from error
        except URLError as error:
            if isinstance(error.reason, (TimeoutError, socket.timeout)):
                raise APITimeout("Request timed out; the backend may still be processing it.") from error
            raise APIError(f"Could not reach local API: {error.reason}") from error
        except (ValueError, UnicodeError) as error:
            raise APIError("The API returned an invalid JSON response.") from error
        if not isinstance(result, dict):
            raise APIError("Expected a JSON object from API.")
        return result


def synthetic_pdf():
    """Two-page PDF with real selectable text; no PDF library required."""
    lines = [
        ["AyushAI benchmark notes - page one", "Northern station verification code: NORTH-7319.",
         "The northern station uses a wired connection."],
        ["AyushAI benchmark notes - page two", "Southern station verification code: SOUTH-2048.",
         "The southern station uses a wireless connection."],
    ]
    def stream(page_lines):
        commands = ["BT", "/F1 16 Tf", "50 750 Td"]
        for index, line in enumerate(page_lines):
            if index:
                commands.append("0 -32 Td")
            value = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            commands.append(f"({value}) Tj")
        commands.append("ET")
        body = "\n".join(commands).encode("ascii")
        return b"<< /Length " + str(len(body)).encode() + b" >>\nstream\n" + body + b"\nendstream"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 6 0 R >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 7 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        stream(lines[0]), stream(lines[1]),
    ]
    pdf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for number, obj in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf.extend(f"{number} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode())
    pdf.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return bytes(pdf)


def report(company, revenue, profit, domain):
    header = (f"# {company} - Annual Report\n\nAnnual revenue: USD {revenue}.\n"
              f"Annual operating profit: USD {profit}.\nPrimary business: {domain}.\n")
    paragraph = ("The operations team maintains detailed documentation for internal processes, "
                 "reviews service reliability, checks automated tests, conducts quality reviews, "
                 "and collects feedback from customers. Teams collaborate to improve the consistency "
                 "of releases and track outstanding issues. Internal meetings cover process "
                 "improvements, technical planning, and routine operational checks.")
    # Long enough to require targeted retrieval under the app's current context budget.
    return (header + "\n\n".join(f"\nOperational review {i}: {paragraph}" for i in range(1, 25))).encode()


PROJECT = {
    "main.py": b"from src.utils import add\n\nprint(add(5, 3))\n",
    "src/utils.py": b"def add(a, b):\n    return a + b\n",
    "README.md": b"# Benchmark calculator\nA simple Python calculator demonstrating addition.\n",
}
REPORTS = {
    "alpha_report.txt": report("Alpha Technologies", "12,500,000", "2,500,000", "enterprise software"),
    "beta_report.txt": report("Beta Technologies", "18,000,000", "3,600,000", "cloud infrastructure"),
}


def folder_parts(folder_name, files):
    parts = [("folder_name", folder_name, None, None)]
    for relative_path, content in files.items():
        parts.append(("files", content, relative_path.rsplit("/", 1)[-1], "application/octet-stream"))
        parts.append(("relative_paths", folder_name + "/" + relative_path, None, None))
    return parts


def number_in(answer, value):
    return bool(re.search(r"(?<![\w.])" + re.escape(str(value)) + r"(?!\w|\.\d)", answer))


def contains_all(*terms):
    return lambda answer: all(term.casefold() in answer.casefold() for term in terms)


def revenues_present(answer):
    # Accept common comma, space, decimal-million and M formatting.
    text = re.sub(r"(?<=\d)[,\u00a0 ](?=\d)", "", answer.casefold())
    return bool(re.search(r"(?:\b12500000\b|\b12\.5\s*(?:million|m)\b)", text)
                and re.search(r"(?:\b18000000\b|\b18(?:\.0+)?\s*(?:million|m)\b)", text))


def system_info():
    result = {
        "platform": platform.platform(),
        "architecture": platform.machine(),
        "python": platform.python_version(),
        "logical_cpu_count": os.cpu_count(),
        "cpu": platform.processor() or None,
        "physical_ram_gib": None,
    }
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
                result["cpu"] = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
        except OSError:
            pass
        try:
            import ctypes
            class MemoryStatus(ctypes.Structure):
                _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [
                    (name, ctypes.c_uint64) for name in
                    ("total_phys", "avail_phys", "total_page", "avail_page", "total_virt", "avail_virt", "avail_extended")]
            memory = MemoryStatus()
            memory.length = ctypes.sizeof(memory)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
                result["physical_ram_gib"] = round(memory.total_phys / (1024**3), 2)
        except (OSError, AttributeError):
            pass
    elif sys.platform.startswith("linux"):
        try:
            result["physical_ram_gib"] = round(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / (1024**3), 2)
        except (ValueError, OSError):
            pass
    return result


class Benchmark:
    def __init__(self, client, args):
        self.client, self.args = client, args
        self.rows = []
        self.owned = set()
        self.unsafe_cleanup = set()
        self.cleanup = []
        self.run_number = 0
        self.first_generation = True

    def create(self):
        result = self.client.request("POST", "/api/conversations")
        cid = result.get("id")
        if type(cid) is not int or cid < 1:
            raise APIError("Conversation creation did not return a valid ID.")
        self.owned.add(cid)
        return cid

    def timed(self, case, kind, cid, operation, check, expected=None, detail=None):
        print(f"  [{case}] Running...", flush=True)
        row = {"run": self.run_number, "case": case, "kind": kind, "conversation_id": cid,
               "expected_route": expected, "status": "error", "fact_check": None, "detail": detail or ""}
        self.rows.append(row)
        started = time.perf_counter()
        try:
            data = operation()
            row["wall_seconds"] = round(time.perf_counter() - started, 3)
            row["status"] = "ok"
            row["fact_check"] = check(data)
            if kind == "chat":
                row["response"] = data.get("response")
                row["analysis"] = data.get("analysis")
                analysis = row["analysis"]
                if isinstance(analysis, dict):
                    row["observed_strategy"] = analysis.get("strategy") or analysis.get("analysis_mode")
                    row["model_seconds"] = analysis.get("total_duration_seconds")
                    row["model_calls"] = analysis.get("total_model_calls")
                    row["input_tokens"] = analysis.get("total_input_tokens")
                    row["output_tokens"] = analysis.get("total_output_tokens")
                    row["citation_detected"] = (analysis.get("citations") or {}).get("has_evidence_citations")
                    row["files_with_evidence"] = (analysis.get("coverage") or {}).get("contributing_documents")
                    row["generation_complete"] = analysis.get("generation_complete", (analysis.get("coverage") or {}).get("response_complete"))
            else:
                row["result"] = data
            print(f"    {row['wall_seconds']:.3f}s | {'PASS' if row['fact_check'] else 'REVIEW'}"
                  + (f" | {row.get('observed_strategy')}" if row.get("observed_strategy") else ""), flush=True)
            return data
        except (KeyboardInterrupt, APITimeout) as error:
            self.unsafe_cleanup.add(cid)
            row["wall_seconds"] = round(time.perf_counter() - started, 3)
            row["status"] = "interrupted" if isinstance(error, KeyboardInterrupt) else "timeout"
            row["error"] = str(error) or "Interrupted; server may still be working."
            print("    " + row["status"].upper() + ": " + row["error"], flush=True)
            # Avoid overlapping a still-running timed-out generation with more requests.
            raise
        except Exception as error:
            row["wall_seconds"] = round(time.perf_counter() - started, 3)
            row["error"] = str(error)
            print(f"    ERROR: {row['error']}", flush=True)
            return None

    def chat(self, cid, case, question, expected, fact, folder=None):
        payload = {"message": question, "conversation_id": cid, "model": self.args.model}
        if folder:
            payload["folder_id"] = folder
        first = self.first_generation
        if case != "project_structure":
            self.first_generation = False
        note = "First generation of benchmark; model may already be loaded" if first else ""
        def verify(data):
            answer = data.get("response")
            return isinstance(answer, str) and bool(answer.strip()) and bool(fact(answer))
        return self.timed(case, "chat", cid, lambda: self.client.request("POST", "/api/chat", payload),
                          verify, expected, note)

    def upload_pdf(self, cid):
        return self.timed("index_pdf", "indexing", cid,
            lambda: self.client.request("POST", f"/api/conversations/{cid}/documents",
                multipart=[("file", synthetic_pdf(), "benchmark_notes.pdf", "application/pdf")]),
            lambda data: data.get("success") is True and (data.get("document") or {}).get("status") == "ready",
            detail="2-page generated PDF")

    def upload_folder(self, cid, case, name, files):
        return self.timed(case, "indexing", cid,
            lambda: self.client.request("POST", f"/api/conversations/{cid}/folders",
                                        multipart=folder_parts(name, files)),
            lambda data: bool(data.get("success")) and (data.get("folder") or {}).get("successful_count") == len(files),
            detail=f"{len(files)} files; {sum(map(len, files.values()))} bytes before multipart")

    def skip(self, cid, cases, reason):
        for case, expected in cases:
            self.rows.append({"run": self.run_number, "case": case, "kind": "chat",
                              "conversation_id": cid, "expected_route": expected, "status": "skipped",
                              "fact_check": None, "detail": reason})
            print(f"  [{case}] SKIPPED: {reason}", flush=True)

    def cycle(self):
        print(f"\n=== Run {self.run_number}/{self.args.runs} | {self.args.model} ===")
        general = self.create()
        self.chat(general, "general_arithmetic", "What is 15 + 27?", "general_chat", lambda a: number_in(a, 42))
        self.chat(general, "memory_setup", "My benchmark project is named Cedar-7294. Remember this name and repeat it exactly to confirm.",
                  "general_chat", contains_all("Cedar-7294"))
        self.chat(general, "memory_recall", "What is my benchmark project name?",
                  "general_chat", contains_all("Cedar-7294"))

        pdf_cid = self.create()
        upload = self.upload_pdf(pdf_cid)
        if upload and upload.get("success") and (upload.get("document") or {}).get("status") == "ready":
            self.chat(pdf_cid, "exact_page", "What is the verification code on page 2 of benchmark_notes.pdf?",
                      "exact_retrieval", contains_all("SOUTH-2048"))
            self.chat(pdf_cid, "hybrid_question", "Which type of connection does the northern station use?",
                      "hybrid_retrieval", contains_all("wired"))
            self.chat(pdf_cid, "full_document", "Summarize the entire benchmark_notes.pdf file, including both verification codes.",
                      "full_document", contains_all("NORTH-7319", "SOUTH-2048"))
        else:
            self.skip(pdf_cid, [("exact_page", "exact_retrieval"),
                               ("hybrid_question", "hybrid_retrieval"),
                               ("full_document", "full_document")], "PDF did not finish indexing")

        project_cid = self.create()
        uploaded = self.upload_folder(project_cid, "index_project_folder", "Benchmark_Project", PROJECT)
        folder = (uploaded.get("folder") or {}).get("folder_id") if uploaded else None
        if folder and uploaded["folder"].get("successful_count") == len(PROJECT):
            self.chat(project_cid, "project_structure", "Show project structure", "project_structure",
                      contains_all("main.py", "utils.py", "README.md"), folder)
            self.chat(project_cid, "multi_direct", "Explain how main.py and utils.py work together. What does the program print?",
                      "multi_document (direct expected)", lambda a: contains_all("add")(a) and number_in(a, 8), folder)
        else:
            self.skip(project_cid, [("project_structure", "project_structure"),
                                   ("multi_direct", "multi_document (direct expected)")], "Project folder incomplete")

        reports_cid = self.create()
        uploaded = self.upload_folder(reports_cid, "index_reports_folder", "Benchmark_Reports", REPORTS)
        folder = (uploaded.get("folder") or {}).get("folder_id") if uploaded else None
        if folder and uploaded["folder"].get("successful_count") == len(REPORTS):
            self.chat(reports_cid, "multi_targeted",
                      "Compare the annual revenue across these two reports. Cite the sources using [D1] and [D2].",
                      "multi_document (targeted expected)", revenues_present, folder)
            if self.args.comprehensive:
                self.chat(reports_cid, "multi_comprehensive",
                          "Summarize the entire contents of both reports, including all financial figures and operational practices.",
                          "multi_document (comprehensive expected)", revenues_present, folder)
        else:
            cases = [("multi_targeted", "multi_document (targeted expected)")]
            if self.args.comprehensive:
                cases.append(("multi_comprehensive", "multi_document (comprehensive expected)"))
            self.skip(reports_cid, cases, "Reports folder incomplete")

    def clean(self):
        if self.args.keep_conversations:
            self.cleanup = [{"id": cid, "status": "kept by request"} for cid in sorted(self.owned)]
            return
        for cid in sorted(self.owned):
            if cid in self.unsafe_cleanup:
                self.cleanup.append({"id": cid, "status": "left for manual cleanup; request may still be running"})
                continue
            try:
                result = self.client.request("DELETE", f"/api/conversations/{cid}")
                self.cleanup.append({"id": cid, "status": "deleted" if result.get("deleted") is True else "not confirmed"})
            except Exception as error:
                self.cleanup.append({"id": cid, "status": "cleanup failed", "error": str(error)})


def grouped(rows):
    cases = {}
    for row in rows:
        cases.setdefault(row["case"], []).append(row)
    result = []
    for case, samples in cases.items():
        ok = [s for s in samples if s["status"] == "ok"]
        times = [s["wall_seconds"] for s in ok]
        result.append({
            "case": case, "kind": samples[0]["kind"], "attempts": len(samples), "success": len(ok),
            "fact_pass": sum(s.get("fact_check") is True for s in ok),
            "median_seconds": round(statistics.median(times), 3) if times else None,
            "min_seconds": min(times) if times else None, "max_seconds": max(times) if times else None,
            "observed_strategies": ", ".join(sorted({s["observed_strategy"] for s in ok if s.get("observed_strategy")})),
        })
    return result


def save_results(directory, details, rows):
    directory.mkdir(parents=True, exist_ok=False)
    summary = grouped(rows)
    details["summary"] = summary
    details["cases"] = rows
    (directory / "results.json").write_text(json.dumps(details, indent=2, ensure_ascii=False), encoding="utf-8")
    fields = ["case", "kind", "attempts", "success", "fact_pass", "median_seconds", "min_seconds", "max_seconds", "observed_strategies"]
    with (directory / "summary.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(summary)
    hw = details["hardware"]
    lines = [
        "# AyushAI local benchmark", "", f"- Model: `{details['model']}`",
        f"- Timestamp (UTC): {details['timestamp_utc']}", f"- CPU: {hw.get('cpu') or 'Not detected'}",
        f"- Logical CPUs: {hw.get('logical_cpu_count')}", f"- Physical RAM (GiB): {hw.get('physical_ram_gib')}",
        f"- Platform: {hw['platform']}", f"- Runs requested: {details['requested_runs']}",
        f"- Runs completed: {details['completed_runs']}", f"- Total measured run wall time: {details['elapsed_seconds']:.2f} s (including setup, excluding cleanup)",
        "", "| Case | Successful / attempted | Fact checks passed | Median (s) | Min (s) | Max (s) | Observed strategy |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for row in summary:
        values = [row["case"], f"{row['success']}/{row['attempts']}", str(row["fact_pass"]),
                  *[str(row[key]) if row[key] is not None else "—" for key in ("median_seconds", "min_seconds", "max_seconds")],
                  row["observed_strategies"] or "Not exposed"]
        lines.append("| " + " | ".join(values) + " |")
    lines.extend([
        "", "## Interpretation",
        "- Wall time includes HTTP, retrieval, indexing or generation as applicable.",
        "- First generation is not a guaranteed cold model load. Subsequent requests may use a resident model.",
        "- Model duration, calls, token counts and citation diagnostics are recorded only when the API provides them.",
        "- A factual check is a narrow literal sanity check, not semantic accuracy or citation verification.",
        "- Expected routes are test intent; only returned analysis strategies are confirmed by the API. Inspect Uvicorn's query-route logs for other routes.",
        "- No peak memory, GPU utilization, first-token latency, or throughput is inferred.",
        "- With one run, median/min/max are the same single observation and not statistical estimates.",
        "- Results apply to this machine, installed model version, settings and workload.",
        "", "## Cleanup",
        *[f"- Conversation {entry['id']}: {entry['status']}" for entry in details["cleanup"]],
    ])
    if details["fatal_error"]:
        lines.extend(["", "## Run interrupted", details["fatal_error"]])
    (directory / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n=== Summary ===")
    for r in summary:
        print(f"{r['case']:24s} {r['success']}/{r['attempts']} HTTP | {r['fact_pass']} checks | {str(r['median_seconds']):>8s} s")
    print("\nSaved results:", directory.resolve())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="qwen2.5:3b", help="Exactly one installed Ollama model")
    parser.add_argument("--base-url", type=local_url, default="http://127.0.0.1:8000")
    parser.add_argument("--runs", type=int, choices=range(1, 6), default=1, metavar="1-5")
    parser.add_argument("--timeout", type=int, default=600, help="Per-request socket timeout (seconds)")
    parser.add_argument("--comprehensive", action="store_true", help="Also run the potentially slow exhaustive document analysis")
    parser.add_argument("--keep-conversations", action="store_true", help="Leave only benchmark conversations for manual review")
    parser.add_argument("--output-dir", type=Path, default=Path("benchmark_results"))
    args = parser.parse_args()
    if not 30 <= args.timeout <= 3600:
        parser.error("--timeout must be between 30 and 3600 seconds")
    client = Client(args.base_url, args.timeout)
    try:
        health = client.request("GET", "/api/health")
        if health.get("status") != "ok":
            raise APIError("Backend health check did not return ok.")
        models = client.request("GET", "/api/models").get("models", [])
        installed = {m["name"]: m for m in models if isinstance(m, dict) and "name" in m}
        if args.model not in installed:
            raise APIError(f"Model {args.model!r} is not installed. Installed: {', '.join(installed) or '(none)'}")
    except APIError as error:
        print("Cannot start benchmark:", error, file=sys.stderr)
        return 1
    hw = system_info()
    print("AyushAI local benchmark |", args.model, "|", hw["cpu"], "|", hw["physical_ram_gib"], "GiB RAM")
    print("Only new synthetic conversations will be created. Existing chats are not used.")
    bench = Benchmark(client, args)
    started = time.perf_counter()
    timestamp = datetime.now(timezone.utc)
    completed = 0
    fatal = None
    try:
        for i in range(1, args.runs + 1):
            bench.run_number = i
            bench.cycle()
            completed += 1
    except (APIError, KeyboardInterrupt) as error:
        fatal = str(error) or "Benchmark interrupted."
        print("Stopped:", fatal, file=sys.stderr)
    finally:
        elapsed = time.perf_counter() - started
        bench.clean()
        details = {
            "timestamp_utc": timestamp.isoformat(), "hardware": hw, "model": args.model,
            "installed_model_info": installed[args.model], "requested_runs": args.runs,
            "completed_runs": completed, "comprehensive": args.comprehensive,
            "elapsed_seconds": round(elapsed, 3), "fatal_error": fatal,
            "cleanup": bench.cleanup,
        }
        directory = args.output_dir / (timestamp.strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6])
        save_results(directory, details, bench.rows)
    if fatal or any(row["status"] != "ok" for row in bench.rows):
        return 1
    if any(row["fact_check"] is not True for row in bench.rows) or any(
            item["status"] not in {"deleted", "kept by request"} for item in bench.cleanup):
        print("Some factual checks or cleanup need review. See results.json.")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
