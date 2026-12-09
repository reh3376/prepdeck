---
name: prepdeck-book
description: Build a browser-run prep book for one interview or business meeting with the prepdeck CLI. The result is an offline package the user unzips, opens by double-clicking index.html (or with serve.py), navigates by keyboard, takes tagged notes in, and screen-shares in present mode with every private note out of reach. Use whenever the user asks for a prep book, meeting prep, interview prep, a briefing book or a "cockpit card" for a specific interview or business meeting, or asks to rebuild, update, test, package or share one. Covers interviews (story bank, drill, questions to ask) and business meetings (maps to present, objections, what to guard), with a glossary that spells out acronyms on hover. For slide decks use the prepdeck-deck skill; both run on the same CLI.
---

# Prep book (prepdeck)

A prep book is one folder that runs in any browser with no network, no install and no account. The user opens `index.html` (or runs `serve.py`), presses `/` to jump anywhere, `N` to take a note tagged with where they were, and `P` to put the maps on a shared screen with every private card out of reach.

You never hand-write the page. You write **sources** (TOML and Markdown) and the `prepdeck` CLI compiles them into the package, checks them, tests the result and zips it.

## Setup (once)

1. **The CLI.** Run `prepdeck --help`. If it is missing, it installs with `uv tool install git+https://github.com/reh3376/prepdeck` (on the user's own computer, ask before installing). Without installing, `uvx --from git+https://github.com/reh3376/prepdeck prepdeck <command>` runs it once.
2. **The workspace.** prepdeck reads and writes `books/`, `decks/` and `dist/` under `--root`, else `$PREPDECK_HOME`, else the current folder. Use `$PREPDECK_HOME` when it is set; otherwise ask the user once where their workspace is (a common choice is `~/prepdeck`) and remember the answer.
3. **jsdom**, for `test` and `pack`: Node.js 18+ and `npm install jsdom@26` in a folder the user chooses, passed as `--node-modules <dir>/node_modules` or `$PREPDECK_NODE_MODULES` (on the user's computer, ask before installing).

## What you produce

```
<workspace>/
  books/<slug>/                 one folder of sources per event
  decks/<slug>/                 presentations (see the prepdeck-deck skill)
  dist/<slug>/                  the built package
  dist/<slug>_<YYYY-MM-DD>.zip  dated the day it is packed

dist/<slug>/                    what the user opens
  index.html                    one file: HTML, CSS, JS, content
  assets/fonts.css              IBM Plex Sans and Mono as data URIs
  assets/fonts/OFL.txt          the font licence
  notes/README.md               their notes land here, one Markdown file each
  serve.py                      optional local server (stdlib, Python 3.9+)
  README.md                     how to open and use it
```

Slugs: `<counterparty>-<topic>` for a business meeting, `<company>-interview` for an interview. Packages go to the folder the user names: set it as `deliver_to` in `book.toml` or pass `pack --to`, and never hard-code it.

## Workflow

1. **Gather.** Read what the user's tools let you reach: the calendar event (time with its zone, attendees, medium, link, agenda), mail threads with the attendees and the company, what you already know about the company, role or project, and the company's own public pages. For an interview, also read the job posting. Note each fact's source as you go, because the book cites them. Ask the user only for what none of these settle: what they want out of the meeting, and anything they must not say.
2. **Plan the board.** Pick the layout (Information architecture below), the columns and the cards in each, and the two or three maps to present with their parts. Write the cockpit card's one sentence and the three things to leave them with first; every other card supports them.
3. **Fonts.** IBM Plex ships with prepdeck. Other fonts: see the README.
4. **Scaffold.** `prepdeck new <slug>` writes `books/<slug>/` with a commented `book.toml` and one example of every file. It builds as is. Read the scaffold's comments; they are the format reference.
5. **Write the sources** (Source format below): `book.toml`, then sections, maps, parts, stories (interviews), drill, ask and glossary. Delete the scaffold's examples you don't use, by their full paths.
6. **Check and build.** `prepdeck check <slug>` until it reports no errors, and read every warning. Then `prepdeck build <slug>`. To look at it yourself, `prepdeck serve <slug>` builds and runs the package's `serve.py` (Ctrl+C stops it).
7. **Test.** `prepdeck test <slug>` (see Verify). Fix and rerun until it passes.
8. **Pack.** `prepdeck pack <slug> [--to <packages folder>]` builds, tests, zips and prints the SHA-256. With `--to` (or `deliver_to`) it copies the zip there, rechecks the hash and refreshes the unzipped folder next to it, keeping any notes already in it.
9. **Live test** in the user's browser (Verify, step 3) when you can drive it; otherwise list it as theirs to do.
10. **Share copy, only if asked.** `prepdeck share <slug>` writes `dist/<slug>-share/` (Share copy below). Sending it is the user's call.
11. **Report** the package path, how to open it, the maps, the test result, anything not tested, and any fact you could not confirm.

**Updating an existing book.** The sources in `books/<slug>/` are the truth; never edit a built `index.html`. Change the sources, then check, test and pack again. The build stamp counts up (`YYYY-MM-DD.N`) and goes into every new note, so old notes still say which build they were written against. Notes in a delivered package's `notes/` are the user's: `pack --to` keeps them, and you never delete them. If a book exists only as an older hand-built `index.html` with no sources, port it: each `article.sec` becomes a section file, each `article.det` a part file, each `div.mapv` a map file, and the old config's drill and ask lists become `drill.toml` and `ask.toml`.

## Source format

```
books/<slug>/
  book.toml                     book settings, event, columns, reference, notes chips, lint, links
  content/sections/*.md         home cards (TOML front matter between +++ lines, Markdown body)
  content/maps/<map>.toml       one per map: layout and the cards that open parts
  content/parts/*.md            map parts (front matter + Markdown body)
  content/stories/*.md          interviews: the story bank (optional)
  content/drill.toml            [[card]] category, question, answer (Markdown)
  content/ask.toml              [[group]] title, questions = [...]; optional top-level title
  content/glossary.toml         [[term]] term, full, definition (optional but expected)
```

**book.toml.** `slug`, `key` (browser storage prefix, unique among the books), `brand` (short name), `title`, `default_theme`, `fun` (`"koi"` or `"none"`), optional `deliver_to`, `ask_title`, `export_title`. `[event]`: `date`, `start`, `end` (24-hour), `tz` (IANA zone; US zones print as ET, CT, MT, PT), `medium`, `attendees`, `line` (one sentence on what the book holds), optional `share_line`. The builder writes the home event line from these: "Friday, December 4, 2026, 1:00–2:00 PM ET, Teams, with …". `[[columns]]` `id`, `title`, `subtitle` (2 to 5). `[reference]` `title`, `subtitle`. `[notes]` `types` and `speakers` as `[key, label]` pairs (default types: Question, Answer heard, Action, Decision, Risk; default speakers: the attendees' first names, then Me and Other). `[lint]` `forbidden` (phrases warned about in presentable text) and `glossary_ignore` (capitalised words that need no glossary entry). `[[links]]` `label`, `href` (https only; public pages only, for interviews).

**Section** (`content/sections/<name>.md`):
```markdown
+++
id = "s-cockpit"            # s- prefix; letters, digits, -
column = "today"            # a column id, or "ref" for the Reference grid
title = "Cockpit card"
summary = "Who they are · your goals · the one sentence"   # the card's line on the board
order = 10                  # board order within the column
private = false             # true: amber edge, never reachable in present mode
share = false               # true: kept in a share copy (never with private = true)
+++
**Who they are.** …

::: say
“The one sentence you say aloud.”
:::

::: guard
**Hold:** what you keep back.
:::
```

Markdown is CommonMark with tables; raw HTML is allowed for special blocks. Containers (one level, no nesting): `::: say` (blue: say this), `::: q` (amber: a question for the room, "**For discussion:** …"), `::: guard` (amber: private), `::: big` (the one line that matters), `::: tagline`, `::: formula` (monospace). Raw HTML blocks: `<table class="kv">` (two-column facts), `<table class="stack">` (stacks on narrow screens), `<tr class="ov">` (highlighted row), `<div class="tree"><div class="tr"><div class="nd">…</div></div></div>` (box diagram; `nd dark`, `nd md`). No scripts, inline handlers or remote images, fonts or frames (the checker refuses them); plain `<a href>` links to the web are fine.

**Map** (`content/maps/<map>.toml`, map id lowercase letters only):
```toml
id = "ours"
label = "Our platform"                 # tab and sidebar label
order = 2                       # present order
title = "Our platform: better decisions at every level of the business"
subtitle = "What it is for, how it is built and how it behaves. Select any part to open it."
summary = "Objective, build and behaviour"     # the home quick card's line
layout = "sequence"             # or "columns"
sources = "Source: our platform README and decision records, December 2026."

[[cascade]]                     # sequence only, 0 to 3 cells
label = "PRIMARY OBJECTIVE"
text = "…"

[sequence]
heading = "The build"
description = "Eight parts, each answering one question with the answer before it"
parts = [ { part = "ours-objective", label = "1 · Why", title = "Objective", text = "What is it for?" } ]   # 1 to 8
supporting = [ { part = "ours-levels", label = "Who it serves", title = "Every decision level", text = "…" } ] # 0 to 4

# layout = "columns": 1 to 4 [[columns]], widths summing to 5 (reference: 1, 2, 1, 1)
# [[columns]]
# heading = "Your platform"
# description = "…"
# width = 2          # 1 or 2
# grid = 2           # 2 puts its cards two across
# parts = [ { part = "theirs-platform", label = "On site", title = "Their platform", text = "…" } ]
```
Every part except `sources` must appear in exactly one slot of its map. The map's footer shows the `sources` line, "All sources" (when a `sources` part exists) and "Next: <next map> →".

**Part** (`content/parts/<name>.md`): front matter `id` (`<map>-…`), `map`, `eyebrow` ("Part 4 of 8 · How it is built"), `title`; Markdown body. Parts go on a shared screen, so `::: guard` and private material are refused there. The part with `id = "sources"` lists every source for every map; it has no `map` slot and is reached from the footers.

**Story** (`content/stories/<name>.md`, interviews): front matter `id` (`st-…`), `label` ("Story A"), `title`, `summary` (what it proves), `order`. Body: situation, task, what you did, the result with its number and the number's basis, and a `::: say` line that ties it to this role. Stories are always private: the story bank view, search and the book view show them, present mode and share copies never do.

**Drill** (`drill.toml`): `[[card]]` `category`, `question`, `answer` (Markdown; `::: guard` allowed, since the drill is never on screen). Categories show as filter chips in source order.

**Ask** (`ask.toml`): optional `title`, then `[[group]]` `title`, `questions = ["…"]`.

**Glossary** (`glossary.toml`): `[[term]]` `term` ("IP"), `full` ("Internet Protocol", required for an acronym), `definition` (one or two sentences; required for a plain technical term). Put every acronym and technical term the book uses here. The page then shows "IP = Internet Protocol" when the reader hovers over any IP in sections, stories, parts, maps and drill answers (plurals such as PLCs included), and lists every entry on a Glossary page linked from the sidebar, the home quick cards, search and the one-page book. That page has a sticky "← Jump back to <where you were>" button (and `Esc`) that returns to the same view, open card and scroll position. The checker warns about capitalised words that look like acronyms and aren't in the glossary or `glossary_ignore`. A hyphen and a short number are part of the acronym, so write the term as it appears (`GLP-1`, `COVID-19`); fiscal, calendar and model years (`FY2026`, `FY26`, `CY2025`) are never flagged.

## Information architecture

The home page has a **quick row** (Present: one card per map and Start presenting; Practice and tools: drill, ask list, story bank, glossary, notepad, koi pond), then **columns of section cards grouped by what each is for**, then a **Reference** grid. Cards with an amber left edge are private. Keep a book to what the user will use in the hour: 20 to 30 sections, two or three maps (a sequence map has up to 8 parts plus 4 supporting; a columns map usually 5 to 12), 20 to 50 drill cards. For a small meeting, three columns of three or four cards is plenty; never make a column for one card.

### Business meeting

Columns: `today` Today (The hour itself) · `them` Who they are · `say` What I say · `guard` What I guard, then Reference. A column is not private by itself: set `private = true` on every section in What I guard.

| Column | Cards (adapt to the meeting) |
|---|---|
| Today | **Cockpit card** (who they are, your goals, the one sentence, three things to leave them with, stance, outcome ladder minimum/target/stretch, honest answers ready, what goes on screen) · **Before you dial in** (private: your hat and any conflict of interest, what you can share before an NDA, logistics) · **Run of show** (minute by minute) · **Close** (the words to close with, and what to agree before hanging up) |
| Who they are | The company (people, history, funding, location) · their proof point or results · their product or platform · their stated goals and direction, in their words, sourced |
| What I say | Your offering by outcome · architecture · status, stated honestly · the fit · the seams where the two would join · the pilot or next step |
| What I guard | IP and what is NDA-only · objections and answers · numbers and their basis · corrections (where public material about you or them is wrong) |
| Reference | Definitions, standards (e.g. ISO 22400), sources |

Maps (two or three): **theirs** (columns layout, widths 1, 2, 1, 1: their proof point, their platform, their direction, our questions), **ours** (sequence: cascade objective → held to → the means; eight parts Why, Why, What, How, How, How, Behaves, Today; four supporting), **the fit** (sequence: cascade their goal → what stands between → the proposal; eight parts: where each sits, gaps, mutual need, seams, their goals, how we decide, one pilot, next steps; four supporting). Drill categories: the offering, control or technical depth, fit, objections. Ask groups: their mission and goals first, then how they deploy, strategy and IP, safety and governance, data, technical, commercial. Speakers: the attendees, Me, Other.

### Interview

Columns: `today` <the interview day> (The hour itself) · `who` Who and where (the person, the company, the role) · `say` What I say (openers, the approach, my questions) · `stand` What I stand behind (gaps, numbers, technical answers), then Reference.

| Column | Cards |
|---|---|
| Day | Cockpit card (three things to leave the interviewer with, stance, the company's priorities, the presentation, honest answers) · Logistics (private: pay range and its source, base and travel, work authorization, the number they will call from) · Close (the closing words) |
| Who and where | The company (sites in scope, process vocabulary) · Posting duties to stories (each duty mapped to the stories that prove it) · The posting, as posted |
| What I say | Openers (tell me about yourself, why this company, why this role, why leave) · The presentation (the maps, in brief) · Questions to ask <interviewer> · First 90 days (learn, deliver something small, propose the standard) |
| What I stand behind | Gaps and honest answers (private) · Numbers and their basis · Technical depth the role names |
| Reference | Overview (round, interviewer, date and time) · References (people, with how each knows you) · Sources |

Maps (two): **Experience** (columns layout: where I've done this work, what those plants taught me including the lesson I got wrong (width 2, grid 2), how I'd start, technical depth) and **The approach** (sequence: cascade business goal → the program's mission → the means; eight parts in four phases, Define ×4 (Goals, Current state, What's already solved, The gap), Design ×2 (Approach, Infrastructure), Deliver (Implementation), Close (Long term and close); supporting: who it serves and what it delivers). Story bank: ten to twelve lettered stories re-cut for the role; reuse the user's own stories from their earlier books and notes rather than inventing new ones. Drill: 30 to 50 questions across Openers, Behavioural, Technical, Role, Gaps. Ask groups: the team and its goals, the plants, how success is measured, the process from here. `[[links]]`: the user's public pages only. Speakers: the panel's first names, Me, Other.

### Every book

- A **cockpit card** first. It must stand alone: if the user reads only it, they can run the meeting.
- **Private by default.** Anything about the user's strategy, their other roles or candidacies, pay, gaps, conflicts, what to hold back, or a bridge number goes in a `private = true` section or a `::: guard` block. Never in a map or part.
- **Say / Hold.** In an answer, `::: say` is what the user says aloud and `::: guard` with **Hold:** is what they keep back.
- **Sources.** Cite the source of every fact about them, in the section or the map's `sources` line and the `sources` part, and mark vendor-reported figures as vendor-reported. Facts from mail say who said them and when.
- **Honest answers ready**: what isn't built, what the user hasn't done, the criterion most likely to say "not yet". Never "first", "only" or "novel" without prior-art evidence; put them in `[lint].forbidden`.
- **Questions on the map**: a `::: q` with **For discussion:** at the end of a part invites the room to correct the read.
- **Voice**: second person in private cards ("Your hat"), first person in what they say aloud. Plain words, whole sentences, numbers with their basis. Map text is for the other side: credit their results in their terms, and describe the user's work by outcome rather than mechanism until an NDA is signed. The event line has the weekday, the time zone and the medium.

## How the book behaves

| Key | Does |
|---|---|
| `/` | Jump-to search over sections, parts, stories, glossary terms and views; `↑` `↓` pick, `Enter` opens (not while presenting) |
| `N` | Notepad drawer over whatever is on screen; `Esc` or `Ctrl/Cmd+Enter` closes it and returns exactly there |
| `P` | Present mode: maps full width; sidebar, Notes button, private cards and every non-map route refused |
| `←` `→` | Previous/next card inside an open card (board order for sections, map order for parts), or question in the drill |
| `Space` | Drill: show or hide the answer |
| `Esc` | Close the notepad, else the open card; on the Glossary page, jump back |

Routes are hashes: `#home`, `#map-<id>`, `#<part id>`, `#<section id>`, `#drill`, `#ask`, `#stories`, `#glossary`, `#fun`, `#book`. The one-page book renders every section, story and part, then the glossary. The theme starts as set (dark by default) and is remembered. The fun page is a koi pond (feed, stir, Breathe, Night, Petals, Sound).

**Notepad.** Each note records where it was started (label, route, book-view anchor), the quoted selection if any (select text, then press `N`), whether the user was presenting, a Type chip (Question, Answer heard, Action, Decision, Risk), a Who chip (the speakers), created and updated times with the time zone, and the build stamp. `N` continues the current note in the same place and starts a fresh one after they move. The list filters by type and speaker; **Go to where I wrote it** reopens the place and highlights the quote. Delete takes two clicks. Notes save 0.7 s after typing stops, on Done, on page hide and on unload, to the first backend that works: `serve.py` (straight into `notes/`), a connected folder (Chrome or Edge from disk: **Connect notes folder** once, then **Allow on every visit**), or the browser only. A browser copy is always kept and merged by id.

**Note file** `notes/<YYYY-MM-DD>_<HHMM>_n-<id>.md`:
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

**serve.py** listens on 127.0.0.1 only (default port 4611; another free port if that one is held, and it prints the address), checks the Host header, validates note names, caps notes at 1 MB, writes atomically, serves no directory listings, and binds the same port again straight after a restart.

## Share copy

`prepdeck share <slug>` keeps every map and part, the glossary, and only sections marked `share = true` (none by default). It drops private sections, stories, every `guard` and private element, the drill, the ask list, the notepad and the koi pond, and uses `share_line` as the event line. It fails if anything private is left. Mark for sharing only sections written for the other side, such as an agenda. Test it with `prepdeck test <slug> --dir dist/<slug>-share`, zip the folder yourself if the user wants a zip, and open it before it goes anywhere.

## Checks (`prepdeck check`)

Errors: ids (pattern, unique, not reserved: `home`, `drill`, `ask`, `fun`, `book`, `notes`, `stories`, `glossary`, `g-…`, `map-…`); `key` unique among the books; every section's column exists and every map slot names a part of that map, each part in exactly one slot; every `#` link resolves; no `::: guard`, `.guard` or private material in maps or parts; no remote resources, scripts or inline handlers; map limits (sequence 1 to 8 plus 0 to 4 supporting; columns 1 to 4 with widths summing to 5); drill and ask complete; glossary terms complete and unique; links https. Warnings: forbidden phrases in presentable text (whole words; "only" does not match "read-only"), acronyms missing from the glossary, `index.html` over 400 KB or a zip over 1 MB, ids without their usual prefix. Each finding names the file and line.

## Verify

1. `prepdeck check <slug>` reports 0 errors, and every warning is read and either fixed or deliberate.
2. `prepdeck test <slug>` must end with every test passing. It builds, runs the server tests (wrong Host refused, bad names, size limits, DELETE outside `/api/notes/`, no directory listing, same port after a restart), then the page checks (`checks.js`, about 200 to 260 of them) in jsdom twice: without a server and served by the package's own `serve.py`. They cover the board, cards and arrows, maps, present mode and its route guard, search, drill, ask ticks and copy, the book view, theme, the koi pond's controls, the whole notepad (quote, chips, fresh-if-moved, list, filters, go-to, two-click delete, files on disk and reload) and the glossary (hover titles, links, jump back). It stops every server it started and checks no port is left listening. jsdom must be installed once (Setup, step 3). `--browser` also runs the same checks in Chromium through Playwright for Python when it is importable; that path has not yet been run anywhere, so say so if you use it.
3. **Live test in the user's browser** before delivery, when you can drive it: open the package served; open a section, select a sentence, press `N`, tap a Type and a Who, type, wait for "Saved to notes/"; check the file on disk has every header field; `Esc` returns to the open card; Home then `N` starts a fresh note; Go to where I wrote it highlights the quote; present mode hides the sidebar and refuses a private section's URL; hover an acronym; open the glossary from a card and jump back; drill `Space` and `→`; search; book view; theme; feed the koi; clear the browser copy and reload (notes come back from disk); delete every test note (two clicks within 4 s) until `notes/` holds only `README.md`; open `index.html` from disk and use **Connect notes folder** once (the user's click; the picker can't be automated).
4. **Clean up**: stop every server you started, confirm no port you used is still listening, close every tab you opened, and leave the user's own servers and tabs alone.
5. Read the cockpit card once more against the calendar event and the latest mail: time, attendees, medium, anything changed.

`prepdeck selftest` checks the builder itself (checker fixtures, build determinism). Run it after changing prepdeck or a workspace `template/`, not for a normal book.

jsdom has no layout, so the tests cannot see how the book looks: tooltips, the sticky jump-back bar, scroll positions, breakpoints and contrast are only seen in a real browser (step 3).
