---
name: prepdeck-deck
description: Build an offline browser presentation (slide deck) with the prepdeck CLI. The result is a 1920x1080 deck that opens by double-clicking index.html, advances by click or clicker, builds bullets one click at a time, shows speaker notes and a timer in a presenter window, has a slide-out navigation panel, a fit check that flags slides that run off the screen, and a glossary that spells out acronyms on hover and opens with G. Use whenever the user asks for a presentation, deck, slides, talk, briefing or keynote, or asks to rebuild, update, test, package or share one. For meeting or interview prep books use the prepdeck-book skill; both run on the same CLI.
---

# Presentation deck (prepdeck)

A deck is one folder that runs in any browser with no network, no install and no account. You never hand-write the page. You write **sources** (TOML front matter and Markdown notes, one file per slide) and `prepdeck` checks them, builds the page, tests it and zips it. The same CLI makes prep books; anything under `decks/` is a presentation.

Setup is the same as for prep books: the `prepdeck` CLI (`uv tool install git+https://github.com/reh3376/prepdeck`, asking first on the user's computer), a workspace (`$PREPDECK_HOME`, else ask the user once), and jsdom for `test` and `pack` (`$PREPDECK_NODE_MODULES`). The worked example is `examples/decks/line4-review` in the prepdeck repository; it uses every layout.

## Where things are

```
<workspace>/
  decks/<slug>/                   one folder of sources per presentation
    deck.toml                     title, presenters, theme, fonts, lint
    glossary.toml                 [[term]] term, full, definition
    slides/NN-name.md             one slide each, in file-name order
    charts/*.svg                  charts for `chart` slides
    html/*.html, hooks/*.js       custom slides (the `html` layout)
  dist/<slug>/                    the built deck: index.html, assets/fonts.css, assets/fonts/LICENSE.txt, README.md
  dist/<slug>_<YYYY-MM-DD>.zip
```

## Workflow

1. **Gather.** The paper, memo or notes the talk is based on, the audience, the slot length, the event. Ask the user only for what those don't settle: the one point the room should leave with, and anything they must not say.
2. **Plan the arc** before any file: one line per slide, its layout and its single message as the slide title. Titles are sentences that state the finding ("Changeovers were the biggest loss"), not topics. About one slide per minute.
3. **Scaffold.** `prepdeck new <slug> --deck` writes `decks/<slug>/` with one example of every layout. It builds as is. Delete the examples you don't use.
4. **Write the slides** (format below), with speaker notes under each, and the glossary.
5. **Check.** `prepdeck check <slug>` until 0 errors; read every warning.
6. **Test.** `prepdeck test <slug>`.
7. **Pack.** `prepdeck pack <slug> [--to <folder>]` builds, tests, zips and prints the SHA-256.
8. **Look at it** in Chrome (`prepdeck serve <slug>` opens it): every slide, every build, the presenter view (P), the glossary (G). Press O (or open the deck with `#fit`) to run the fit check: it steps through every slide fully built and lists any element that runs off the left or right edge or into the footer, and the tab title reads FIT OK or FIT FAIL with the slide numbers. jsdom cannot see layout, so a slide that overflows is only caught here. If you can't drive the user's browser, list this as theirs to do.
9. **Audience copy, only if asked.** `prepdeck share <slug>` writes `dist/<slug>-share/` with the speaker notes removed. Sending it is the user's call.
10. **Report** the zip path, how to open it, slide count and running order, the test result and what was not looked at in a real browser.

Updating: the sources are the truth; never edit a built `index.html`. Change the sources and pack again; the build stamp counts up.

## deck.toml

```toml
slug = "line4-review"             # must match the folder
title = "Line 4 Turnaround"
subtitle = "Quarterly operations review"
presenters = ["Dana Ruiz", "Sam Okafor"]
date = "December 2026"
default_theme = "dark"            # light, dark or accent; a slide can set its own
page_numbers = true
deliver_to = "~/Documents/decks"  # optional; pack copies the zip here
css = ["deck.css"]                # optional extra styles inside the deck folder

[theme]
preset = "oak"                    # oak (amber on charred oak) or slate (teal on slate)
accent = "#FFB020"                # optional overrides: ink, ink_2, paper, paper_2, accent, accent_text,
                                  # eyebrow_dark, second, second_text, accent_bg, accent_bg_text,
                                  # text_light, body_light, muted_light, text_dark, body_dark, muted_dark, serif, sans

[fonts]                           # optional; default is IBM Plex. Must be an offline fonts.css (data: URIs)
css = "~/fonts/eb-garamond-inter/fonts.css"
license = "~/fonts/eb-garamond-inter/OFL.txt"

[lint]
forbidden = ["synergy"]           # phrases to flag on slides and in notes
dashes = "warn"                   # em and spaced en dashes: warn, error or off
glossary_ignore = []              # all-caps words that are not acronyms
```

## Slide files

`slides/NN-name.md`: TOML between `+++` lines, then the speaker notes in Markdown. The number sets the order; the name after it is the slide id unless `id` is set.

```
+++
layout = "bars"
eyebrow = "Where the time went"
title = "Changeovers were the biggest loss"
source = "Source: downtime log"
lead = "Parts waits are smaller, *and the easiest to fix.*"
lead_build = 1

[[bar]]
label = "Changeovers"
value = 14.5
unit = "hours a week"
+++
Changeovers cost 14 and a half hours a week. ...

CLICK. Parts waits were smaller but the easiest to fix.
```

Every slide takes: `layout` (required), `id`, `theme`, `eyebrow`, `title`, `nav_title` (shorter title for the navigation panel and presenter view), `source` (footer line), `lead` (sentence under the body) with `lead_build`, `class` (extra CSS class), `order`.

In any text field: `*text*` is highlighted in the accent colour, `**text**` is bold, and a newline (`\n`) breaks the line.

| Layout | Use for | Fields |
|---|---|---|
| `cover` | opening slide | `title` (use `\n` for the line break), `subtitle`, `eyebrow`, `byline` (default: the presenters) |
| `stats` | one to four headline numbers | `[[stat]]` `value`, `low` (makes a range: "2M to 4M", both ends count up, each with the prefix and suffix), `prefix`, `suffix`, `decimals`, `from` (count-up start), `caption`, `accent`, `build`. A text `value` shows as written, with no count-up |
| `compare` | two or three positions side by side | `[[card]]` `tag`, `heading`, `items`, `text`, `accent`, `build`; `pills` (numbered takeaways under the cards), `pills_build` |
| `cards` | two to six points or figures | `[[card]]` `tag`, `heading`, `text`, `value`, `items`, `accent`, `build`; `columns` 2, 3 or 4 |
| `bars` | a few quantities to compare | `caption`, `max`; `[[bar]]` `label`, `note`, `value`, `prefix`, `suffix`, `decimals`, `unit`, `color` (accent, second, hatch or muted), `build` |
| `rows` | timelines, signals, schedules | `head` (three column labels); `[[row]]` `when`, `what`, `means`, `build` |
| `statement` | a quote and what it means | `quote`, `attribution`, `statement` (appears on the first click unless `statement_build = 0`) |
| `chart` | a hand-made SVG chart | `svg` (file in the deck folder), `width` (px), `caption`, `[[legend]]` `label`, `color`; `[[event]]` `label`, `text`, `build` |
| `text` | plain Markdown when nothing else fits | `text` (Markdown: paragraphs, lists) |
| `close` | the last slide | `quote`, `eyebrow`, `byline`, `small` |
| `html` | interactive or one-off slides | `file` (body HTML), `script` (hook JS), `steps` (clicks the hook uses) |

**Click builds.** Any item with `build = N` stays hidden until the Nth click on that slide; items without one animate in on entry. Number builds 1, 2, 3 with no gaps. Write `CLICK.` in the notes where each click happens, one per build; the checker counts them.

**Charts.** Write the SVG by hand with a `viewBox`, real numbers and an `aria-label`. Classes that animate: `draw` on a path with `pathLength="1"` draws the line, `pt` pops a point, `sf` fades in; set `style="--d:500"` for the delay in ms. Colours: `#FFB020` amber, `#4CC3FF` blue, `#DDD1BE` labels, `#5B4F43` gridlines on dark slides. No `<script>`, no event handlers, no remote images. See `examples/decks/line4-review/charts/oee.svg`.

**Custom slides (`html` layout).** For a simulator or anything the layouts can't do. The body file is plain HTML (no `<script>`, no `onclick=`). Behaviour goes in the hook script, which registers `Deck.hooks['<slide id>'] = { steps, init(slide), enter(slide, built), step(k, slide), leave(slide), key(key, slide) }`; `key` returns true when it used the key. Hooks may not load anything from the network. See `examples/decks/line4-review/hooks/poll.js`. A library such as three.js can be pasted into the hook file; the checker warns that it contains network calls, which is expected for that kind of library.

**Glossary.** Every acronym on a slide needs a `[[term]]` with `full`; the checker flags the ones that don't. A hyphen and a short number are part of the acronym, so write the term as it appears (`GLP-1`, `COVID-19`; plurals like `GLP-1s` match it). Fiscal, calendar and model years (`FY2026`, `FY26`, `CY2025`) are never flagged. The builder marks the first use on each slide; hovering shows "IP = Internet Protocol", and G opens the full list with this slide's terms highlighted; Esc, G or "Back to slide N" returns to the same slide and build.

**Speaker notes** are required (a warning if empty) and stay out of the audience copy. Write them as the presenter will say them, a short paragraph per point.

## Fit

Slides are a fixed 1920x1080 stage, so text that is too long overflows rather than wraps away. The checker warns past these: title 90 characters, cover title 40, statement quote 110, card text 220, six items per list or card, four stats, six bars or rows, text slide 700 characters. Split the slide instead of shrinking the type.

## Presenting (what the built README tells the presenter)

Right arrow, Space, Page Down or click: next build or slide. Left, Page Up or right-click: back (the previous slide comes back fully built). P presenter view (notes, timer, build count, next slide title, its own Next and Back buttons). F full screen. B black screen. G glossary. O fit check (every slide, fully built). N or the left screen edge: navigation panel (Home, back 2, back 1, forward 1, forward 2, Last, Glossary). Home and End. `#12` in the address opens slide 12. Print to PDF prints every slide fully built.

## Checks (`prepdeck check`)

DCK-C01 slide ids · C02 layout fields · C03 click builds numbered 1..n · C04 notes present and CLICK markers match builds · C05 no remote resources, scripts or inline handlers in slide files · C06 referenced files exist inside the deck folder · C07 fit · C08 dashes and forbidden phrases · C09 glossary entries complete and unique · C10 acronyms covered by the glossary · C11 page size.

## Verify

1. `check` reports 0 errors and every warning is fixed or deliberate.
2. `test` passes: about 40 behaviour checks in jsdom (every build on every slide, back lands built, keys, address routing, glossary open and return, navigation panel, presenter messages, count-ups end on their values, notes hidden, offline, print rules). jsdom must be installed once (see Setup).
3. Look at every slide in Chrome (step 8 above). Say plainly if this was not done.
