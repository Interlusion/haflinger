"""The exceptions Haflinger raises instead of a result."""

from haflinger._findings import Finding


class InvoiceReadError(ValueError):
    """An input reading or validation refuses, with the reason (REQ-003-PRS-F006)."""


class NoInvoiceError(InvoiceReadError):
    """A readable PDF that holds no embedded invoice under the names Haflinger takes for one,
    such as a scanned paper invoice: no e-invoice, where other refusals of a PDF are e-invoices
    that failed (REQ-003-PRS-F007)."""


class InputTooLargeError(InvoiceReadError):
    """Input, or an invoice embedded in a PDF, larger than the caller's `max_size`
    (REQ-001-PRS-NF003)."""


class TimeLimitError(InvoiceReadError):
    """A time limit passed: the official rules didn't end within `timeout` (REQ-002-PRS-NF004),
    or looking for the invoice in a PDF took more than 3 s (REQ-003-PRS-F007). No verdict on
    the invoice: the rules may end on a later try or with a higher `timeout`; a PDF takes
    milliseconds, and one past its 3 s is hostile or malformed and fails again."""


class InvoiceWriteError(ValueError):
    """An invoice writing refuses, with the reason (REQ-004-PRS-F001, REQ-004-PRS-F007). From
    `write_cii`: before writing without findings or document, after writing with the findings
    and the written CII. From `haflinger.pdf.embed`: where the given XML fails the XML Schema or
    the rules, or the rules can't check it, with the findings and that XML as `document`;
    otherwise, a written PDF that fails its checks included, without either."""

    def __init__(
        self, reason: str, *, findings: tuple[Finding, ...] = (), document: bytes | None = None
    ) -> None:
        super().__init__(reason)
        self.findings = findings
        self.document = document
