"""Each flagged case is argued twice, then judged.

Why: the framing of an audit prompt changes the answer. Ask a model to look for fraud and it finds fraud.
Here no single prompt carries a point of view. One reviewer makes the strongest honest case that the item
needs follow-up, another makes the strongest honest innocent case, and a judge who was told to be neutral
weighs both and names the one document that would settle it.
"""
import json
from concurrent.futures import ThreadPoolExecutor

from .llm import ask, ask_json

COMPANY_NOTE = ("Context: a private company's own books. Most unusual-looking transactions have ordinary reasons. "
                "Never use the words fraud, theft or embezzlement as conclusions; say what is unexplained and what document would explain it.")

PROSECUTOR = ("You are an internal auditor. Make the strongest HONEST case that this item needs follow-up. "
              "Use only facts in the data. If the case is weak, say so plainly. " + COMPANY_NOTE)
DEFENDER = ("You are the company's controller. Make the strongest HONEST innocent explanation for this item. "
            "Use only facts in the data. If no innocent explanation fits the facts, say so plainly. " + COMPANY_NOTE)
JUDGE = ("You are a neutral reviewer with no stake in the outcome. You read two arguments about one flagged item. "
         "Choose one: ESCALATE, ROUTINE or FINE.\n"
         "ESCALATE only when the transactions themselves show a recognised control red flag: a conflict of interest "
         "(a payee tied to an employee), the same invoice or reference paid more than once, purchases broken up to stay "
         "under an approval limit, someone approving payments that benefit themselves, or payments to a payee with no "
         "business record. Name the red flag.\n"
         "ROUTINE when the item is merely unusual (large, round, new vendor, weekend, bigger than usual, a gift card or "
         "sponsorship) but nothing in the data points to one of those red flags. Missing paperwork is normal in a "
         "bank export; asking for a receipt or contract is routine, not an accusation.\n"
         "FINE when the data as recorded already explains it.\n"
         "False alarms cost staff trust and time; missed red flags cost money. " + COMPANY_NOTE)


def case_context(b, case):
    by_id = {t.txn_id: t for t in b.txns}
    flagged = [by_id[i] for i in case["txn_ids"]]
    vendors = sorted({t.vendor for t in flagged})
    history = [t.brief() for t in b.txns if t.vendor in vendors and t.txn_id not in case["txn_ids"]][-15:]
    return {
        "company_policy": {"approval_limit": b.approval_limit, "period": [b.txns[0].date.isoformat(), b.txns[-1].date.isoformat()]},
        "why_code_flagged_it": case["reasons"],
        "flagged_transactions": [t.brief() for t in flagged],
        "vendor_records": {v: b.vendors.get(v, "not in vendor list") for v in vendors},
        "other_transactions_with_same_vendor": history,
        "people": {n: e["role"] for n, e in b.employees.items()},
        "extra": case["context"],
    }


def review_case(b, case):
    ctx = json.dumps(case_context(b, case), indent=1, default=str)
    pro = ask(PROSECUTOR, f"Flagged item:\n{ctx}\n\nYour argument in under 150 words.", 600)
    con = ask(DEFENDER, f"Flagged item:\n{ctx}\n\nYour argument in under 150 words.", 600)
    verdict = ask_json(JUDGE, f"Flagged item:\n{ctx}\n\nAUDITOR'S CASE:\n{pro}\n\nCONTROLLER'S CASE:\n{con}\n\n"
                       'JSON keys: "verdict" ("escalate", "routine" or "fine"), "confidence" (0 to 1), '
                       '"summary" (one plain sentence), "document_to_confirm" (the single document that would settle it), '
                       '"amount_at_risk" (number; 0 unless escalate)', 800)
    return {**case, "argument_for_follow_up": pro.strip(), "argument_innocent": con.strip(), "judgment": verdict}


def review_all(b, cases, workers=4):
    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(lambda c: review_case(b, c), cases))
