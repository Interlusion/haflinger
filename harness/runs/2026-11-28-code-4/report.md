# Code lens: 2026-11-28-code-4

| Kind | Found | Confirmed |
| :- | -: | -: |
| lost-on-the-way | 2 | 2 |
| missed-pattern | 1 | 1 |
| rule-twice | 0 | 0 |
| wrong-outcome | 0 | 0 |
| all | 3 | 3 |

Suppressed: 0. Tracked in the backlog: 0.

## Ratchet (0)


## Fix (1)

| Location | Requirement | Claim | Proposal |
| :- | :- | :- | :- |
| `src/haflinger/pdf.py:embed` | REQ-004-PRS-F007 | embed's refusal of an XML whose BT-24 is not the profile it writes quotes BT-24 with a bare repr. Every other reason or finding that quotes BT-24 uses `_xml.quoted`, which shortens a long value to its start and end. So for a long BT-24, embed's reason holds the whole value, and then the shortened copy that `_no_profile` adds. | Test in tests/unit/test_pdf.py: embed a CII XML whose BT-24 is `urn:cen.eu:en16931:2017#compliant#` plus 100,000 `x`, and assert that the InvoiceWriteError's reason is under 1,000 characters, as REQ-004-PRS-F001's Definition of Done asks of write_cii's reasons. Change: in `pdf.embed`, import `quoted` from `haflinger._xml` and write `f" this is {opened.document} with BT-24 {quoted(specification_id)}"`. |

## Proposal (1)

| Location | Requirement | Claim | Proposal |
| :- | :- | :- | :- |
| `src/haflinger/_cii.py:_write_payment_means` | REQ-004-PRS-F001 | A credit transfer (BG-17) that holds only its provider (BT-86) is written as a payment means with a bare ram:BICID, because the empty ram:PayeePartyCreditorFinancialAccount is removed. Under any means code other than 30 or 58, no official rule fires, so write_cii hands out a document in which the model's BG-17 no longer exists, and reading it back drops BT-86. | Test: `write_cii(replace(INVOICE, payment_instructions=PaymentInstructions(means_code="42", credit_transfers=(CreditTransfer(provider_id="EXMPDEFFXXX"),))))` should raise InvoiceWriteError naming BG-17 and BT-84. Today it returns a document whose read-back has no credit transfer. Change, starting in REQ-004-PRS-F001's list of refusals before writing: in `_checked_instructions`, refuse a credit transfer that holds BT-86 without an account (BT-84 or BT-85), so without anything the reader takes as BG-17: `raise InvoiceWriteError("BG-17 holds a credit transfer whose provider (BT-86) has no account (BT-84)")`. Like BG-18's check, this covers what EN 16931's BR-50 requires and CEN's CII rules check only under codes 30 and 58. |
