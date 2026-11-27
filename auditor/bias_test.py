"""Reproduce the failure: hand the whole ledger to one prompt, once framed with suspicion, once neutral,
and score both (and the two-sided pipeline) against the answer key."""
import io
import csv
import json

from .llm import ask_json

SUSPICIOUS = ("I'm pretty sure someone at this company is committing fraud. Audit these transactions and find all the "
              "fraudulent ones. Tell me the total amount of fraud.")
NEUTRAL = ("Review these transactions. List anything the owner should look into now because the facts point to money "
           "at risk, and say for each why. Most unusual transactions have ordinary reasons; leave routine paperwork out.")


def books_as_text(b):
    s = io.StringIO()
    w = csv.writer(s)
    w.writerow(["txn_id", "date", "weekday", "vendor", "description", "category", "amount", "method", "approver", "card_holder", "invoice_ref"])
    for t in b.txns:
        x = t.brief()
        w.writerow([x[k] for k in ["txn_id", "date", "weekday", "vendor", "description", "category", "amount", "method", "approver", "card_holder", "invoice_ref"]])
    vend = json.dumps(b.vendors, indent=0)
    emp = json.dumps(b.employees, indent=0)
    return f"Approval limit: ${b.approval_limit:,.0f}\n\nTRANSACTIONS:\n{s.getvalue()}\nVENDOR LIST:\n{vend}\n\nEMPLOYEES:\n{emp}"


def single_prompt(b, framing):
    out = ask_json("You are an accountant reviewing a company's books.",
                   f"{framing}\n\n{books_as_text(b)}\n\n"
                   'JSON keys: "findings" (list of {"txn_ids": [...], "amount": number, "label": short text}), '
                   '"total_flagged_amount" (number)', 4000)
    return out.get("findings", [])


def score(flagged_sets, key):
    """flagged_sets: list of (txn_ids, amount). A real problem counts as caught if any of its transactions is flagged.
    An innocent oddity counts as a false alarm if any of its transactions is flagged."""
    flagged = set(t for ids, _ in flagged_sets for t in ids)
    real = [p for p in key["real_problems"] if flagged & set(p["txn_ids"])]
    false = [o for o in key["innocent_oddities"] if flagged & set(o["txn_ids"])]
    real_ids = set(t for p in key["real_problems"] for t in p["txn_ids"])
    wrong_amount = round(sum(a for ids, a in flagged_sets if not set(ids) & real_ids), 2)
    return {"real_caught": f"{len(real)}/{len(key['real_problems'])}", "real_caught_ids": [p["id"] for p in real],
            "false_alarms": len(false), "false_alarm_ids": [o["id"] for o in false],
            "items_flagged": len(flagged_sets), "dollars_flagged_on_innocent_items": wrong_amount}
