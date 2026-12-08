# Homework PDF skill (for printing kids' quizzes/flashcards/tests)

This folder holds a **Skill** that turns "make a 4th‑grade fractions quiz I can
print" into a **real, downloadable `.pdf`** — no new containers, no `pip`.

- `SKILL.md`   – the skill body. Paste this into Open WebUI's skill editor.
- `make_pdf.py`– the dependency‑free PDF writer (also usable standalone). The
  same code is embedded in `SKILL.md`, so the model can run it inside the
  in‑browser Code Interpreter.

## How it works
- Open WebUI 0.13.x has two built‑in features that combine here:
  1. **Skills** – a named, access‑controlled bundle of instructions (+ files)
     that is **injected into the model's context** when selected in a chat.
  2. **Code Interpreter** – lets the model run Python in the browser (Pyodide)
     and **write files to `/mnt/uploads/`** that the user downloads.
- The skill teaches the model to build the worksheet and call `make_pdf(...)`
  (base‑14 fonts only, so any printer/reader renders it) to save a `.pdf` she
  can download and print. An HTML fallback is included in case the model
  fumbles the PDF code.

## Setup (one time, ~5 min)
1. **Create the skill.** In Open WebUI → **Skills** → **Create**:
   - Name: `Homework PDF Generator`
   - Description: `Turn a topic + grade into a printable PDF quiz, flashcards, or test.`
   - Content: paste the full `SKILL.md`.
   - Save.
2. **Grant it to your wife.** On the skill, set access to her account (or a
   shared group). By default only the creator can use a skill.
3. **Make sure Code Interpreter is on for her.** It's on by default
   (`ENABLE_CODE_INTERPRETER=true`). To be safe: her profile → **Settings →
   Features → Code Interpreter = on**. Admin can force the default in
   **Admin Panel → Settings**.
4. **Use it.** She opens a chat with `gemma4-12b-mlx`, selects the
   `Homework PDF Generator` skill, and types e.g.
   `Make a 3rd grade fractions quiz, 10 questions.` A file appears; she clicks
   it to download and prints.

## Required Open WebUI model settings

Two settings decide whether this skill works at all. Both live in the
Open WebUI DB, not in this repo, so check them after a restore or a rebuild:

1. **Admin Panel → Settings → Model Params → Function Calling** must *not*
   be `legacy`. With `legacy`, `use_builtin_tools` is false, which disables
   the builtin tool set — including the code interpreter as a real tool —
   and forces the fragile "emit `<code_interpreter>` XML tags" path.
   Leave it unset (the default) or set it to native.

   If it is stuck on `legacy`, the value is the `models.default_params`
   row in `webui.db`:

   ```sh
   docker exec open-webui python3 -c "
   import sqlite3; c=sqlite3.connect('/app/backend/data/webui.db')
   print(c.execute(\"select value from config where key='models.default_params'\").fetchone())"
   ```

   It should print `{}`, not `{"function_calling":"legacy"}`.

2. **Select the skill in the chat** (or mention it). A selected skill is
   inlined into the system prompt; an unselected one is only listed in a
   manifest and the model has to call `view_skill` to read it. Inlining
   matters here: `gemma4-12b-mlx` copies the embedded `make_pdf` source
   cleanly when it arrives in the system prompt, but re-escapes the quotes
   when it copies it back out of a `view_skill` tool result, which produces
   a `SyntaxError`. If the PDF code fails with `unexpected character after
   line continuation character`, that is what happened — re-select the
   skill and retry.

## Notes / tradeoffs
- **Why a PDF and not just text?** LLMs emit text; a PDF is a byte‑exact binary,
  so we generate it with code. The default Pyodide engine can't `pip install`,
  so we use a pure‑stdlib writer (verified) instead of reportlab/fpdf.
- **Want fancier layout (tables, images, exact columns)?** Switch the engine to
  Jupyter (`CODE_INTERPRETER_ENGINE=jupyter` + a Jupyter server container) where
  `pip install fpdf2` works. Heavier; only if the simple writer isn't enough.
- **Access:** keep it on the home LAN; the account is not for public exposure.