# Homework Worksheet PDF Generator

Use this when the user asks for a **quiz, flashcards, or a short test** for a
child's homework that they want to **print** (e.g. "make a PDF", "printable
worksheet", "a fractions quiz I can print out").

## When to act
If the topic and grade/age are given, proceed without asking. Only ask a quick
clarification if something essential is missing (grade level, number of
questions). Then:

## Steps
1. Generate the worksheet. Keep it **age-appropriate, clear, and well-spaced**.
   Always include an **answers** section so a parent can check the work.
2. Put the content into a Python **triple-quoted string** `WORKSHEET`, one item
   per line, each line in the form `style|text`:
   - `title|Fractions Quiz - Grade 4`
   - `p|Name: ____________    Date: ____________`
   - `h|Questions`
   - `q|1. What is 1/2 + 1/4?`
   - `a|1. 3/4`   (the first `a` line auto-starts an "ANSWERS" page)

   Styles: `title` (big bold heading), `h` (section heading), `q` (question),
   `p` (instruction/paragraph), `a` (answer). If a line is long it may wrap
   onto the next line — that is fine, the parser rejoins it.
3. Run it in the Code Interpreter. **Copy `make_pdf` verbatim from below, then
   define `WORKSHEET`, then call it** writing to `/mnt/uploads/`:

<code_interpreter type="code" lang="python">
# ---- make_pdf (copy verbatim, do not edit) ----
import re
_VLT=re.compile(r"<\s*\|?\s*[A-Za-z_][A-Za-z0-9_]*\s*\|?\s*>")
_ST=("title","p","h","q","a")
def _clean(t):
    if t is None: return ""
    t=str(t).replace("\r"," "); t=_VLT.sub(" ",t); t=re.sub(r"[ \t]+"," ",t)
    return t.strip()
def _parse(text):
    rows=[]
    for raw in str(text).splitlines():
        line=raw.strip()
        if not line: continue
        head,hp,body=line.partition("|"); st=head.strip().lower()
        if hp and st in _ST: rows.append([st,body.strip()])
        elif rows: rows[-1][1]=(rows[-1][1]+" "+line).strip()
        else: rows.append(["p",line])
    return [(s,_clean(b)) for s,b in rows]
def _wrap(text,maxchars):
    words=(w for w in text.split() if w); out,cur=[],""
    for w in words:
        if not cur: cur=w
        elif len(cur)+1+len(w)<=maxchars: cur+=" "+w
        else: out.append(cur); cur=w
    if cur: out.append(cur)
    return out or [""]
def _esc(s): return s.replace("\\",r"\\").replace("(",r"\(").replace(")",r"\)")
_FD={"→":"->","←":"<-","↔":"<->","⇒":"=>","≥":">=","≤":"<=","≠":"!=","≈":"~",
     "−":"-","√":"sqrt","π":"pi","∞":"inf","✓":"(y)","✗":"(n)","′":"'","″":'"'}
def _pdf_text(t):
    o=bytearray()
    for c in t:
        try: o+=c.encode("cp1252")
        except UnicodeEncodeError: o+=_FD.get(c,"?").encode("ascii")
    return bytes(o)
