# Docs lens: 2026-11-27-docs-4

| Kind | Found | Confirmed |
| :- | -: | -: |
| drift | 9 | 5 |
| all | 9 | 5 |

Suppressed: 0. Tracked in the backlog: 0.

## Ratchet (0)


## Fix (3)

| Location | Requirement | Claim | Proposal |
| :- | :- | :- | :- |
| `docs/specs/req-003-incoming-invoices.md:REQ-003-PRS-F002, Payee and tax representative (BG-10, BG-11)` | REQ-003-PRS-F002 | The spec makes the buyer the only party whose tax registration of another scheme is dropped without a word, reports a CII tax representative's one with a finding, and says a UBL tax representative is read as the seller's is. The code drops a UBL tax representative's cac:PartyTaxScheme of another tax scheme (for example `VA`) without any finding, so its BT-63 is lost silently. | Test first: a UBL tax representative whose `cac:PartyTaxScheme` has `cac:TaxScheme/cbc:ID` `VA` (and one with `GST`) reads with `vat_id=None` and exactly one `HAFL-DROPPED` finding naming BT-63 and quoting its value, as the CII case does. Then change `_tax_identifiers` in src/haflinger/_ubl.py: where `tax_term` is None and the party isn't the buyer, drop a `cbc:CompanyID` of another tax scheme with a finding, e.g. "BT-63 in a cac:PartyTaxScheme of the tax scheme 'VA', not VAT, is left out: 'DE124567'". The buyer keeps its silent drop. If the silence is intended, the spec must say so instead: add "and a UBL tax representative's `cac:PartyTaxScheme` of another tax scheme" to the list of what is left out without a finding, and give the reason that EN 16931 has no tax registration identifier for the tax representative. |
| `docs/specs/req-004-outgoing-invoices.md:REQ-004-PRS-F007 (document information replaced)` | REQ-004-PRS-F007 | REQ-004-PRS-F007 says embed replaces the PDF's document information with the invoice's, but embed hands factur-x a cloned PDF that merges a few entries into the input's /Info, so the input's other entries stay in the result, /Producer and any custom keys among them. | Test (tests/unit/test_pdf.py): embed into a copy of the PDF/A test file whose /Info holds /Producer and a custom key, and assert that the result's /Info holds only the entries embed sets (Title, Subject, Author, Keywords, plus factur-x's Creator, CreationDate and ModDate). Code: in `_embed`, write the source file without the input's /Info before calling `facturx.generate_from_file`, so that factur-x's entries are the only ones. If the maintainer wants to keep the merge, the spec should say so instead: "the document information's title, subject, author and keywords are the invoice's (BT-1, BT-2, BT-3's kind, BT-27); its other entries stay as the input has them". |
| `README.md:Known limits` | REQ-003-PRS-F006 | The README says Haflinger reads ZUGFeRD PDFs, and its known limits never say that a ZUGFeRD 1.0 PDF is refused. In the code, extract_xml finds the `ZUGFeRD-invoice.xml` of a 1.0 PDF, and read_invoice then refuses its `CrossIndustryDocument` root with InvoiceReadError. | Add to the known limits: "- **ZUGFeRD 1.0**: reading takes ZUGFeRD 2 / Factur-X (CII D16B); a ZUGFeRD 1.0 invoice (`CrossIndustryDocument`), alone or in a PDF, is refused with `InvoiceReadError` naming the format." Or say "ZUGFeRD 2 PDFs" where the README says what Haflinger reads. |

## Proposal (2)

| Location | Requirement | Claim | Proposal |
| :- | :- | :- | :- |
| `docs/specs/req-001-core.md:Terms, KoSIT test suite` |  | The term says every business case of the KoSIT test suite comes as a CII file and a UBL file, but the vendored suite (and its provenance README) has extension cases in only one syntax: 04.01a to 04.04a and 05.01a as UBL only, 04.05a as CII only. | "**KoSIT test suite**: the business cases of \[`itplr-kosit/xrechnung-testsuite`](...), each as a CII file, a UBL file or both: the standard cases in both syntaxes, the extension cases in one." |
| `docs/specs/req-004-outgoing-invoices.md:REQ-004-PRS-F001 (Before writing: a date that isn't a date)` | REQ-004-PRS-F001 | REQ-004-PRS-F001 lists "a date that isn't a `date`" among the refusals, but write_cii also refuses a `datetime`, which is a `date` in Python. A caller who passes one gets a refusal that the spec's list doesn't predict. | In REQ-004-PRS-F001's list of refusals before writing, write "a date that isn't a `date`, a `datetime` included," in place of "a date that isn't a `date`,", with a version bump under the specs index's change rules. The code and its test stay as they are. |
