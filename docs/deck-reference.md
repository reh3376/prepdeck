# Slide deck reference

This page lists every setting, slide layout and option in a prepdeck slide deck. Read [your first slide deck](first-deck.md) first if you have not made one yet; it walks through the most common edits step by step. Come back here when you want a layout or setting the walkthrough did not use.

If Claude builds your decks for you, you do not need this page. It is useful when you want to check or change what Claude wrote.

The worked example in this repository, [`examples/decks/line4-review`](../examples/decks/line4-review), uses every layout. `prepdeck new <name> --deck` gives you a copy of it to edit.

## Contents

- [How a deck is put together](#how-a-deck-is-put-together)
- [deck.toml](#decktoml)
- [Slide files](#slide-files)
- [Text styling](#text-styling)
- [Layouts](#layouts)
- [Click builds](#click-builds)
- [Speaker notes](#speaker-notes)
- [Charts](#charts)
- [Custom slides](#custom-slides)
- [Glossary](#glossary)
- [Fit](#fit)
- [Presenting](#presenting)
- [Audience copy](#audience-copy)
- [Checks](#checks)
- [Tests](#tests)

## How a deck is put together

You never edit the finished page. You edit **source files** in `decks/<name>/` inside your workspace, and the `prepdeck` program turns them into the finished deck in `dist/<name>/`. When you change a source file, run `prepdeck pack <name>` again to get a new zip.

```
decks/<name>/
  deck.toml                 the deck's settings: title, presenters, theme, fonts, checks
  glossary.toml             acronyms, spelled out
  slides/NN-name.md         one file per slide, in file-name order
  charts/*.svg              charts for chart slides (optional)
  html/*.html, hooks/*.js   custom slides (optional)
```

The finished deck, in `dist/<name>/`, is `index.html` (the whole deck in one file; double-click it to open it), `assets/fonts.css` and its license (so it works offline), and a `README.md` with the keys for presenting.

The source files are plain text: TOML for settings and Markdown for notes. If those are new to you, the [prep book reference](book-reference.md#reading-toml-and-markdown) explains both in a few lines.

**Names.** A deck name is 3 to 40 characters of lowercase letters, digits and hyphens, such as `acme-talk`.

**Before you write slides, plan the talk.** Write one line per slide: its layout and its single message. Make each title a sentence that states the point ("Changeovers were the biggest loss"), not a topic ("Losses"). Allow about one slide per minute.

## deck.toml

```toml
slug = "acme-talk"
title = "Faster Changeovers on Line 2"
subtitle = "Plant review, Acme Film"
presenters = ["Dana Ruiz"]
date = "January 2027"
default_theme = "dark"
page_numbers = true
# deliver_to = "~/Documents/decks"
# css = ["deck.css"]

[theme]
preset = "oak"

[lint]
forbidden = ["synergy", "game-changer"]
dashes = "warn"
glossary_ignore = []
```

| Setting | What it does |
|---|---|
| `slug` | The deck's name. Must match its folder name. |
| `title`, `subtitle` | Shown on the cover slide and in the browser tab. |
| `presenters` | A list of names, shown on the cover and close slides unless a slide sets its own byline. |
| `date` | Written as you want it shown, such as "January 2027". |
| `default_theme` | The look of every slide: `"dark"`, `"light"` or `"accent"`. A slide can set its own. |
| `page_numbers` | `true` shows the slide number in the corner. |
| `deliver_to` | Optional. The folder where `pack` copies the finished zip. Same as `pack --to`. |
| `css` | Optional. Extra style files inside the deck folder, for people who know CSS. |

**`[theme]`** sets the colors. `preset` is `"oak"` (amber on dark brown) or `"slate"` (teal on dark blue-gray). Any single color can then be changed by name, written as a hex color code such as `"#FFB020"`: `ink`, `ink_2`, `paper`, `paper_2`, `accent`, `accent_text`, `eyebrow_dark`, `second`, `second_text`, `accent_bg`, `accent_bg_text`, `text_light`, `body_light`, `muted_light`, `text_dark`, `body_dark`, `muted_dark`. `serif` and `sans` change the font names used.

**`[fonts]`** (optional) replaces the built-in IBM Plex fonts. `css` points at a `fonts.css` file whose fonts are embedded in it (as `data:` addresses, with no web links, so the deck works offline) and `license` at the fonts' license file. Both paths can start with `~` for your home folder.

**`[lint]`** sets three checks:

- `forbidden`: words or phrases you do not want on slides or in notes.
- `dashes`: what to do about long dashes (em dashes and en dashes with spaces around them): `"warn"`, `"error"` or `"off"`.
- `glossary_ignore`: all-capital words that are not acronyms and need no glossary entry.

## Slide files

Each slide is one file in `slides/`, named `NN-name.md`. The number sets the order (`01`, `02`, ...) and the name after it becomes the slide's id. The settings go at the top between two `+++` lines, and the speaker notes go underneath.

```
+++
layout = "bars"
eyebrow = "Where the time went"
title = "Changeovers were the biggest loss"
source = "Source: Line 2 downtime log, 2026"
lead = "Parts waits are smaller, *and the easiest to fix.*"
lead_build = 1

[[bar]]
label = "Changeovers"
value = 15
unit = "hours a week"
+++
Changeovers cost 15 hours a week.

CLICK. Parts waits were smaller but the easiest to fix.
```

Every slide can have these settings:

| Setting | What it does |
|---|---|
| `layout` | Required. Which of the [layouts](#layouts) the slide uses. |
| `id` | Optional. Overrides the id taken from the file name. |
| `theme` | `"dark"`, `"light"` or `"accent"` for this slide only. |
| `eyebrow` | The small line above the title. |
| `title` | The slide's title: one sentence with its point. |
| `nav_title` | A shorter title for the navigation panel and presenter view. |
| `source` | A line at the foot of the slide, such as where a number came from. |
| `lead`, `lead_build` | A sentence under the body, and the click it appears on. |
| `class` | An extra CSS class, for people who know CSS. |
| `order` | Optional. Overrides the order taken from the file name. |

To remove a slide, delete its file.

## Text styling

In any text setting:

- `*text*` shows the text in the accent color.
- `**text**` makes it bold.
- `\n` starts a new line, as in `title = "Faster changeovers\non Line 2"`.

## Layouts

Each layout is a kind of slide. Pick the one that fits the slide's single message.

| Layout | Use it for |
|---|---|
| `cover` | The opening slide. |
| `stats` | One to four big headline numbers. |
| `compare` | Two or three options or positions side by side. |
| `cards` | Two to six points, steps or figures. |
| `bars` | A few quantities to compare, as bars. |
| `rows` | A timeline, schedule or list of signals, in three columns. |
| `statement` | A quote, then what it means. |
| `chart` | A chart you draw as an SVG file. |
| `text` | Plain paragraphs and bullets, when nothing else fits. |
| `close` | The last slide. |
| `html` | An interactive or one-off slide you write yourself. |

### cover

`title` (keep it under 40 characters; use `\n` to break the line), `subtitle`, `eyebrow`, `byline` (by default, the presenters).

### stats

One `[[stat]]` per number, up to four. Numbers count up when the slide appears.

| Setting | What it does |
|---|---|
| `value` | The number. If you write text instead (in quotes), it shows as written with no count-up. |
| `low` | Makes a range, such as 2M to 4M. Both ends count up. |
| `prefix`, `suffix` | Text before and after the number, such as `"$"` or `"%"`. Put a space in the suffix to separate it: `" min"`. |
| `decimals` | How many decimal places to show. |
| `from` | Where the count-up starts. |
| `caption` | A line under the number. |
| `accent` | `true` shows it in the accent color. |
| `build` | The click it appears on. See [click builds](#click-builds). |

```toml
[[stat]]
value = 90
suffix = " min"
accent = true
caption = "Average changeover, before any SMED work."
```

### compare

One `[[card]]` per option, two or three. Each has `tag` (a small label such as "Option A"), `heading`, `items` (a list of short points) or `text`, `accent` and `build`. Under the cards, `pills` is a list of numbered takeaways, shown on the click set by `pills_build`.

### cards

Two to six `[[card]]`s. Each has `tag`, `heading`, `text`, `value` (a big figure), `items` (a list), `accent` and `build`. `columns` sets how many go across: 2, 3 or 4.

### bars

`caption` (a line under the bars) and `max` (the value of a full-length bar; by default the largest bar fills nine tenths of the width). Then one `[[bar]]` per quantity, up to six:

| Setting | What it does |
|---|---|
| `label` | The bar's name. |
| `note` | A small line under the label. |
| `value` | The number. |
| `prefix`, `suffix`, `decimals`, `unit` | How the number is written, such as `unit = "hours a week"`. |
| `color` | `"accent"`, `"second"`, `"hatch"` (striped) or `"muted"`. |
| `build` | The click it appears on. |

### rows

`head` is a list of three column labels, such as `["When", "What", "What it means"]`. Then one `[[row]]` per line, up to six, each with `when`, `what`, `means` and `build`.

### statement

`quote` (keep it under 110 characters), `attribution` (who said it), and `statement` (what it means). The statement appears on the first click; set `statement_build = 0` to show it straight away.

### chart

`svg` (the chart file, inside the deck folder, such as `"charts/oee.svg"`), `width` (in pixels), `caption`, then optional `[[legend]]` entries (`label`, `color`) and `[[event]]` callouts (`label`, `text`, `build`). See [charts](#charts).

### text

`text`: Markdown paragraphs and lists. Use three double quotes to write text over several lines:

```toml
text = """
- Sign off the changeover standard
- Name the study engineer

Questions to *Dana*.
"""
```

### close

`quote` (the closing line), `eyebrow`, `byline` (by default, the presenters) and `small` (a small line at the bottom, such as contact details).

### html

`file` (the slide's HTML), `script` (its behavior) and `steps` (how many clicks it uses). See [custom slides](#custom-slides).

## Click builds

Anything with `build = N` stays hidden until the Nth click on that slide. Anything without a `build` appears with the slide. Number the builds 1, 2, 3 on each slide, with no gaps.

For every build, write `CLICK.` in the speaker notes at the point where you click, one per build. The check counts them and tells you if the numbers do not match. That way your notes always tell you when to click.

Going back with the left arrow shows the previous slide fully built.

## Speaker notes

Everything under the second `+++` line is the slide's speaker notes, in Markdown. Write them the way you will say them, a short paragraph per point. They show in the presenter view (press `P`) and are removed from the [audience copy](#audience-copy). The check warns about a slide with no notes.

## Charts

A chart slide shows an SVG file that you write by hand (or ask Claude to write). Give it a `viewBox`, the real numbers, and an `aria-label` that describes it for screen readers.

These classes animate when the slide appears:

- `draw` on a line (`<path>`) with `pathLength="1"` draws the line from start to end.
- `pt` makes a point pop in.
- `sf` fades an element in.
- `style="--d:500"` delays any of these by 500 milliseconds.

Colors that match the dark theme: `#FFB020` amber, `#4CC3FF` blue, `#DDD1BE` for labels and `#5B4F43` for gridlines.

For safety, a chart may not contain scripts, click handlers or images from the internet. See [`charts/oee.svg`](../examples/decks/line4-review/charts/oee.svg) in the example deck.

## Custom slides

The `html` layout is for anything the other layouts cannot do, such as a live poll or a simulator. It needs some knowledge of HTML and JavaScript.

- The `file` is plain HTML for the slide's body, with no `<script>` and no `onclick=`.
- The `script` file adds the behavior. It registers `Deck.hooks['<slide id>'] = { steps, init(slide), enter(slide, built), step(k, slide), leave(slide), key(key, slide) }`. `key` returns `true` when it used the key press.
- A hook may not load anything from the internet. A library such as three.js can be pasted into the hook file; the check then warns that the file contains network calls, which is expected for that kind of library.

See [`hooks/poll.js`](../examples/decks/line4-review/hooks/poll.js) in the example deck.

## Glossary

`glossary.toml` lists every acronym used on a slide. Each `[[term]]` has `term`, `full` (the spelled-out form, required for an acronym) and `definition` (one or two sentences).

```toml
[[term]]
term = "SMED"
full = "Single-Minute Exchange of Die"
definition = "A method for cutting changeover time by moving steps outside the stop."
```

The first time a term appears on each slide it is marked, and hovering over it shows "SMED = Single-Minute Exchange of Die". Press `G` to open the full glossary with this slide's terms highlighted; `Esc`, `G` or "Back to slide N" returns you to the same slide and click.

Write a term the way it appears, including a hyphen and a short number (`GLP-1`, `COVID-19`); plurals such as `GLP-1s` match it. Years such as `FY2026`, `FY26` or `CY2025` are never flagged. The check reports any acronym on a slide that is missing from the glossary.

**Important:** the deck's tests expect at least one glossary term to appear on a slide. A deck whose glossary terms appear only in the notes, or that has none on any slide, fails two tests when you pack it. Make sure at least one term you list appears in a slide's text.

## Fit

Slides are a fixed 1920 by 1080 pixel screen, so text that is too long runs off the slide instead of wrapping out of sight. The check warns when a slide passes these limits:

| What | Limit |
|---|---|
| Title | 90 characters |
| Cover title | 40 characters |
| Statement quote | 110 characters |
| Card text | 220 characters |
| Items in one list or card | 6 |
| Stats on one slide | 4 |
| Bars or rows on one slide | 6 |
| Text slide | 700 characters |

When a slide is too full, split it into two slides rather than making the text smaller.

The check counts characters but cannot see the real layout. To see it, open the deck in Chrome (`prepdeck serve <name>` opens it for you) and press `O`, or open the deck with `#fit` at the end of its address. The fit check steps through every slide fully built and lists anything that runs off the left or right edge or into the footer. The browser tab's title then reads FIT OK, or FIT FAIL with the slide numbers. Do this before every talk that matters.

## Presenting

Open `index.html` in a browser (Chrome works best), then:

| Key | What it does |
|---|---|
| `→`, `Space`, `Page Down` or click | Next click or slide. Presentation clickers send these keys. |
| `←`, `Page Up` or right-click | Back. The previous slide comes back fully built. |
| `P` | Presenter view in a second window: your notes, a timer, the click count, the next slide's title, and its own Next and Back buttons. |
| `F` | Full screen. |
| `B` | Black screen. Press again to come back. |
| `G` | Glossary. |
| `O` | Fit check. |
| `N`, or move the pointer to the left edge | Navigation panel: Home, back 2, back 1, forward 1, forward 2, Last, Glossary. |
| `Home`, `End` | First and last slide. |

Adding `#12` to the end of the address opens slide 12. To make a PDF, use the browser's Print and choose Save as PDF; every slide prints fully built.

## Audience copy

`prepdeck share <name>` writes `dist/<name>-share/`, a copy with the speaker notes removed, for sending to people after the talk. Open it and look through it before you send it. To send it as a zip, zip the folder yourself.

Do not run `prepdeck test` on the audience copy: one test checks the speaker notes, and it fails there because the notes have been removed on purpose.

## Checks

`prepdeck check <name>` reads every slide and reports problems before you build. Each finding names the file and line, with a code:

| Code | What it checks |
|---|---|
| DCK-C01 | Slide ids are valid and not used twice. |
| DCK-C02 | Each layout has the settings it needs. |
| DCK-C03 | Click builds are numbered 1, 2, 3 with no gaps. |
| DCK-C04 | Every slide has notes, and the number of `CLICK.` markers matches the builds. |
| DCK-C05 | No scripts, click handlers or internet resources in slide files. |
| DCK-C06 | Charts and custom slide files exist inside the deck folder. |
| DCK-C07 | [Fit](#fit) limits. |
| DCK-C08 | Long dashes and forbidden phrases. |
| DCK-C09 | Glossary entries are complete and not listed twice. |
| DCK-C10 | Every acronym on a slide is in the glossary. |
| DCK-C11 | The finished page is not too large. |

When it passes, it prints a summary such as `acme-talk: 4 slides, 1 click builds, 1 glossary terms`.

## Tests

`prepdeck test <name>` builds the deck and runs about 40 automatic checks on it: every click on every slide, going back, the keys, opening a slide by address, the glossary and returning from it, the navigation panel, the presenter view, count-ups ending on their numbers, notes kept hidden, working offline, and printing. `prepdeck pack` runs the same tests before it makes the zip.

The tests need Node.js and jsdom, set up once as the [README](../README.md#step-3-install-the-test-tool-jsdom) describes.

The tests cannot see how slides look. Only opening the deck in a browser and pressing `O` shows whether anything runs off a slide.