def make_pdf(path, worksheet, width=612, height=792, margin=56):
    rows=_parse(worksheet) if isinstance(worksheet,str) else [(str(s).lower(),_clean(t)) for s,t in worksheet]
    ssz={"title":22,"h":14,"q":11,"p":11,"a":11}; sft={"title":"F1","h":"F1","q":"F2","p":"F2","a":"F2"}
    usable=width-2*margin; top=height-margin
    orows=[]; answers=False
    for style,text in rows:
        size=ssz.get(style,11); font=sft.get(style,"F2")
        if style=="a" and not answers:
            answers=True; orows.append(["F1",14,"ANSWERS",0,True])
        budget=max(10,int(usable/(0.52*size))); gap={"title":0,"h":12,"q":5,"p":5,"a":4}.get(style,5)
        for i,seg in enumerate(_wrap(text,budget)): orows.append([font,size,seg,(gap if i==0 else 0),False])
    pages=[]; cur=[]; y=None
    for (font,size,text,gap,pb) in orows:
        if pb or not cur: pages.append(cur); cur=[]; y=top-size*0.8
        else:
            y-=gap
            if y<margin: pages.append(cur); cur=[]; y=top-size*0.8
        cur.append((font,size,margin,y,text)); y-=size*1.42
    pages.append(cur); pages=[p for p in pages if p]
    ob=[]
    def add(raw): ob.append(raw); return len(ob)
    n=len(pages); kids=" ".join(f"{5+i} 0 R" for i in range(n))
    add(b"<< /Type /Catalog /Pages 2 0 R >>")
    add(b"<< /Type /Pages /Kids ["+kids.encode()+b"] /Count "+str(n).encode()+b" >>")
    add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
    add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    cstart=5+n
    for i in range(n):
        add(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 "+str(width).encode()+b" "+str(height).encode()+b"] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents "+str(cstart+i).encode()+b" 0 R >>")
    for page in pages:
        parts=[]
        for (font,size,x,y,text) in page:
            parts.append(b"BT /"+font.encode()+b" "+str(size).encode()+b" Tf 1 0 0 1 "+str(int(x)).encode()+b" "+str(int(y)).encode()+b" Tm ("+_pdf_text(_esc(text))+b") Tj ET")
        s=b"\n".join(parts); add(b"<< /Length "+str(len(s)).encode()+b" >>\nstream\n"+s+b"\nendstream")
    out=bytearray(); out+=b"%PDF-1.4\n"; offs=[]
    for i,raw in enumerate(ob): offs.append(len(out)); out+=str(i+1).encode()+b" 0 obj\n"+raw+b"\nendobj\n"
    xp=len(out); total=len(ob)+1
    out+=b"xref\n0 "+str(total).encode()+b"\n0000000000 65535 f \n"
    for o in offs: out+=b"%010d 00000 n \n"%o
    out+=b"trailer\n<< /Size "+str(total).encode()+b" /Root 1 0 R >>\nstartxref\n"+str(xp).encode()+b"\n%%EOF\n"
    p=path.encode() if hasattr(path,"encode") else path
    open(p,"wb").write(bytes(out))
# ---- end make_pdf ----

WORKSHEET = r"""
title|Fractions Quiz - Grade 4
p|Name: ____________    Date: ____________
h|Questions
q|1. What is 1/2 + 1/4?
q|2. What is 3/4 - 1/4?
a|1. 3/4
a|2. 1/2
"""
make_pdf("/mnt/uploads/fractions_quiz.pdf", WORKSHEET)
print("Saved /mnt/uploads/fractions_quiz.pdf")
</code_interpreter>

4. After it runs, tell the user the file is ready. **Do NOT print any link or
   URL** (no `http://…`, no "download link") — the PDF is saved inside the
   browser and appears in the chat's **Files** panel on its own. Say the file is
   ready (e.g. "Your quiz `vocab_test.pdf` is ready"), then tell her exactly this:
   open the **Files** tab on the code box (the folder icon, to the right of the
   code), find your `.pdf`, and click the small **Download** icon (a down-arrow)
   next to the file — **do NOT click the file name itself** (clicking the name
   only shows the file's raw text and is not a download). The Download icon saves
   a real PDF you can then open and **print**.

## Rules
- The Python MUST be inside `<code_interpreter type="code" lang="python">` tags
  and stop there. No ``` fences inside those tags.
- Copy `make_pdf` **verbatim**; do not rewrite or "improve" it.
- Define the worksheet as a **triple-quoted string** (`WORKSHEET = r""" ... """`),
  one `style|text` item per line. Do NOT use a list of tuples for the content.
- Filename: lowercase, no spaces (e.g. `fractions_quiz.pdf`). Write to
  `/mnt/uploads/`. Always include the answers section.
- **NEVER print a URL** — no `http://…`, no `http://…/mnt/uploads/…`, no
  "download link". `/mnt/uploads/` is a path inside the browser, not a web
  address, so any URL you print will 404. The file is reached only through the
  chat's **Files** panel; just name the file and tell her to click it there.

## Fallback (only if the PDF code fails to run)
Write a clean self-contained HTML worksheet instead, then have her open + print:

<code_interpreter type="code" lang="python">
html = "<!doctype html><meta charset=utf-8><title>Quiz</title>" \
       "<style>body{font:16px/1.5 Arial;max-width:7in;margin:1in auto}" \
       "h1{font-size:22px}.ans{page-break-before:always}@media print{body{margin:.4in}}</style>" \
       "<h1>Fractions Quiz</h1><p>Name: ________ Date: ________</p>" \
       "<p>1. ...</p>"
open("/mnt/uploads/fractions_quiz.html","w").write(html)
print("Saved /mnt/uploads/fractions_quiz.html")
</code_interpreter>

Then tell the user: get the `.html` from the code box's **Files** tab (no URL —
click the file to download it), open it in a browser, and **Print → Save as PDF**
(or print directly).