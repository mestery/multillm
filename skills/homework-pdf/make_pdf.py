'''Dependency-free printable-worksheet PDF writer.

Pure standard library (works in Pyodide / any Python 3, no pip installs).
Robust to LLM output quirks: it accepts the worksheet as a triple-quoted
string (so the model may wrap long lines freely without breaking Python)
and sanitizes stray VLM/special tokens.

Copy this whole block verbatim, then:

    WORKSHEET = r"""
    title|Solar System Vocabulary Quiz
    p|Name: ____________    Date: ____________
    h|Match the word to its meaning:
    q|1. Orbit - The path a planet takes around the Sun.
    ...
    a|1. Orbit
    """
    make_pdf("/mnt/uploads/solar_system_quiz.pdf", WORKSHEET)

Each worksheet line is `style|text`. Styles:
    title  big bold heading (the worksheet title)
    h      section heading (bold)
    q      a question / main line (auto-wrapped)
    p      plain instruction / paragraph line (auto-wrapped)
    a      answer line; the first "a" starts an "ANSWERS" page

Only base-14 fonts (Helvetica, Helvetica-Bold) are used, so any PDF reader
or printer renders it without embedded fonts. They are declared with
/Encoding /WinAnsiEncoding, which is what lets accented characters
(é, ñ, ü) and typographic punctuation (— “ ” …) render correctly.
'''
import re

_VLM_TOKEN = re.compile(r"<\s*\|?\s*[A-Za-z_][A-Za-z0-9_]*\s*\|?\s*>")
_STYLES = ("title", "p", "h", "q", "a")


def _clean(text):
    """Strip stray VLM/special tokens and collapse whitespace."""
    if text is None:
        return ""
    t = str(text).replace("\r", " ")
    t = _VLM_TOKEN.sub(" ", t)
    t = re.sub(r"[ \t]+", " ", t)
    return t.strip()


def _parse_worksheet(text):
    """Parse a triple-quoted worksheet string into [(style, text)] rows.

    A line is a new item when it starts with a known `style|` prefix; any
    other non-empty line is treated as a continuation of the previous item
    (this makes the output robust to the model wrapping long lines).
    """
    rows = []
    for raw in str(text).splitlines():
        line = raw.strip()
        if not line:
            continue
        head, has_pipe, body = line.partition("|")
        style = head.strip().lower()
        if has_pipe and style in _STYLES:
            rows.append([style, body.strip()])
        elif rows:
            rows[-1][1] = (rows[-1][1] + " " + line).strip()
        else:
            rows.append(["p", line])
    return [(s, _clean(b)) for s, b in rows]


def _wrap(text, maxchars):
    words = (w for w in text.split() if w)
    out, cur = [], ""
    for w in words:
        if not cur:
            cur = w
        elif len(cur) + 1 + len(w) <= maxchars:
            cur += " " + w
        else:
            out.append(cur)
            cur = w
    if cur:
        out.append(cur)
    return out or [""]


def _esc(s):
    return s.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")


# Characters WinAnsi (cp1252) cannot represent are folded to a close ASCII
# equivalent instead of being silently replaced with "?".
_FOLD = {
    "\u2192": "->", "\u2190": "<-", "\u2194": "<->", "\u21d2": "=>",
    "\u2265": ">=", "\u2264": "<=", "\u2260": "!=", "\u2248": "~",
    "\u2212": "-", "\u221a": "sqrt", "\u03c0": "pi", "\u221e": "inf",
    "\u2713": "(y)", "\u2717": "(n)", "\u2032": "'", "\u2033": '"',
}


def _pdf_text(text):
    """Encode worksheet text to WinAnsi bytes, folding what cp1252 lacks."""
    out = bytearray()
    for ch in text:
        try:
            out += ch.encode("cp1252")
        except UnicodeEncodeError:
            out += _FOLD.get(ch, "?").encode("ascii")
    return bytes(out)


