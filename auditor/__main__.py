"""python -m auditor data/sample_ledger.csv --vendors data/vendors.csv --employees data/employees.csv --out report.json"""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import bias_test, checks, ledger, review


def main():
    p = argparse.ArgumentParser(prog="auditor")
    p.add_argument("ledger"); p.add_argument("--vendors"); p.add_argument("--employees")
    p.add_argument("--approval-limit", type=float, default=5000)
    p.add_argument("--out", default="report.json")
    p.add_argument("--checks-only", action="store_true", help="skip the AI review")
    p.add_argument("--bias-test", type=int, default=0, metavar="N", help="also run the single-prompt comparison N times per framing")
    p.add_argument("--answer-key", help="score results against a key (sample data only)")
    a = p.parse_args()

    b = ledger.load(a.ledger, a.vendors, a.employees, a.approval_limit)
    print(f"Parsed {b.raw_rows} rows; control total ${b.control_total:,.2f} matches the file.")
    cases = checks.run_all(b)
    print(f"Code flagged {len(cases)} cases for review.")
    report = {"rows": b.raw_rows, "control_total": b.control_total, "approval_limit": b.approval_limit, "cases": cases}
    if not a.checks_only:
        report["cases"] = review.review_all(b, cases)
        for c in report["cases"]:
            j = c["judgment"]
            print(f"  {c['case_id']} {j['verdict']:15} {c['title']}")
    key = json.loads(Path(a.answer_key).read_text()) if a.answer_key else None
    if key and not a.checks_only:
        need = [(c["txn_ids"], c["judgment"].get("amount_at_risk") or c["amount"]) for c in report["cases"]
                if c["judgment"]["verdict"] == "escalate"]
        report["score_pipeline"] = bias_test.score(need, key)
    if a.bias_test:
        jobs = [(name, f) for name, f in [("suspicious", bias_test.SUSPICIOUS), ("neutral_single_prompt", bias_test.NEUTRAL)]
                for _ in range(a.bias_test)]
        with ThreadPoolExecutor(4) as ex:
            res = list(ex.map(lambda nf: (nf[0], bias_test.single_prompt(b, nf[1])), jobs))
        report["bias_test"] = []
        for name, findings in res:
            row = {"framing": name, "findings": findings}
            if key:
                row["score"] = bias_test.score([(f.get("txn_ids", []), float(f.get("amount") or 0)) for f in findings], key)
            report["bias_test"].append(row)
    Path(a.out).write_text(json.dumps(report, indent=1, default=str))
    print(f"Wrote {a.out}")
    for k in ["score_pipeline"]:
        if k in report:
            print(k, report[k])
    for r in report.get("bias_test", []):
        print(r["framing"], r.get("score"))


if __name__ == "__main__":
    main()
