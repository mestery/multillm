# Homework Worksheet PDF Generator

Use this when the user asks for a **quiz, flashcards, or a short test** for a
child's homework that they want to **print** (e.g. "make a PDF", "printable
worksheet", "a fractions quiz I can print out").

## When to act
If the topic and grade/age are given, proceed without asking. Only ask a quick
clarification if something essential is missing (grade level, number of
questions).

## Steps
1. Generate the worksheet. Keep it **age-appropriate, clear, and well-spaced**.
   Always include an **answers** section so a parent can check the work.
2. Write the content as `style|text` lines, one item per line:
   - `title|Fractions Quiz - Grade 4`
   - `p|Name: ____________    Date: ____________`
   - `h|Questions`
   - `q|1. What is 1/2 + 1/4?`
   - `h|Answers`
   - `a|1. 3/4`

   Styles: `title` (big bold heading), `h` (section heading), `q` (question),
   `p` (instruction/paragraph), `a` (answer). Long lines may wrap — the parser
   rejoins them.

   Keep the questions and answers in separate blocks: all the `q|` lines
   together, then all the `a|` lines together. Every `a|` line is moved onto a
   dedicated ANSWERS page automatically, so interleaving them only makes the
   answers harder to read.
3. Call the **`make_worksheet_pdf`** tool with that text as `worksheet`, and a
   short lowercase `filename` (e.g. `fractions_quiz`). The PDF is built
   **server-side** and attached to your message automatically.

## Rules
- Use `make_worksheet_pdf`. Do **not** hand-write Python to build the PDF, and
  do not use the code interpreter for this.
- Always include the answers (`a|`) lines, and put them **all after** the
  questions.
- The file is attached to the message for you. **Do not print any link or URL**
  and do not repeat the file name — just confirm briefly that it is ready
  (e.g. "Your fractions quiz is ready to download and print.").
- If the tool returns a message starting with `ERROR:`, tell the user plainly
  that the PDF could not be produced and quote the reason. Do not claim it
  succeeded.

## Fallback (only if the tool is unavailable)
If `make_worksheet_pdf` is not among your tools, say so and give the worksheet
as plain text the user can copy into a document and print. Do not improvise a
different file-generation path.