def make_pdf(path, worksheet, width=612, height=792, margin=56):
    """Write a valid (multi-page) PDF to `path`.

    worksheet: either a triple-quoted string of `style|text` lines, or a
               list of (style, text) pairs.
    """
    if isinstance(worksheet, str):
        rows = _parse_worksheet(worksheet)
    else:
        rows = [(str(s).lower(), _clean(t)) for s, t in worksheet]

    style_size = {"title": 22, "h": 14, "q": 11, "p": 11, "a": 11}
    style_font = {"title": "F1", "h": "F1", "q": "F2", "p": "F2", "a": "F2"}
    usable = width - 2 * margin
    top = height - margin

    # Build a flat row list: [font, size, text, gap_before_pts, page_break]
    out_rows = []
    answers_started = False
    for style, text in rows:
        size = style_size.get(style, 11)
        font = style_font.get(style, "F2")
        if style == "a" and not answers_started:
            answers_started = True
            out_rows.append(["F1", 14, "ANSWERS", 0, True])
        budget = max(10, int(usable / (0.52 * size)))
        gap = {"title": 0, "h": 12, "q": 5, "p": 5, "a": 4}.get(style, 5)
        for i, seg in enumerate(_wrap(text, budget)):
            out_rows.append([font, size, seg, gap if i == 0 else 0, False])

    # Lay rows out across pages.
    pages, cur, y = [], [], None
    for (font, size, text, gap, page_break) in out_rows:
        if page_break or not cur:
            pages.append(cur)
            cur, y = [], top - size * 0.8
        else:
            y -= gap
            if y < margin:
                pages.append(cur)
                cur, y = [], top - size * 0.8
        cur.append((font, size, margin, y, text))
        y -= size * 1.42
    pages.append(cur)
    pages = [p for p in pages if p]

    # ---- assemble PDF objects ----
    obj_bytes = []

    def add(raw):
        obj_bytes.append(raw)
        return len(obj_bytes)

    n = len(pages)
    kids = " ".join(f"{5 + i} 0 R" for i in range(n))
    add(b"<< /Type /Catalog /Pages 2 0 R >>")
    add(b"<< /Type /Pages /Kids [" + kids.encode() + b"] /Count " + str(n).encode() + b" >>")
    add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold "
        b"/Encoding /WinAnsiEncoding >>")  # F1
    add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
        b"/Encoding /WinAnsiEncoding >>")       # F2
    content_num_start = 5 + n
    for i in range(n):
        res = b"<< /Font << /F1 3 0 R /F2 4 0 R >> >>"
        add(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 "
            + str(width).encode() + b" " + str(height).encode()
            + b"] /Resources " + res
            + b" /Contents " + str(content_num_start + i).encode() + b" 0 R >>"
        )
    for page in pages:
        parts = []
        for (font, size, x, y, text) in page:
            parts.append(
                b"BT /" + font.encode() + b" " + str(size).encode()
                + b" Tf 1 0 0 1 " + str(int(x)).encode() + b" " + str(int(y)).encode()
                + b" Tm (" + _pdf_text(_esc(text)) + b") Tj ET"
            )
        stream = b"\n".join(parts)
        add(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")

    # ---- serialize with correct xref offsets ----
    out = bytearray()
    out += b"%PDF-1.4\n"
    offsets = []
    for i, raw in enumerate(obj_bytes):
        offsets.append(len(out))
        out += str(i + 1).encode() + b" 0 obj\n" + raw + b"\nendobj\n"
    xref_pos = len(out)
    total = len(obj_bytes) + 1
    out += b"xref\n0 " + str(total).encode() + b"\n"
    out += b"0000000000 65535 f \n"
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += b"trailer\n<< /Size " + str(total).encode() + b" /Root 1 0 R >>\n"
    out += b"startxref\n" + str(xref_pos).encode() + b"\n%%EOF\n"

    p = path.encode() if hasattr(path, "encode") else path
    with open(p, "wb") as f:
        f.write(bytes(out))
    return path