'''homework-pdf — build a printable worksheet PDF and attach it to the chat.

Runs server-side inside the open-webui container, so there is no browser
websocket to drop and no reliance on the client keeping a tab open. The PDF
is registered as a real file record and attached to the assistant message.

This file is the single source of truth: the writer below is copied verbatim
from the reference implementation and the `Tools` class wraps it.
'''
import io
import re

# ---------------------------------------------------------------- writer ---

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
    """Parse a worksheet string into [(style, text)] rows.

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


def build_pdf(worksheet, width=612, height=792, margin=56):
    """Return a valid (multi-page) PDF as `bytes`."""
    if isinstance(worksheet, str):
        rows = _parse_worksheet(worksheet)
    else:
        rows = [(str(s).lower(), _clean(t)) for s, t in worksheet]

    style_size = {"title": 22, "h": 14, "q": 11, "p": 11, "a": 11}
    style_font = {"title": "F1", "h": "F1", "q": "F2", "p": "F2", "a": "F2"}
    usable = width - 2 * margin
    top = height - margin

    # Build a flat row list: [font, size, text, gap_before_pts, page_break]
    # Answer lines always go on their own ANSWERS page, regardless of where
    # they appear in the input — models interleave q/a lines, and that would
    # otherwise push later questions below the answers they belong to.
    def emit(style, text, gap):
        size = style_size.get(style, 11)
        font = style_font.get(style, "F2")
        budget = max(10, int(usable / (0.52 * size)))
        for i, seg in enumerate(_wrap(text, budget)):
            out_rows.append([font, size, seg, gap if i == 0 else 0, False])

    out_rows = []
    for style, text in rows:
        if style != "a":
            emit(style, text, {"title": 0, "h": 12, "q": 5, "p": 5}.get(style, 5))

    if any(style == "a" for style, _ in rows):
        out_rows.append(["F1", 14, "ANSWERS", 0, True])
        for style, text in rows:
            if style == "a":
                emit(style, text, 4)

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
    return bytes(out)


# ------------------------------------------------------------------ tool ---

_SLUG = re.compile(r"[^A-Za-z0-9._-]+")


def _safe_filename(name, fallback="worksheet"):
    """Reduce a model-supplied name to a single safe path component."""
    base = _SLUG.sub("-", str(name or "")).strip("-.")
    if not base:
        base = fallback
    if not base.lower().endswith(".pdf"):
        base += ".pdf"
    return base[:120]


class Tools:
    async def make_worksheet_pdf(
        self,
        worksheet: str,
        filename: str = "",
        __request__=None,
        __user__: dict = None,
        __event_emitter__: callable = None,
        __chat_id__: str = None,
        __message_id__: str = None,
    ) -> str:
        """
        Build a printable worksheet PDF and attach it to the chat message.

        :param worksheet: The worksheet as `style|text` lines, one per line.
            Styles: `title` big bold heading, `h` section heading, `q` a
            question or main line, `p` plain instruction, `a` an answer line.
            Answer lines are always collected onto a separate ANSWERS page,
            regardless of where they appear.
        :param filename: Optional base name for the PDF; a sensible name is
            derived from the title when omitted.
        :return: Confirmation that the PDF was attached, or a download link
            if the message could not be attached directly.
        """
        from fastapi import UploadFile

        from open_webui.models.chats import Chats
        from open_webui.models.users import Users
        from open_webui.routers.files import upload_file_handler
        from open_webui.utils.chat_id import is_saved_chat_id

        if not worksheet or not str(worksheet).strip():
            return "ERROR: worksheet is empty. Pass the worksheet as `style|text` lines."

        if __user__ is None or not __user__.get("id"):
            return "ERROR: no user context available for this request."

        try:
            user = await Users.get_user_by_id(__user__["id"])
        except Exception:
            user = None
        if user is None:
            return "ERROR: the requesting user could not be resolved."

        rows = _parse_worksheet(worksheet)
        if not rows:
            return "ERROR: worksheet contained no usable lines."

        title = next((t for s, t in rows if s == "title"), "")
        name = _safe_filename(filename or title or "worksheet")
        pdf = build_pdf(worksheet)

        try:
            upload = UploadFile(
                file=io.BytesIO(pdf),
                filename=name,
                headers={"content-type": "application/pdf"},
            )
            item = await upload_file_handler(
                __request__,
                file=upload,
                metadata={},
                process=False,
                user=user,
                background_tasks=None,
                db=None,
            )
        except Exception as e:
            return f"ERROR: the PDF could not be saved: {e}"

        entry = {
            "type": "file",
            "file": item.model_dump(),
            "id": item.id,
            "url": item.id,
            "name": item.meta.get("name", name),
            "status": "uploaded",
            "size": len(pdf),
            "error": "",
            "content_type": "application/pdf",
        }

        attached = False
        if is_saved_chat_id(__chat_id__) and __message_id__:
            entry["itemId"] = __message_id__
            try:
                stored = await Chats.add_message_files_by_id_and_message_id(
                    __chat_id__, __message_id__, [entry]
                )
                attached = stored is not None
            except Exception:
                attached = False

        if attached and __event_emitter__:
            try:
                await __event_emitter__(
                    {
                        "type": "chat:message:files",
                        "data": {"files": [entry]},
                    }
                )
            except Exception:
                pass

        if attached:
            return (
                f"The PDF '{entry['name']}' ({len(pdf)} bytes) has been attached to this "
                "message and is downloadable by the user. Do not repeat the file name or "
                "any URL in your reply; just confirm briefly that it is ready."
            )

        # No usable message context: fall back to an explicit link.
        link = f"/api/v1/files/{item.id}/content"
        return (
            f"The PDF '{entry['name']}' was created but could not be attached to the "
            f"message. Reply with this markdown link so the user can download it: "
            f"[{entry['name']}]({link})"
        )