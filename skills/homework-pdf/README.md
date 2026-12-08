# Homework PDF skill (for printing kids' quizzes/flashcards/tests)

This folder holds a **Skill** plus a **Tool** that turn "make a 4th‑grade
fractions quiz I can print" into a **real, downloadable `.pdf`** — no new
containers, no `pip`.

- `SKILL.md` – the skill body. Paste into Open WebUI's skill editor.
- `tool.py` – the tool source. Paste into Open WebUI's **Tools** editor as the
  id `homework_pdf`. It contains the dependency‑free PDF writer and the
  `make_worksheet_pdf` function the model calls.

## How it works
Two Open WebUI features combine:

1. **Skill** – instructions injected into the model's context when the skill is
   selected in a chat. It tells the model to compose a worksheet and call the
   tool.
2. **Tool** – Python that runs **server‑side, inside the open‑webui container**.
   `make_worksheet_pdf` builds the PDF with a pure‑stdlib writer (base‑14 fonts,
   so any printer renders it), registers it as a real file record, and attaches
   it to the assistant message.

The model never writes PDF‑generation code. It passes one string; the tool does
the rest. That removes the two failure modes that made the old approach
unreliable:

- **No browser dependency.** The previous version ran the PDF code in the
  browser (Pyodide) over a websocket. If the tab reloaded or the phone
  backgrounded the page mid‑run, the file was written into browser memory and
  never reached the user — while the model still reported success.
- **No code to get wrong.** The model used to emit ~5,000 characters of Python
  on every run. One stray escape and it died with a `SyntaxError`.

## Setup (one time, ~5 min)
1. **Create the tool.** Admin Panel → **Tools** → **Create New Tool**:
   - Id: `homework_pdf`
   - Name: `Homework PDF`
   - Content: paste the full `tool.py`.
   - Save.
2. **Create the skill.** **Skills** → **Create**:
   - Name: `Homework PDF Generator`
   - Description: `Turn a topic + grade into a printable PDF quiz, flashcards, or test.`
   - Content: paste the full `SKILL.md`.
   - Save.
3. **Grant both to your wife.** By default only the creator can use a skill or
   tool; set access to her account (or a shared group) on each.
4. **Use it.** She opens a chat with `gemma4-12b-mlx`, selects **both** the
   `Homework PDF Generator` skill and the `Homework PDF` tool, and types e.g.
   `Make a 3rd grade fractions quiz, 10 questions.` The PDF is attached to the
   reply; she taps it to open and print.

## Required Open WebUI model settings

Two settings decide whether this skill works at all. Both live in the
Open WebUI DB, not in this repo, so check them after a restore or a rebuild:

1. **Admin Panel → Settings → Model Params → Function Calling** must *not*
   be `legacy`. With `legacy`, `use_builtin_tools` is false, which disables the
   builtin tool set and forces the fragile "emit XML tags" path. Leave it unset
   (the default) or set it to native.

   If it is stuck on `legacy`, the value is the `models.default_params` row in
   `webui.db`:

   ```sh
   docker exec open-webui python3 -c "
   import sqlite3; c=sqlite3.connect('/app/backend/data/webui.db')
   print(c.execute(\"select value from config where key='models.default_params'\").fetchone())"
   ```

   It should print `{}`, not `{"function_calling":"legacy"}`.

2. **Select the skill *and* the tool in the chat.** A selected skill is
   inlined into the system prompt; an unselected one is only listed in a
   manifest and the model has to call `view_skill` to read it. A tool that is
   not selected is simply not offered to the model, and it will improvise.

## Notes / tradeoffs
- **Why a tool instead of the code interpreter?** The other engine, Jupyter,
  runs server‑side too, but it only returns `stdout`/`stderr`/`result` and only
  auto‑attaches `image/png` output. A PDF written inside a Jupyter kernel is
  stranded in the kernel's filesystem and never reaches the user. The custom
  tool is the only path that is both server‑side *and* delivers a real file.
- **Why a PDF and not just text?** A PDF is byte‑exact and prints reliably;
  chat text does not.
- **Fancy layout (tables, images, columns)?** Extend `tool.py` — it is plain
  Python running in the container, so `pip` works there if ever needed.
- **Access:** keep it on the home LAN; the account is not for public exposure.