# Your first prep book, by hand

This walkthrough takes you from an empty workspace to a finished, tested, zipped prep book. It takes about 20 minutes. You will make a small book for a made-up first call with a company called Acme, then you can change it into a book for your own meeting.

If you use Claude, you don't need to do this: Claude does every step for you (see [Use it with Claude](../README.md#use-it-with-claude)). It is still the best way to understand what Claude makes and how to change it yourself.

**Before you start**, finish Steps 1 to 3 of [Install](../README.md#install). Check with:

```bash
prepdeck --help                 # prints a list of commands
echo $PREPDECK_HOME             # prints your workspace folder, such as /Users/you/prepdeck
echo $PREPDECK_NODE_MODULES     # prints the jsdom folder, such as /Users/you/tools/node_modules
```

You also need a plain-text editor. [Visual Studio Code](https://code.visualstudio.com) is free and works well; any editor that saves plain text is fine. Word processors such as Word or Pages are not, because they change quote marks and add formatting.

## 1. Create the book

```bash
prepdeck new acme-intro
```

prepdeck prints:

```
created /Users/you/prepdeck/books/acme-intro (storage key `acme-intro`)
next: prepdeck check acme-intro  ·  build acme-intro  ·  serve acme-intro
```

`acme-intro` is the book's name (its slug). Names use lowercase letters, digits and hyphens, 3 to 40 characters. prepdeck made this folder of starter files, which already build into a working book:

```
~/prepdeck/books/acme-intro/
  book.toml                     the book's settings: title, the event, the board's columns
  content/
    sections/01-agenda.md       a card on the home board (one file per card)
    sections/02-pitch.md
    sections/03-hold.md         a private card
    sections/04-background.md   a card in the Reference area
    maps/plan.toml              a map: a page you can screen-share
    parts/plan-why.md           the parts that open from the map
    parts/plan-what.md
    parts/plan-how.md
    parts/plan-scope.md
    parts/sources.md            every source, linked from each map
    drill.toml                  practice questions and your answers
    ask.toml                    questions to ask them
    glossary.toml               acronyms and terms, spelled out on hover
```

`.toml` files hold settings, written as `name = "value"` lines. `.md` files are Markdown: plain text where `**bold**` makes bold text and a line starting with `- ` makes a bullet. Each card or part file starts with a short settings block between two `+++` lines, then its text.

## 2. Look at the starter book

```bash
prepdeck serve acme-intro
```

This builds the book and opens it in your browser. Try:

- The **home board**: cards in columns (Today, What I say, What I guard) and a Reference area. Click a card to open it; `Esc` closes it.
- The **Plan** card at the top under Present: it opens the map. Click a part on the map.
- Press `P`: present mode. Only the maps show, full width. Press `P` again to leave.
- Press `N`: the notepad. Type a line, then press `Esc`.
- Press `/` and type `hold` to search.

The "What I hold back" card has an amber left edge: it is private, and present mode never shows it.

Go back to the terminal and press `Ctrl+C` to stop the local server.

## 3. Set the meeting details

Open `~/prepdeck/books/acme-intro/book.toml` in your editor. Near the top, change the `brand` and `title` lines so they read (the other `title` lines further down belong to the columns; leave those alone):

```toml
brand = "Acme"                      # short name: sidebar, present mode
title = "Acme · first call"         # home page heading
```

Then replace the `[event]` block (from `[event]` down to the `line = ...` line) with:

```toml
[event]
date = 2027-01-14
start = "10:00"                # 24-hour local time
end = "10:45"
tz = "America/Chicago"         # your time zone's IANA name; US zones show as ET, CT, MT, PT
medium = "Zoom"
attendees = ["Dana Ruiz", "Sam Okafor"]
line = "Everything for the first call with Acme: the plan to present, what I hold back, practice and a notepad."
```

Leave everything else in the file as it is. A few things to know:

- `date` has no quote marks; the times do. Times are 24-hour, so 2 PM is `"14:00"`.
- `tz` is the time zone's full name from the [list of IANA time zones](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones), such as `America/New_York`, `America/Chicago`, `America/Denver`, `America/Los_Angeles` or `Europe/London`.
- `attendees` become the notepad's speaker tags, followed by Me and Other.
- `key` must be different for every book you make; prepdeck sets it from the name, so leave it alone.

Save the file and check it:

```bash
prepdeck check acme-intro
```

It should report `0 error(s), 0 warning(s)`, followed by a one-line count of what the book holds. If it reports an error, the line names the file and the line number; compare that line with the example above.

## 4. Add a cockpit card

The cockpit card is the one card you could run the whole meeting from. Create a new file `~/prepdeck/books/acme-intro/content/sections/00-cockpit.md` with this text:

```markdown
+++
id = "s-cockpit"
column = "today"
title = "Cockpit card"
summary = "Who they are, my goal, the one sentence"
order = 5
+++
**Who they are.** Acme makes packaging film at two plants and is replacing its MES next year.

**My goal.** Agree a two-week look at one line, with a named owner on their side.

::: say
"I'd like to understand how your lines run today before I suggest anything."
:::

**Leave them with:** a clear next step, a date, and one name.
```

What each setting does:

| Setting | Means |
|---|---|
| `id` | The card's unique id. Card ids start with `s-` and use letters, digits and hyphens |
| `column` | Which column it sits in: one of the column ids in `book.toml` (`today`, `say`, `guard` here), or `ref` for the Reference area |
| `title` | The card's heading |
| `summary` | The one line shown on the board |
| `order` | Its position in the column: lower numbers come first. The agenda card is `10`, so `5` puts this one above it |

The `::: say` and `:::` lines wrap a sentence you say out loud; the book shows it in a blue box. A `::: guard` box (amber) holds what you keep back. The file name is only for you; the `order` setting decides the position.

## 5. Check, and fix the warning

```bash
prepdeck check acme-intro
```

This time it warns about `MES`: the card uses an acronym that isn't in the glossary.

```
warning BLD-C12  books/acme-intro/content/sections/00-cockpit.md:8: `MES` in a section looks like an acronym but is not in content/glossary.toml (add it, or list it in [lint].glossary_ignore)
0 error(s), 1 warning(s)
```

A warning doesn't stop the build, but read every one: each names the file and line, and most mean something is missing.

The book spells out every acronym when you hover over it, so each one needs a glossary entry. Open `content/glossary.toml` and add this at the end:

```toml
[[term]]
term = "MES"
full = "Manufacturing Execution System"
definition = "The software that tracks and directs work on the factory floor."
```

Run `prepdeck check acme-intro` again. It should report `0 error(s), 0 warning(s)`. (If a capitalized word is not an acronym, add it to `glossary_ignore` in `book.toml` instead; see the [reference](book-reference.md#booktoml).)

## 6. Change what goes on screen

Maps and their parts are what you screen-share, so they never hold anything private. Open `content/parts/plan-why.md` and replace the paragraph under the `+++` lines with your own text, for example:

```markdown
Changeovers on line 2 take about 90 minutes, and nobody records why. A two-week look would show where the time goes before anyone spends money.
```

Keep the `::: q` block at the end: it is a question for the room, and it shows on the map as "For discussion".

Run `prepdeck serve acme-intro` again to see your changes: the cockpit card at the top of Today, the new event line under the heading, and `MES` underlined with a dotted line (hover over it). Press `Ctrl+C` in the terminal when you're done.

## 7. Test it

```bash
prepdeck test acme-intro
```

This builds the book and clicks through it automatically, twice: once opened from disk and once through its local server. It takes about a minute and prints a line for each group of tests. The last line should be:

```
13 passed, 0 failed
```

A few lines above it, `PASS smoke served: 253 passed, 0 failed, exit 0` reports the page tests. If something fails, the line says what; [Troubleshooting](../README.md#troubleshooting) covers the common causes.

## 8. Pack it

```bash
mkdir -p ~/Documents/prepbooks
prepdeck pack acme-intro --to ~/Documents/prepbooks
```

This builds, tests and zips the book, then copies it to the folder you named. The last lines read:

```
packed /Users/you/prepdeck/dist/acme-intro_2027-01-10.zip (137 KB)
SHA-256 0224517b...  acme-intro_2027-01-10.zip
delivered /Users/you/Documents/prepbooks/acme-intro_2027-01-10.zip (SHA-256 matches) and refreshed /Users/you/Documents/prepbooks/acme-intro (notes there were kept)
```

The date in the name is the day you packed it. `~/Documents/prepbooks` now holds the zip, to keep or send, and an unzipped `acme-intro` folder, ready to use. To skip `--to` every time, add `deliver_to = "~/Documents/prepbooks"` near the top of `book.toml`.

## 9. Use it

Open `~/Documents/prepbooks/acme-intro/index.html` by double-clicking it. Or, to have notes saved straight into its `notes` folder, run its local server:

```bash
cd ~/Documents/prepbooks/acme-intro && uv run serve.py
```

See [Open a prep book](../README.md#open-a-prep-book) for the keys and how notes are saved.

## 10. Change it later

Edit the files in `~/prepdeck/books/acme-intro/`, never the built `index.html`. Then run `prepdeck pack acme-intro --to ~/Documents/prepbooks` again. Notes you took in the delivered folder are kept, and every new note records which build it was written in.

## 11. Make a copy to share (optional)

```bash
prepdeck share acme-intro
```

This writes `~/prepdeck/dist/acme-intro-share/` with the maps and glossary only: every private card, the drill, your question list and the notepad are removed. To include a card, add `share = true` to its settings (never on a private card). Open the copy and check it before you send it.

## Next

- Make the book your own: change the columns in `book.toml`, write a card per thing you need in the hour, and plan two or three maps. The [prep book reference](book-reference.md) lists every setting and suggests a board for interviews and for business meetings.
- The `examples/books/` folder in this repository has two full books to copy from.
