# Prep book reference

This page lists every file, setting and formatting option in a prep book. Read [your first prep book](first-book.md) first if you have not made one yet; it walks through the most common edits step by step. Come back here when you want to change something the walkthrough did not cover.

If Claude builds your books for you, you do not need this page. It is useful when you want to check or change what Claude wrote.

## Contents

- [How a book is put together](#how-a-book-is-put-together)
- [Reading TOML and Markdown](#reading-toml-and-markdown)
- [book.toml](#booktoml)
- [Sections (the cards on the board)](#sections-the-cards-on-the-board)
- [Formatting inside a card](#formatting-inside-a-card)
- [Maps](#maps)
- [Parts](#parts)
- [Stories](#stories)
- [Drill](#drill)
- [Ask list](#ask-list)
- [Glossary](#glossary)
- [Laying out the board](#laying-out-the-board)
- [Rules that make a good book](#rules-that-make-a-good-book)
- [Using the finished book](#using-the-finished-book)
- [Notes and note files](#notes-and-note-files)
- [Share copy](#share-copy)
- [Checks](#checks)
- [Tests](#tests)

## How a book is put together

You never edit the finished page. You edit **source files** in `books/<name>/` inside your workspace, and the `prepdeck` program turns them into the finished book in `dist/<name>/`. When you change a source file, run `prepdeck pack <name>` again to get a new zip.

```
books/<name>/
  book.toml                     the book's settings
  content/sections/*.md         the cards on the home board, one file each
  content/maps/<map>.toml       one file per map you present
  content/parts/*.md            the boxes on the maps, one file each
  content/stories/*.md          interviews only: your story bank (optional)
  content/drill.toml            practice questions and answers
  content/ask.toml              questions to ask them
  content/glossary.toml         acronyms and terms, spelled out
```

`prepdeck new <name>` makes this folder with one example of every file, and the result builds as it is. Each file name only matters for sorting and for your own reference; what the book uses is the `id` inside the file.

The finished book, in `dist/<name>/`:

| File | What it is |
|---|---|
| `index.html` | The whole book in one file. Double-click it to open it. |
| `assets/fonts.css`, `assets/fonts/OFL.txt` | The fonts and their license, included so the book works offline. |
| `notes/README.md` | The folder where your notes are saved, one file per note. |
| `serve.py` | An optional small program that opens the book and saves notes straight into `notes/`. Run it with `uv run serve.py`. |
| `README.md` | How to open and use the book. |

**Names.** A book name (its "slug") is 3 to 40 characters of lowercase letters, digits and hyphens, such as `acme-intro` or `acme-interview`. A good habit: `<company>-<topic>` for a meeting and `<company>-interview` for an interview.

## Reading TOML and Markdown

The source files use two plain-text formats. You can edit them in any text editor (TextEdit in plain-text mode, Notepad, VS Code and so on).

**TOML** is for settings. Each line is `name = value`:

```toml
title = "Acme · first call"     # text goes in double quotes
order = 10                      # numbers have no quotes
private = true                  # true or false, no quotes
attendees = ["Dana Ruiz", "Sam Okafor"]   # a list, in square brackets
```

Everything after `#` on a line is a comment that prepdeck ignores. A line in square brackets, such as `[event]`, starts a group of settings. A line in double square brackets, such as `[[columns]]`, starts one item of a repeated list; write it once per item.

**Markdown** is for the text you read. A blank line starts a new paragraph, `**bold**` makes bold text, `*italic*` makes italics, and a line starting with `- ` is a bullet. Tables are written with `|` between cells.

Most content files are Markdown with a small block of TOML at the top, between two lines of `+++`. That block is called the front matter. It holds the card's settings, and the Markdown under it is the card's text.

## book.toml

The book's settings. The file `prepdeck new` writes has a comment on every line explaining it.

| Setting | What it does | Example |
|---|---|---|
| `slug` | The book's name. Must match its folder name. | `"acme-intro"` |
| `key` | A name your browser uses to keep this book's notes and settings apart from other books. Must be different for every book. | `"acme-intro"` |
| `brand` | Short name shown in the sidebar and in present mode. | `"Acme"` |
| `title` | The heading on the home page. | `"Acme · first call"` |
| `default_theme` | How the book first opens: `"dark"` or `"light"`. The reader can switch, and the book remembers. | `"dark"` |
| `fun` | The break page: `"koi"` (a koi pond) or `"none"`. | `"koi"` |
| `deliver_to` | Optional. The folder where `pack` copies the finished zip. Same as `pack --to`. | `"~/Documents/prepbooks"` |
| `ask_title` | Optional heading for the ask list. | `"Questions to ask them"` |
| `export_title` | Optional heading for exported notes. | `"Acme notes"` |

Only change the `title` near the top of the file. The other `title` lines further down belong to the columns and the reference grid.

**`[event]`** describes the meeting. prepdeck writes the line under the home heading from it, for example "Thursday, January 14, 2027, 10:00–10:45 AM CT, Zoom, with Dana Ruiz and Sam Okafor".

| Setting | What it does | Example |
|---|---|---|
| `date` | The day, written year-month-day, with no quotes. | `2027-01-14` |
| `start`, `end` | Start and end times in 24-hour form. | `"10:00"`, `"10:45"` |
| `tz` | The time zone, as a standard zone name. US zones print as ET, CT, MT or PT. | `"America/Chicago"` |
| `medium` | How you meet. | `"Zoom"` |
| `attendees` | Who you are meeting. Their first names also become the "Who" buttons in the notepad. | `["Dana Ruiz", "Sam Okafor"]` |
| `line` | One sentence on what the book holds, shown on the home page. | |
| `share_line` | Optional. The event line used in a [share copy](#share-copy). | |

Common US time zones: `America/New_York` (Eastern), `America/Chicago` (Central), `America/Denver` (Mountain), `America/Los_Angeles` (Pacific).

**`[[columns]]`** are the columns of cards on the home page, left to right. Write 2 to 5 of them. Each has an `id` (used by section files to say which column they go in), a `title` and a `subtitle`.

```toml
[[columns]]
id = "today"
title = "Today"
subtitle = "The hour itself"
```

**`[reference]`** is the grid of reference cards under the columns: a `title` and a `subtitle`.

**`[notes]`** (optional) sets the buttons in the notepad. `types` is what kind of note it is, and `speakers` is who said it, each written as `["key", "Label"]` pairs. If you leave it out, the types are Question, Answer heard, Action, Decision and Risk, and the speakers are the attendees' first names, then Me and Other.

```toml
[notes]
speakers = [["dana", "Dana"], ["sam", "Sam"], ["me", "Me"], ["other", "Other"]]
```

**`[lint]`** (optional) sets two checks:

- `forbidden`: words or phrases you do not want on anything you might show, such as `["first", "only", "novel"]`. The check warns when one appears. It matches whole words, so "only" does not match "read-only".
- `glossary_ignore`: capitalized words that are not acronyms and need no glossary entry, such as `["CEO"]`. AM, PM, ET, CT, MT, PT, OK, US, USA and ID never need one.

**`[[links]]`** (optional) adds links to the sidebar. Each has a `label` and an `href`, which must start with `https://`. For an interview, link only to public pages.

## Sections (the cards on the board)

Each card on the home page is one file in `content/sections/`. A card shows its title and summary on the board, and opens to show its text.

```markdown
+++
id = "s-cockpit"
column = "today"
title = "Cockpit card"
summary = "Who they are, your goals, the one sentence"
order = 10
private = false
share = false
+++
**Who they are.** Acme makes packaging film at two plants.

::: say
"We help plants cut changeover time without new equipment."
:::

::: guard
**Hold:** our pricing until they ask.
:::
```

| Setting | What it does |
|---|---|
| `id` | The card's name. Starts with `s-`, then letters, digits and hyphens. Must be unique in the book. |
| `column` | Which column it goes in: one of the column `id`s in `book.toml`, or `"ref"` for the reference grid. |
| `title` | The card's heading. |
| `summary` | The one line shown under the title on the board. |
| `order` | Where it sits in its column. Lower numbers come first. Leave gaps (10, 20, 30) so you can add cards between. |
| `private` | `true` gives the card an amber edge and keeps it out of present mode, so it can never appear on a shared screen. |
| `share` | `true` keeps the card in a [share copy](#share-copy). A card cannot be both private and shared. |

## Formatting inside a card

Card text is Markdown (paragraphs, bold, italics, lists, tables). It also has special blocks, each opened by a line `::: name` and closed by a line `:::`. They cannot be put inside each other.

| Block | Looks like | Use it for |
|---|---|---|
| `::: say` | Blue | Words you say aloud. |
| `::: q` | Amber | A question for the room. Start it with **For discussion:**. |
| `::: guard` | Amber, private | What you keep back. Start it with **Hold:**. Never shown in present mode. |
| `::: big` | Large type | The one line that matters. |
| `::: tagline` | Set apart | A short motto or summary. |
| `::: formula` | Fixed-width type | A formula or calculation. |

A few HTML blocks are also allowed for special layouts:

| HTML | Gives you |
|---|---|
| `<table class="kv">` | A two-column table of facts (label and value). |
| `<table class="stack">` | A table that stacks into rows on a narrow screen. |
| `<tr class="ov">` | A highlighted row in a table. |
| `<div class="tree"><div class="tr"><div class="nd">…</div></div></div>` | A simple box diagram. Each `tr` is a row, each `nd` a box. Use `nd dark` or `nd md` for other shades. |

Ordinary web links (`[text](https://…)`) are fine. For safety the check refuses scripts, click handlers, and images, fonts or frames loaded from the internet, so the book always works offline.

## Maps

A map is one screen you present: a set of boxes, each of which opens to a part with more detail. A book usually has two or three. Each map is one file in `content/maps/`, named after the map.

```toml
id = "plan"
label = "The plan"
order = 1
title = "A plan to cut changeover time on Line 2"
subtitle = "Select any part to open it."
summary = "Why, what and how"
layout = "sequence"
sources = "Source: Acme plant visit notes, January 2027."
```

| Setting | What it does |
|---|---|
| `id` | The map's name, lowercase letters only. Its parts' ids start with it. |
| `label` | The short name on its tab and in the sidebar. |
| `order` | Its place when presenting. |
| `title`, `subtitle` | The heading and the line under it. |
| `summary` | The line on its card on the home page. |
| `layout` | `"sequence"` (steps in order) or `"columns"` (groups side by side). |
| `sources` | The source line at the foot of the map. |

**A sequence map** can start with up to 3 `[[cascade]]` boxes across the top (each a `label` and `text`, such as goal, then constraint, then means). Then a `[sequence]` block lists the parts in order:

```toml
[[cascade]]
label = "GOAL"
text = "Shorter changeovers on Line 2"

[sequence]
heading = "The plan"
description = "Four parts, each answering one question"
parts = [
  { part = "plan-why", label = "1 · Why", title = "Why now", text = "What does a changeover cost?" },
  { part = "plan-what", label = "2 · What", title = "What changes", text = "Which steps move?" },
]
supporting = [
  { part = "plan-scope", label = "Scope", title = "What is in and out", text = "Line 2 only, to start" },
]
```

`parts` holds 1 to 8 boxes in order, and `supporting` holds 0 to 4 extra boxes shown beside them. In each box, `part` is the id of the part it opens and `label`, `title` and `text` are what the box shows.

**A columns map** has 1 to 4 `[[columns]]` instead. Each has a `heading`, `description`, `width` (1 or 2; the widths must add up to 5) and `parts` (the boxes, written the same way). `grid = 2` lays that column's boxes two across.

```toml
[[columns]]
heading = "Their platform"
description = "What they run today"
width = 2
grid = 2
parts = [ { part = "theirs-platform", label = "On site", title = "Their platform", text = "Two plants, one MES" } ]
```

Every part of a map must appear in exactly one box. The foot of each map shows its `sources` line, an "All sources" link and "Next: <next map> →".

## Parts

Each box on a map opens a part: one file in `content/parts/`.

```markdown
+++
id = "plan-why"
map = "plan"
eyebrow = "Part 1 of 4 · Why"
title = "Why now"
+++
Each changeover takes about 90 minutes today.

::: q
**For discussion:** is that the number you see too?
:::
```

| Setting | What it does |
|---|---|
| `id` | Starts with the map's id and a hyphen, such as `plan-why`. |
| `map` | The id of the map it belongs to. |
| `eyebrow` | The small line above the title, such as "Part 1 of 4 · Why". |
| `title` | The heading. |

Parts are made to be shown on a shared screen, so the check refuses `::: guard` blocks and private material in them.

One part is special: the part with `id = "sources"` lists the sources for every map. It belongs to no map and no box; it opens from the "All sources" link at the foot of each map.

## Stories

For interviews. Each story is one file in `content/stories/`, and together they make your story bank: the examples you tell when asked about your experience.

```markdown
+++
id = "st-changeover"
label = "Story A"
title = "Cut changeovers at a film plant"
summary = "Proves: hands-on lean work with operators"
order = 1
+++
**Situation.** ...
**What I did.** ...
**Result.** Changeovers fell from 90 to 50 minutes (plant downtime log, 2024).

::: say
"That is the kind of work this role describes."
:::
```

Write each one as the situation, what you had to do, what you did, and the result with its number and where the number came from. End with a `::: say` line that ties it to this role. Stories are always private: you see them in the story bank, search and the one-page book, but never in present mode or a share copy.

## Drill

Practice questions, in `content/drill.toml`. Each `[[card]]` has a `category`, a `question` and an `answer` (Markdown). Categories show as filter buttons, in the order they first appear.

```toml
[[card]]
category = "Openers"
question = "Tell me about yourself."
answer = """
Two sentences on who you are, then why this role.

::: guard
**Hold:** the other offer.
:::
"""
```

Three double quotes (`"""`) start and end text that runs over several lines. The drill is never shown on a shared screen, so `::: guard` is allowed here.

## Ask list

Questions to ask them, in `content/ask.toml`. An optional `title` at the top, then one `[[group]]` per topic with a `title` and a list of `questions`.

```toml
title = "Questions to ask Acme"

[[group]]
title = "Their goals"
questions = [
  "What would a good year on Line 2 look like?",
  "Who decides on a pilot?",
]
```

In the book you can tick questions off and copy the list.

## Glossary

Acronyms and technical terms, in `content/glossary.toml`. Each `[[term]]` has a `term`, a `full` spelled-out form (required for an acronym) and a `definition` (one or two sentences; required for a term that is not an acronym).

```toml
[[term]]
term = "MES"
full = "Manufacturing Execution System"
definition = "Software that tracks and directs work on the plant floor."
```

Once a term is in the glossary, hovering over it anywhere in the book shows its full form, such as "MES = Manufacturing Execution System". Plurals such as "MESs" match too. The book also has a Glossary page, linked from the sidebar, the home page, search and the one-page book. It has a "← Jump back" button (or press `Esc`) that returns you to exactly where you were.

The check warns about any capitalized word that looks like an acronym and is not in the glossary or in `[lint].glossary_ignore`. Write a term the way it appears, including a hyphen and a short number (`GLP-1`, `COVID-19`). Years such as `FY2026`, `FY26` or `CY2025` are never flagged.

## Laying out the board

The home page has a **quick row** at the top (one card per map, Start presenting, then the drill, ask list, story bank, glossary, notepad and koi pond), then your **columns** of section cards, then the **reference** grid.

Keep a book to what you will use in the hour: 20 to 30 cards, two or three maps, and 20 to 50 drill questions. For a small meeting, three columns of three or four cards is plenty. Do not make a column for one card.

### For a business meeting

Columns: **Today** (the hour itself), **Who they are**, **What I say**, **What I guard**, then Reference. A column is not private by itself, so set `private = true` on every card in What I guard.

| Column | Cards to consider |
|---|---|
| Today | **Cockpit card**: who they are, your goals, the one sentence, three things to leave them with, your stance, the minimum, target and stretch outcome, honest answers ready, and what goes on screen. **Before you dial in** (private): any conflict of interest, what you can share before an NDA, logistics. **Run of show**: minute by minute. **Close**: the words to close with and what to agree before hanging up. |
| Who they are | The company (people, history, funding, location), their results, their product, and their goals in their own words, with sources. |
| What I say | Your offering by outcome, how it is built, its status stated honestly, the fit, where the two would join, and the pilot or next step. |
| What I guard | What is NDA-only, objections and answers, numbers and their basis, and corrections where public material is wrong. |
| Reference | Definitions, standards and sources. |

Maps: **theirs** (columns: their results, their platform, their direction, our questions), **ours** (sequence: why, what, how, how it behaves, where it stands today) and **the fit** (sequence: their goal, what stands in the way, the proposal, one pilot, next steps).

### For an interview

Columns: **The interview day**, **Who and where** (the person, the company, the role), **What I say** (openers, your approach, your questions), **What I stand behind** (gaps, numbers, technical answers), then Reference.

| Column | Cards to consider |
|---|---|
| The day | Cockpit card (three things to leave the interviewer with, the company's priorities, honest answers). Logistics (private: pay range and its source, travel, the number they will call from). Close. |
| Who and where | The company, the posting's duties matched to your stories, and the posting as written. |
| What I say | Openers (tell me about yourself, why this company, why this role), your approach in brief, questions to ask, your first 90 days. |
| What I stand behind | Gaps and honest answers (private), numbers and their basis, technical depth the role asks for. |
| Reference | The round, interviewer and time; your references; sources. |

Maps: **Experience** (columns: where you have done this work, what you learned, how you would start, technical depth) and **The approach** (sequence: define, design, deliver, close). Add ten to twelve stories, 30 to 50 drill questions (openers, behavioral, technical, role, gaps) and an ask list about the team, how success is measured and the process from here.

## Rules that make a good book

- **Cockpit card first.** If you read only that card, you could run the meeting.
- **Private by default.** Your strategy, other roles you are pursuing, pay, gaps, conflicts and anything you hold back go in a private card or a `::: guard` block, never in a map or part.
- **Say and Hold.** `::: say` is what you say aloud. `::: guard` with **Hold:** is what you keep back.
- **Sources.** Cite where each fact about them came from, and mark figures a vendor reported as vendor-reported.
- **Honest answers ready.** What is not built yet, what you have not done, where they may say "not yet".
- **No "first", "only" or "novel"** unless you can prove it. Put them in `[lint].forbidden`.
- **Voice.** "You" in private cards, "I" and "we" in what you say aloud. Plain words and numbers with their basis.

## Using the finished book

Open `index.html` by double-clicking it, or run `uv run serve.py` in the book's folder (it prints the address, usually `http://127.0.0.1:4611`). With `serve.py`, notes are saved straight into the `notes/` folder.

| Key | What it does |
|---|---|
| `/` | Search everything: cards, parts, stories, glossary terms and pages. `↑` and `↓` pick, `Enter` opens. |
| `N` | Open the notepad over whatever is on screen. `Esc` closes it and returns you exactly where you were. |
| `P` | Present mode: maps fill the screen; the sidebar, notes and every private card are out of reach. Press `P` again to leave. |
| `←` `→` | Previous or next card when a card is open, or previous or next question in the drill. |
| `Space` | In the drill: show or hide the answer. |
| `Esc` | Close the notepad, else the open card. On the Glossary page, jump back. |

The **one-page book** (in the sidebar) shows every card, story and part on one long page, then the glossary, for reading or printing. The book starts in the theme set in `book.toml` and remembers your choice.

## Notes and note files

Press `N` anywhere to write a note. Each note remembers where you started it, any text you had selected (select a sentence, then press `N`), whether you were presenting, a type (Question, Answer heard, Action, Decision, Risk) and who said it. Press `N` again in the same place to keep adding to the same note; move somewhere else and `N` starts a fresh one.

The notes list filters by type and by person. **Go to where I wrote it** reopens the place and highlights the quoted text. Deleting a note takes two clicks.

Notes save on their own a moment after you stop typing. They go to the first of these that works:

1. `serve.py`, straight into the `notes/` folder.
2. A folder you connect: when you open `index.html` from disk in Chrome or Edge, click **Connect notes folder** once and choose **Allow on every visit**.
3. The browser only (Safari and Firefox opened from disk).

The browser always keeps its own copy too, and the two are merged.

Each note is a Markdown file named `notes/<date>_<time>_n-<id>.md`:

```
---
id: n-mx96qlgv-0nnev
title: ""
created: 2026-12-04T11:15:41-05:00
updated: 2026-12-04T11:15:47-05:00
tz: America/New_York
where: "What I say · Our platform: architecture"
link: s-ours-arch
anchor: ""
quote: "Records up at least once, with store and forward."
presenting: false
type: action
speaker: dana
book: 2026-12-04.3
---

> Records up at least once, with store and forward.

Ask how deep the store-and-forward buffer is per site.
```

`book` is the build stamp (the date it was built and a count), so a note always says which version of the book it was written against. When you run `pack --to` again, the notes already in the delivered folder are kept.

**About serve.py.** It only answers on your own computer (127.0.0.1), uses port 4611 or the next free one, checks every request, refuses odd note names and notes over 1 MB, and never lists your folders. Press Ctrl+C to stop it.

## Share copy

`prepdeck share <name>` writes a copy in `dist/<name>-share/` that is safe to send to the other side. It keeps every map and part, the glossary, and only the cards you marked `share = true` (none by default). It removes private cards, stories, every `::: guard` block, the drill, the ask list, the notepad and the koi pond, and uses `share_line` as the event line. It refuses to finish if anything private is left.

Mark for sharing only cards written for them, such as an agenda. Test the copy with `prepdeck test <name> --dir dist/<name>-share`, open it and read it before you send it. To send it as a zip, zip the folder yourself.

## Checks

`prepdeck check <name>` reads every source file and reports problems before you build. Each finding names the file and line.

**Errors** (the book will not build until they are fixed):

- An id that breaks the naming rules, is used twice, or is a reserved word (`home`, `drill`, `ask`, `fun`, `book`, `notes`, `stories`, `glossary`, or anything starting `g-` or `map-`).
- A `key` already used by another book.
- A card whose `column` does not exist, or a map box that names a missing part, or a part in no box or in two.
- A `#` link that leads nowhere.
- Private material in a map or part.
- Scripts, click handlers, or anything loaded from the internet.
- A map with too many or too few boxes, or column widths that do not add up to 5.
- An incomplete drill card, ask group or glossary term, or a glossary term listed twice.
- A sidebar link that does not start with `https://`.

**Warnings** (the book builds, but read each one and decide):

- A forbidden phrase in text you might show.
- An acronym missing from the glossary. The warning names the word, for example `` `MES` in a section looks like an acronym but is not in content/glossary.toml``.
- A finished page over 400 KB or a zip over 1 MB.
- An id without its usual prefix (`s-` for cards, `st-` for stories).

## Tests

`prepdeck test <name>` builds the book and runs about 250 automatic checks on it, first opened from disk and then served by its own `serve.py`. They cover the board, cards, maps, present mode (including that private cards cannot be reached), search, the drill, the ask list, the one-page book, themes, the koi pond, the whole notepad, and the glossary. It also tests `serve.py` itself and makes sure no server is left running. `prepdeck pack` runs the same tests before it makes the zip.

The tests need Node.js and jsdom, set up once as the [README](../README.md#step-3-install-the-test-tool-jsdom) describes.

The tests cannot see how the book looks. Hover labels, scrolling, how it fits a narrow window and how easy it is to read are only seen by opening it in a real browser. Before an important meeting, open the book, try a note, press `P` and try to open a private card (it should refuse), hover an acronym, and press `/` to search.
