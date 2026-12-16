"""A minimal PDF writer for invented settlements; real ones never enter the repo (ADR-0004)."""

from collections.abc import Sequence

_TOP = 800
_LEADING = 14
_LEFT = 40


def _pdf_string(text: str) -> bytes:
    # Helvetica with WinAnsiEncoding reads cp1252 bytes, so umlauts survive extraction.
    raw = text.encode("cp1252")
    return b"(" + raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)") + b")"


def _content(lines: Sequence[str]) -> bytes:
    parts = [b"BT /F1 10 Tf"]
    for number, line in enumerate(lines):
        y = _TOP - number * _LEADING
        parts.append(b"1 0 0 1 %d %d Tm " % (_LEFT, y) + _pdf_string(line) + b" Tj")
    parts.append(b"ET")
    return b"\n".join(parts)


def write_pdf(lines: Sequence[str]) -> bytes:
    """A one-page PDF in Helvetica with one line of text per entry, top to bottom."""
    content = _content(lines)
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    for offset in offsets:
        out += b"%010d 00000 n \n" % offset
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1,
        xref,
    )
    return bytes(out)
