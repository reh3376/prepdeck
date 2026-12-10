# Your first slide deck, by hand

This walkthrough takes you from an empty workspace to a finished, tested, zipped slide deck. It takes about 20 minutes. You will make a four-slide talk about changeovers at a made-up plant, then you can change it into your own talk.

If you use Claude, you don't need to do this: Claude does every step for you (see [Use it with Claude](../README.md#use-it-with-claude)). It is still the best way to understand what Claude makes and how to change it yourself.

**Before you start**, finish Steps 1 to 3 of [Install](../README.md#install), and have a plain-text editor such as [Visual Studio Code](https://code.visualstudio.com). Check with:

```bash
prepdeck --help                 # prints a list of commands
echo $PREPDECK_HOME             # prints your workspace folder
echo $PREPDECK_NODE_MODULES     # prints the jsdom folder
```

## 1. Create the deck

```bash
prepdeck new acme-talk --deck
```

prepdeck prints `created /Users/you/prepdeck/decks/acme-talk with a sample of every layout`. The `--deck` option makes a deck instead of a prep book. The folder holds:

```
~/prepdeck/decks/acme-talk/
  deck.toml              the deck's settings: title, presenters, date, theme
  glossary.toml          acronyms used on the slides, spelled out on hover
  slides/01-cover.md     one file per slide; the number sets the order
  slides/02-headline.md
  ...
  slides/11-close.md
  charts/oee.svg         a chart used by one sample slide
  html/, hooks/          a custom interactive slide used by another sample
```

Each slide file starts with the slide's settings between two `+++` lines, then your **speaker notes**: what you will say on that slide. The notes show in the presenter view and never on the screen.

## 2. Look at the samples

```bash
prepdeck serve acme-talk
```

This builds the deck and opens it in your browser. It has eleven sample slides, one for each layout. Click, or press the right arrow, to step through. Press `P` for the presenter view (allow the pop-up), `G` for the glossary and `N` for the navigation panel. Some items appear one click at a time: those are **click builds**.

The samples are the quickest way to see what each layout looks like. When you have looked, close the tab. (`serve` opens the file straight from disk for a deck, so there is nothing to stop in the terminal.)

## 3. Keep only what you need

Delete the sample slides this talk won't use:

```bash
cd ~/prepdeck/decks/acme-talk/slides
rm 03-question.md 04-quote.md 06-trend.md 07-plan.md 08-watch.md 09-poll.md 10-next.md
cd ~
```

Four slides are left: `01-cover.md`, `02-headline.md`, `05-losses.md` and `11-close.md`. Gaps in the numbers don't matter; slides run in file-name order. The unused files in `charts/`, `html/` and `hooks/` can stay; they are only used when a slide names them.

## 4. Set the deck's details

Open `~/prepdeck/decks/acme-talk/deck.toml` and change the first lines to:

```toml
slug = "acme-talk"
title = "Faster Changeovers on Line 2"
subtitle = "Plant review, Acme Film"
presenters = ["Dana Ruiz"]
date = "January 2027"
```

Leave the rest as it is. `slug` must match the folder name. The `[theme]` section further down picks the colors: `preset = "oak"` (amber on dark) or `"slate"` (teal on slate).

## 5. Write the slides

Replace the whole contents of each of the four slide files with the text below. Settings go between the `+++` lines; your speaker notes go after them.

`slides/01-cover.md`, the opening slide:

```
+++
layout = "cover"
eyebrow = "Plant review"
title = "Faster Changeovers\non Line 2"
+++
Open with the point: line 2 loses most of its time to changeovers, and that is the cheapest loss to fix.
```

`\n` in a title starts a new line. On a cover, the presenters' names from `deck.toml` appear automatically.

`slides/02-headline.md`, two headline numbers that count up when the slide appears:

```
+++
layout = "stats"
eyebrow = "Where we are"
title = "Changeovers take 90 minutes and happen twice a shift"
source = "Source: line 2 downtime log, December"

[[stat]]
value = 90
suffix = " min"
accent = true
caption = "Average changeover, before any SMED work."

[[stat]]
value = 6
caption = "Changeovers a day across three shifts."
+++
Two numbers frame the problem.

Each changeover takes about 90 minutes, and line 2 changes over six times a day.
```

Each `[[stat]]` block is one number. `accent = true` puts it in the accent color. A slide's `title` should be a sentence that states its point, not a topic.

`slides/05-losses.md`, a bar chart where the last bar appears on a click:

```
+++
layout = "bars"
eyebrow = "Where the time went"
title = "Changeovers were the biggest loss"
caption = "Hours lost per week, December"
source = "Source: line 2 downtime log"

[[bar]]
label = "Changeovers"
value = 15
unit = "hours a week"

[[bar]]
label = "Film breaks"
value = 6.5
unit = "hours a week"
color = "second"

[[bar]]
label = "Waiting on material"
value = 3
unit = "hours a week"
color = "muted"
build = 1
+++
Changeovers cost 15 hours a week, more than twice the next loss.

CLICK. Waiting on material is small, but we can fix it with SMED at the same time.
```

`build = 1` hides that bar until the first click on this slide. Every click build needs a matching `CLICK.` in the notes, at the point where you click; prepdeck counts them.

`slides/11-close.md`, the last slide:

```
+++
layout = "close"
eyebrow = "The ask"
quote = "“Give us one month on line 2.”"
small = "Dana Ruiz, line 2 review"
+++
Ask for the month. Take questions.
```

## 6. Update the glossary and check

The headline slide uses SMED, and the sample glossary has terms you no longer use. Replace the whole contents of `glossary.toml` with:

```toml
[[term]]
term = "SMED"
full = "Single-Minute Exchange of Die"
definition = "A method for cutting changeover time by moving work outside the stop."
```

Every acronym on a slide needs an entry; during the talk, hovering over it shows the full name and `G` opens the list. Now check the deck:

```bash
prepdeck check acme-talk
```

It should report `0 error(s), 0 warning(s)` and `acme-talk: 4 slides, 1 click builds, 1 glossary terms`. Each problem it finds names the file and line. Common ones: a `build` with no matching `CLICK.` in the notes, an acronym missing from the glossary, or a title too long to fit (see the [fit limits](deck-reference.md#fit)).

## 7. Look at it, and run the fit check

```bash
prepdeck serve acme-talk
```

Step through all four slides, then press `O`. The fit check steps through every slide fully built and lists any text that runs off the screen; the browser tab's title then reads **FIT OK** or **FIT FAIL** with the slide numbers. Press `P` to see your notes in the presenter view.

The automatic tests can't see layout, so this look in the browser is the only check of how the slides appear. Do it in Chrome, on the screen you'll present from if you can.

## 8. Test and pack

```bash
mkdir -p ~/Documents/decks
prepdeck pack acme-talk --to ~/Documents/decks
```

This builds the deck, runs about 40 automatic tests (every build on every slide, the keys, the glossary, the presenter view and more), zips it and copies the zip to `~/Documents/decks`. It takes a few seconds and ends with:

```
packed /Users/you/prepdeck/dist/acme-talk_2027-01-10.zip (116 KB)
SHA-256 ...  acme-talk_2027-01-10.zip
delivered /Users/you/Documents/decks/acme-talk_2027-01-10.zip (SHA-256 matches)
```

To run only the tests, use `prepdeck test acme-talk`. To skip `--to` every time, set `deliver_to = "~/Documents/decks"` in `deck.toml`.

## 9. Present it

Unzip the zip and double-click `index.html`. Press `F` for full screen and `P` for the presenter view. See [Present a deck](../README.md#present-a-deck) for every key and how to print to PDF.

## 10. Change it later, or make an audience copy

Edit the files in `~/prepdeck/decks/acme-talk/`, never the built `index.html`, and pack again.

To give the audience a copy without your speaker notes:

```bash
prepdeck share acme-talk
```

This writes `~/prepdeck/dist/acme-talk-share/`. To run the tests on it:

```bash
prepdeck test acme-talk --dir ~/prepdeck/dist/acme-talk-share
```

Then open it and check it before you send it.

## Next

- The [slide deck reference](deck-reference.md) lists all eleven layouts and every setting, with how to make charts and custom slides.
- `examples/decks/line4-review/` in this repository is a full deck that uses every layout.
