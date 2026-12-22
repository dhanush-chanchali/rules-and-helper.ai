"""python -m app.evaluation [official|all] -> runs the suite; "all" also writes docs/EVALUATION_REPORT.md"""
import sys

from app.core.services import build_services


def main() -> int:
    scope = sys.argv[1] if len(sys.argv) > 1 else "all"
    runner = build_services().evaluator
    if problem := runner.assistant.provider.check():
        print(problem)
        return 2
    report = runner.run(scope)
    for r in report["results"]:
        print("PASS" if r["passed"] else "FAIL", r["id"], f"{r['latency_ms'] / 1000:.1f}s", r["question"][:70],
              "" if r["passed"] else {k: r[k] for k in ("facts_missing", "forbidden_found", "citations_ok", "behaviour_ok", "unsupported_numbers")})
    print(report["summary"])
    return 0 if report["summary"]["passed"] == report["summary"]["total"] else 1


sys.exit(main())
