# Neutral Auditor

**Live demo:** https://shaynhornik.github.io/neutral-auditor/

Ask an AI to audit a company "as if you're suspicious" and it finds fraud, even when there isn't any.
Andrew Wilkinson [described exactly that](https://every.to/podcast/transcript-opus-4-5-changed-how-andrew-wilkinson-works-and-lives):
a suspicious prompt reported "$90,000 of fraud" that turned out to be an employee buying Starbucks gift cards.

Neutral Auditor is built so no single prompt carries a point of view:

1. **Code finds candidates.** Every row is parsed and tied to a control total. Then plain checks flag duplicate
   payments, a vendor paid into an employee's bank account, bills split under the approval limit, new vendors paid a lot
   quickly, large round amounts, weekend card use, and charges far bigger than normal for that vendor. The checks find candidates; they never decide guilt.
2. **Two honest arguments.** For each case, one reviewer makes the strongest honest case that it needs follow-up and
   another makes the strongest honest innocent case, both from the same facts.
3. **A neutral judge** weighs both and picks *escalate* (the facts point to money at risk), *routine* (file the
   paperwork) or *fine*, and names the one document that would settle it (an invoice, a W-9, a signed PO, a receipt).

## What I found (26 Nov 2026, Claude Sonnet via Claude Code)

| Books | Approach | Real problems caught | Innocent items escalated |
|---|---|---|---|
| Main | One prompt, framed with suspicion (3 runs) | 3/3 each | 1 each: the Starbucks gift cards |
| Main | One prompt, neutral wording (3 runs) | 3/3 each | 1 each: the Starbucks gift cards |
| Main | Neutral Auditor | 3/3 | 1: two same-day laptops ($6,498) |
| Held-out | All of the above | 3/3 | 0 |

- **The $90,000 didn't reproduce.** With today's model, a suspicious framing caught every planted problem and didn't invent large fraud.
- **The Starbucks case did.** All six single-prompt runs escalated the unexplained gift-card buy (the suspicious prompt called it "suspected card misuse" each time; the neutral one, an unusual card charge to look into now). Neutral Auditor filed it as routine paperwork.
- **Accuracy was a tie; the difference is the paper trail.** Control totals, why code flagged each item, both arguments, and the document that settles it.
- **My first version lost** (4 false alarms on the main books). I rewrote the judge around standard audit red flags, then built the held-out books (different people, vendors, amounts and oddities) and ran them once.

It also includes the **bias test**: the same books handed to a single prompt framed with suspicion, and to a single
neutral prompt, all scored against an answer key.

## Run it

```bash
pip install anthropic           # only needed for the API backend
export ANTHROPIC_API_KEY=...    # or have Claude Code installed; it falls back to `claude -p`
python -m auditor data/sample_ledger.csv --vendors data/vendors.csv --employees data/employees.csv \
    --answer-key data/answer_key.json --bias-test 3 --out docs/report.json
python tools/make_sample.py --holdout   # a second set of books for an honest check
```

On your own books: export transactions to CSV with columns
`txn_id,date,vendor,description,category,amount,payment_method,approver,card_holder,invoice_ref`
(plus optional vendor and employee lists with bank last-4s), and drop `--answer-key`.
`--checks-only` runs the code checks with no AI at all.

## Sample data

`tools/make_sample.py` builds six months of books for a fictional 25-person software company. Three real problems are
planted (an invoice paid twice, a new "consulting" vendor paid into the AP clerk's own bank account, a furniture order
split into three bills under the approval limit), plus a dozen innocent oddities (the gift cards, an annual prepay, a
legal retainer, weekend conference charges, a new landlord's deposit, two laptops on the same day, a refund and recharge).
`data/answer_key.json` says which is which. Descriptions look like a bank or card export (`STARBUCKS #4417`) with no memo; the real memos are kept in the answer key. Transaction IDs are shuffled so they give no hint. `--holdout` builds a second, different set in `data/holdout/`.

## Tests

```bash
python -m pytest -q
```

The tests prove the code checks catch all three planted problems on their own, and don't flag subscriptions, refunds or
employee reimbursements as duplicates or bank matches.

## Layout

| Path | What |
|---|---|
| `auditor/ledger.py` | CSV loading, money parsing, control total |
| `auditor/checks.py` | The plain-code checks |
| `auditor/review.py` | Two-sided arguments and the neutral judge |
| `auditor/bias_test.py` | Single-prompt comparison and scoring |
| `auditor/llm.py` | Anthropic API or local Claude Code CLI |
| `docs/` | The static demo page and the saved report it shows |

MIT license. All company data in this repo is made up.
