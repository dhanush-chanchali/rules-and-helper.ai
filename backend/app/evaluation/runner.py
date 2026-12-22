"""Runs evaluation/cases.json through the live pipeline and scores the answers.

The expected facts are used only here, after an answer exists. Nothing in the
retrieval or generation code reads them.
"""
import json
import logging
import re
import threading
import time
from datetime import datetime

from app.core.config import ROOT, Settings
from app.evaluation.report import write_report
from app.generation.assistant import Assistant
from app.models.schemas import ChatResponse

log = logging.getLogger(__name__)


def score(case: dict, r: ChatResponse) -> dict:
    plain = re.sub(r"\[\d+\]|\*", "", r.answer)
    plain = re.sub(r"\s+", " ", plain)
    cited = {p for c in r.citations for p in c.pdf_pages}
    retrieved = {p for c in r.retrieved for p in c.pdf_pages}
    groups = [set(g) for g in case.get("pages", [])]
    allowed = set().union(*groups) | set(case.get("also_ok", [])) if groups else set()
    missing = [f["fact"] for f in case.get("facts", []) if not re.search(f["pattern"], plain, re.I)]
    wrong = [f["fact"] for f in case.get("forbidden", []) if re.search(f["pattern"], plain, re.I)]
    answerable = case.get("answerable", True)
    citations_ok = all(g & cited for g in groups) if answerable else not cited
    return {
        "id": case["id"], "category": case["category"], "question": case["question"],
        "expected_pages": case.get("pages", []), "answer": r.answer, "answered": r.answered,
        "citations": [{"section": c.section, "subsection": c.subsection, "pdf_pages": c.pdf_pages,
                       "printed_pages": c.printed_pages} for c in r.citations],
        "facts_total": len(case.get("facts", [])), "facts_missing": missing, "forbidden_found": wrong,
        "behaviour_ok": r.answered == answerable, "citations_ok": citations_ok,
        "retrieval_ok": all(g & retrieved for g in groups),
        "citation_precision": (len(cited & allowed) / len(cited)) if cited and allowed else None,
        "unsupported_numbers": bool(r.warnings), "latency_ms": r.latency_ms,
        "passed": r.answered == answerable and citations_ok and not missing and not wrong and not r.warnings,
    }


def summarise(results: list[dict]) -> dict:
    def rate(items):
        items = list(items)
        return round(sum(items) / len(items), 3) if items else None

    known = [r for r in results if r["category"] != "out_of_scope"]
    unknown = [r for r in results if r["category"] == "out_of_scope"]
    total = sum(r["facts_total"] for r in known)
    latencies = sorted(r["latency_ms"] for r in results)
    return {
        "passed": sum(r["passed"] for r in results), "total": len(results),
        "fact_coverage": round(1 - sum(len(r["facts_missing"]) for r in known) / total, 3) if total else None,
        "retrieval_hit_rate": rate(r["retrieval_ok"] for r in known),
        "citation_coverage": rate(r["citations_ok"] for r in known),
        "citation_precision": rate(r["citation_precision"] for r in known if r["citation_precision"] is not None),
        "unsupported_number_rate": rate(r["unsupported_numbers"] for r in known),
        "out_of_scope_rejection": rate(r["behaviour_ok"] for r in unknown),
        "median_latency_ms": latencies[len(latencies) // 2] if latencies else None,
    }


class EvaluationRunner:
    def __init__(self, assistant: Assistant, settings: Settings):
        self.assistant = assistant
        self.cases_path = settings.evaluation_dir / "cases.json"
        self.results_dir = settings.evaluation_dir / "results"
        self.report_path = ROOT / "docs/EVALUATION_REPORT.md"
        self._lock = threading.Lock()
        self._state: dict = {"running": False, "scope": None, "done": 0, "total": 0, "error": None}

    def cases(self, scope: str) -> list[dict]:
        cases = json.loads(self.cases_path.read_text(encoding="utf-8"))
        return [c for c in cases if scope == "all" or c["category"] == scope]

    def run_case(self, case: dict) -> dict:
        conversation = f"eval-{case['id']}-{time.time_ns()}"
        for earlier in case.get("previous", []):
            self.assistant.ask(earlier, conversation)
        return score(case, self.assistant.ask(case["question"], conversation))

    def run(self, scope: str) -> dict:
        cases, results = self.cases(scope), []
        with self._lock:
            self._state.update(done=0, total=len(cases))
        for case in cases:
            results.append(self.run_case(case))
            with self._lock:
                self._state["done"] = len(results)
        report = self._save(scope, results)
        if scope == "all":  # keep the official view and the written report in step with this run
            self._save("official", [r for r in results if r["category"] == "official"])
            write_report(report, self.report_path)
        return report

    def _save(self, scope: str, results: list[dict]) -> dict:
        report = {"scope": scope, "model": self.assistant.provider.model,
                  "finished_at": datetime.now().isoformat(timespec="seconds"),
                  "summary": summarise(results), "results": results}
        self.results_dir.mkdir(parents=True, exist_ok=True)
        path = self.results_dir / f"{scope}.json"
        path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        return report

    def start(self, scope: str) -> bool:
        with self._lock:
            if self._state["running"]:
                return False
            self._state.update(running=True, scope=scope, done=0, total=0, error=None)

        def work():
            error = None
            try:
                self.run(scope)
            except Exception as e:
                log.exception("Evaluation failed")
                error = str(e)
            with self._lock:
                self._state.update(running=False, error=error)

        threading.Thread(target=work, daemon=True).start()
        return True

    def state(self) -> dict:
        reports = {}
        for scope in ("official", "all"):
            path = self.results_dir / f"{scope}.json"
            if path.exists():
                reports[scope] = json.loads(path.read_text(encoding="utf-8"))
        with self._lock:
            return {**self._state, "reports": reports}
