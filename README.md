# prepdeck

prepdeck makes two kinds of documents that you open in a web browser and use during a live event:

- **Prep books** for an interview or a business meeting: everything you need for the hour on one board, with maps you can put on a shared screen, a practice drill and a notepad.
- **Slide decks** for a talk: a full-screen presentation with click-by-click builds, speaker notes and a presenter view.

You (or Claude, your AI assistant) write a few short text files. prepdeck checks them, builds them into a single `index.html` page with everything inside it, tests that page, and zips it. The result opens with a double-click, works with no internet connection, needs no account and nothing installed, and can be handed to anyone as one zip file.

prepdeck is built to be driven by Claude through two **skills** (written instructions that teach Claude when and how to use prepdeck). It works just as well by hand.

**Testing prepdeck?** Start with the [tester guide](docs/testing.md). It says what to try, in what order, and how to report what you find.

## Contents

1. [What you can make](#what-you-can-make)
2. [How it works](#how-it-works)
3. [Start here](#start-here): the quickest way from nothing to your first prep book or deck
4. [What you need first](#what-you-need-first): the tools to install, explained from the beginning
5. [Install](#install): pick your path, then follow its steps
6. [Use it with Claude](#use-it-with-claude): what to ask, what to give Claude, what you get back
7. [Use what you get](#use-what-you-get): open, present and share a prep book or a deck
8. [Do it by hand](#do-it-by-hand): walkthroughs and the full file formats
9. [Update or remove](#update-or-remove)
10. [Troubleshooting](#troubleshooting)
11. [Test it and report a problem](#test-it-and-report-a-problem)
12. [Reference](#reference): commands, examples, fonts and themes
13. [Develop and release](#develop-and-release), [Limits](#limits), [License](#license)

## What you can make

| | Prep book | Slide deck |
|---|---|---|
| **For** | One interview or business meeting | One talk or presentation |
| **What it looks like** | A home board of cards grouped by purpose (today, who they are, what I say, what I keep private), plus two or three "maps": full-width pages you can screen-share | A 1920 by 1080 stage that scales to any screen, one slide at a time |
| **During the event** | Press `P` to present the maps on a shared screen with every private card out of reach. Press `N` to take a note. Press `/` to jump anywhere | Click or use a presentation clicker to advance. Press `P` for a presenter window with your notes, a timer and the next slide |
| **What you can hand to others** | A share copy with every private card, story and note removed | An audience copy with your speaker notes removed, or a PDF |

**A prep book** also has a practice drill of likely questions with your answers, a list of questions to ask them, a story bank for interviews, a one-page book view of everything, and a glossary: hover over any acronym to see it spelled out. Notes you take are saved as Markdown text files, each tagged with where you were and who was speaking.

**A slide deck** also has count-up numbers, drawn charts, a slide-out navigation panel (`N`), a black screen (`B`), a glossary (`G`), a fit check (`O`) that flags any slide whose text runs off the screen, and print to PDF with every slide fully built.

To see finished examples, look in [`examples/dist/`](examples/dist/): download the repository, then double-click any `index.html` there.

## How it works

```
  You or Claude write short text files          prepdeck turns them into one page
  ------------------------------------          ----------------------------------
  books/<name>/   a prep book's files     --->  check   finds mistakes and names the file and line
  decks/<name>/   a deck's files                build   makes dist/<name>/index.html
                                                test    clicks through the page automatically
                                                pack    zips it: dist/<name>_<date>.zip
```

There are two parts:

- **The prepdeck program** (a command-line tool, also called the CLI: you run it by typing `prepdeck` and a command in a terminal). It does the checking, building, testing and zipping. It runs on your own computer.
- **The two skills**, `prepdeck-book` and `prepdeck-deck`. Each is a single instruction file that tells Claude how to gather what it needs, write the text files and run prepdeck. Claude Code loads them automatically once they are installed.

All your books and decks live in one folder on your computer, called the **workspace** (for example `~/prepdeck`). Each book or deck has a short name, called its **slug**, such as `acme-review`. The slug names its folder and its zip.

## Start here

This is the recommended path: Claude Code on a Mac or Linux computer, with prepdeck installed as a Claude Code plugin. Allow about 20 minutes the first time. Each step links to a fuller explanation below if you need it.

1. **Install the tools:** uv, Node.js and Claude Code. If you don't have them, follow [What you need first](#what-you-need-first), then come back.
2. **Install the prepdeck program.** In a terminal:
   ```bash
   uv tool install git+https://github.com/reh3376/prepdeck
   uv tool update-shell
   ```
   Close the terminal, open a new one, and run `prepdeck --help`. It should print a list of commands.
3. **Create your workspace, install the test tool (jsdom) and tell your terminal where both are:**
   ```bash
   mkdir -p ~/prepdeck ~/tools
   cd ~/tools && npm install jsdom@26 && cd ~
   echo 'export PREPDECK_HOME="$HOME/prepdeck"' >> ~/.zshrc
   echo 'export PREPDECK_NODE_MODULES="$HOME/tools/node_modules"' >> ~/.zshrc
   ```
   These lines are for zsh, the Mac default. If `echo $SHELL` ends in `bash`, use `~/.bashrc` in place of `~/.zshrc` in the last two lines. Open a new terminal, then check that `echo $PREPDECK_HOME` and `echo $PREPDECK_NODE_MODULES` each print a folder.
4. **Install the prepdeck plugin** for Claude Code:
   ```bash
   claude plugin install prepdeck --marketplace reh3376/prepdeck
   ```
   It should end with `Successfully installed plugin: prepdeck@prepdeck`.
5. **Tell Claude Code where your workspace and jsdom are.** Follow [Step 4 of Install](#step-4-tell-claude-code-where-your-workspace-is) to add two lines to `~/.claude/settings.json`. Step 3 told your terminal; this tells Claude Code.
6. **Start Claude Code and ask.** In a new terminal, in any folder:
   ```bash
   claude
   ```
   Then type a request such as *"Build me a prep book for my interview with Acme on Thursday at 2 PM Eastern"* or *"Turn this memo into a 12-minute talk"*. Read [Use it with Claude](#use-it-with-claude) to learn what to give Claude so the result is right the first time.

## What you need first

The commands in this guide are for **macOS 13 or newer** or **Linux**. Windows has not been tested; if you use Windows, install WSL (Windows Subsystem for Linux, Microsoft's way to run Linux inside Windows) and follow the Linux steps inside it.

### A terminal

A terminal is a window where you type commands. On a Mac, press `Cmd + Space`, type `Terminal` and press Return. On Linux, it is usually called Terminal in your applications menu.

To run a command from this guide, copy it, paste it into the terminal and press Return. In the command blocks, a line or part of a line starting with `#` is a comment for you to read, not something to type. `~` means your home folder (on a Mac, `/Users/<your name>`).

Some steps change your settings for **new** terminals only. When a step says to open a new terminal, close the old one and open a new one.

### uv (runs Python programs)

prepdeck is written in Python. uv installs it and the Python it needs, without disturbing anything else on your computer. Install uv with:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

(If you use Homebrew on a Mac, `brew install uv` also works.) Open a new terminal and run `uv --version` to confirm. You do not need to install Python yourself: uv brings Python 3.12 or newer when prepdeck needs it. More detail is in [uv's installation guide](https://docs.astral.sh/uv/getting-started/installation/).

### Node.js (runs the tests)

prepdeck tests every page it builds by clicking through it automatically in jsdom, a browser simulator that runs on Node.js. You need Node.js 18 or newer. Download the installer marked **LTS** from [nodejs.org](https://nodejs.org/en/download) and run it, or with Homebrew run `brew install node`. Open a new terminal and run `node --version`; it should print `v18` or higher. Node.js includes `npm`, the tool that installs jsdom.

Without Node.js, prepdeck still checks and builds everything, but it cannot run the tests. See [Troubleshooting](#troubleshooting) for how to pack without them.

### git (only for some install paths)

git downloads code. You need it only for [Path B](#step-5b-link-the-skills-by-hand) and for development. On a Mac, run `git --version`; if git is missing, macOS offers to install the Command Line Tools, which include it. On Linux, install it with your package manager (for example `sudo apt install git`).

### Claude Code (for paths A, B and C)

Claude Code is Anthropic's AI assistant that runs in your terminal and can work with files and run programs on your computer. It needs a paid Claude plan (Pro, Max, Team or Enterprise) or an Anthropic Console account; the free plan does not include Claude Code. Install it with:

```bash
curl -fsSL https://claude.ai/install.sh | bash
```

(With Homebrew: `brew install --cask claude-code`.) Open a new terminal, run `claude --version` to confirm, then run `claude` once and follow the prompts to log in in your browser. The [Claude Code setup guide](https://code.claude.com/docs/en/setup) has more options and help.

### A web browser

Google Chrome is the browser prepdeck is checked in. Edge, Firefox and Safari should work but have not been checked.

## Install

### Pick your path

Every path except D starts with Steps 1 to 3 (the program, your workspace and the test tool). Then follow the steps for your path.

| Path | Choose it if | Steps |
|---|---|---|
| **A. Claude Code plugin** (recommended) | You use Claude Code and want prepdeck in every session, with updates by command | 1, 2, 3, 4, 5A, 6 |
| **B. Claude Code, skills linked by hand** | You want to read or change the skill files, or follow the newest changes | 1, 2, 3, 4, 5B, 6 |
| **C. Claude Code, one project only** | You want the skills inside one shared repository, so everyone who uses it gets them | 1, 2, 3, 4, 5C |
| **D. Claude apps** (claude.ai, desktop, mobile) | You don't use Claude Code | 5D (read its limits first) |
| **E. By hand, or another AI agent** | You will write the files yourself, or use an agent other than Claude | 1, 2, 3, then [Do it by hand](#do-it-by-hand) |

Use only one of A and B. If you install both, each skill appears twice.

For another AI agent (path E): anything that can run commands in a terminal can use prepdeck. Give it the two `SKILL.md` files in `skills/` as its instructions.

### Step 1. Install the prepdeck program

```bash
uv tool install git+https://github.com/reh3376/prepdeck
uv tool update-shell
```

The first command downloads prepdeck from GitHub and installs it. The second makes sure the folder uv installs programs into (`~/.local/bin`) is on your PATH, the list of folders your terminal looks in for commands. Open a new terminal and run:

```bash
prepdeck --help
```

It prints `usage: prepdeck` and a list of commands. If it says `command not found`, see [Troubleshooting](#troubleshooting).

That installs the latest version. To install a fixed release instead, add its tag, such as `@v0.1.1`, to the end of the address: `uv tool install git+https://github.com/reh3376/prepdeck@v0.1.1`. The [releases page](https://github.com/reh3376/prepdeck/releases) lists them.

### Step 2. Choose your workspace folder

The workspace is the folder that holds all your books and decks. prepdeck creates three folders inside it: `books/` and `decks/` for the files you or Claude write, and `dist/` for the finished pages and zips. Any folder works; this guide uses `~/prepdeck`.

prepdeck finds the workspace in this order: the `--root` option on a command, else the `PREPDECK_HOME` setting, else the folder your terminal is in. Setting `PREPDECK_HOME` once means you never have to think about it. Find out which shell your terminal uses:

```bash
echo $SHELL
```

If it ends in `zsh` (the Mac default), run:

```bash
mkdir -p ~/prepdeck
echo 'export PREPDECK_HOME="$HOME/prepdeck"' >> ~/.zshrc
```

If it ends in `bash`, run the same two lines with `~/.bashrc` in place of `~/.zshrc`. Open a new terminal and check with `echo $PREPDECK_HOME`, which should print the folder's full path.

### Step 3. Install the test tool (jsdom)

```bash
mkdir -p ~/tools
cd ~/tools && npm install jsdom@26 && cd ~
echo 'export PREPDECK_NODE_MODULES="$HOME/tools/node_modules"' >> ~/.zshrc
```

(Use `~/.bashrc` in the last line if your shell is bash.) This installs jsdom into `~/tools/node_modules` and tells prepdeck where it is. You can pick another folder; `PREPDECK_NODE_MODULES` must point at the `node_modules` folder inside it. Open a new terminal before using prepdeck.

### Step 4. Tell Claude Code where your workspace is

Claude Code reads settings from `~/.claude/settings.json`. Adding your two folders there means every Claude Code session can find them, however you start it.

First, find the full path of your home folder (settings need full paths; `~` does not work in this file):

```bash
echo $HOME
```

Then open the settings file in a text editor. On a Mac:

```bash
mkdir -p ~/.claude && touch ~/.claude/settings.json && open -e ~/.claude/settings.json
```

On Linux, open the same file in any text editor, for example `nano ~/.claude/settings.json`.

- **If the file is empty**, paste this, replacing `/Users/you` with your home folder path both times:
  ```json
  {
    "env": {
      "PREPDECK_HOME": "/Users/you/prepdeck",
      "PREPDECK_NODE_MODULES": "/Users/you/tools/node_modules"
    }
  }
  ```
- **If the file already has content** (installing the plugin in Step 5A adds some), add the `"env"` block as one more entry inside the outer `{ }`, with a comma after the entry before it. For example, a file that looked like `{ "enabledPlugins": { "prepdeck@prepdeck": true } }` becomes:
  ```json
  {
    "enabledPlugins": { "prepdeck@prepdeck": true },
    "env": {
      "PREPDECK_HOME": "/Users/you/prepdeck",
      "PREPDECK_NODE_MODULES": "/Users/you/tools/node_modules"
    }
  }
  ```
  If the file already has an `"env"` block, add the two lines inside it instead.

Save the file. To check that its format is still valid, run the command below. It prints nothing if the file is fine, or the line and column of the mistake:

```bash
uv run --no-project python -m json.tool ~/.claude/settings.json > /dev/null
```

### Step 5A. Install the Claude Code plugin

```bash
claude plugin install prepdeck --marketplace reh3376/prepdeck
```

This adds the prepdeck repository as a plugin marketplace (a source of plugins) and installs the plugin, which brings both skills to every Claude Code session on your computer. It ends with `Successfully installed plugin: prepdeck@prepdeck`. Run `claude plugin list` to see it listed as enabled.

The plugin's skills can also be started directly by name inside Claude Code: `/prepdeck:prepdeck-book` and `/prepdeck:prepdeck-deck`.

### Step 5B. Link the skills by hand

```bash
git clone https://github.com/reh3376/prepdeck ~/src/prepdeck
mkdir -p ~/.claude/skills
ln -s ~/src/prepdeck/skills/prepdeck-book ~/.claude/skills/prepdeck-book
ln -s ~/src/prepdeck/skills/prepdeck-deck ~/.claude/skills/prepdeck-deck
```

This downloads the repository to `~/src/prepdeck` and links the two skill folders into `~/.claude/skills/`, where Claude Code looks for your personal skills in every session. Because they are links, `git -C ~/src/prepdeck pull` updates them. If you would rather not keep the download, use `cp -R` in place of `ln -s`, and copy them again after each update. Skills added this way are started directly as `/prepdeck-book` and `/prepdeck-deck`.

### Step 5C. Add the skills to one project

Copy the two folders from `skills/` in this repository into that project's `.claude/skills/` folder and commit them. Everyone who opens that project in Claude Code gets the skills. Each person still needs Steps 1 to 4 on their own computer, because the skills run the prepdeck program.

### Step 5D. Claude in the apps (claude.ai, desktop and mobile)

You can upload each skill to your Claude account:

1. Download this repository (on GitHub, **Code**, then **Download ZIP**) and unzip it.
2. In a terminal, in the unzipped folder: `cd skills && zip -r prepdeck-book.zip prepdeck-book && zip -r prepdeck-deck.zip prepdeck-deck`
3. In Claude, open **Settings**, find the **Skills** section, and upload each zip.

Limits, read before you rely on this path: in the apps, Claude works in its own temporary workspace in the cloud, not on your computer. It can only build the page if that workspace can install prepdeck from GitHub; where it can't, Claude can still write the text files for you to build on your own computer (Steps 1 to 3, then `prepdeck pack <name>`). Ask Claude to give you the finished zip as a download. This path has not been tested end to end.

### Step 6. Check it works

Open a new terminal in a folder that has nothing to do with prepdeck and start Claude Code:

```bash
cd /tmp && claude
```

Ask: *"Which skills do you have for prep books and slide decks?"* Claude should name `prepdeck-book` and `prepdeck-deck`. Claude Code reads skills when a session starts, so restart any session that was already open.

### Optional: let Claude run prepdeck without asking each time

Claude Code asks your permission before it runs a command. To let it run prepdeck commands without asking, add a `"permissions"` entry to `~/.claude/settings.json`, merged in the same way as Step 4:

```json
"permissions": {
  "allow": ["Bash(prepdeck:*)"]
}
```

Claude still asks before anything else, such as installing software.

## Use it with Claude

### How to ask

Ask in plain words. Claude picks the right skill from what you say. For example:

- *"Build me a prep book for my interview with Harbor Valley on Thursday at 10 AM Central. The job posting and my resume are in ~/Documents/harbor."*
- *"I have a call with Northwind about a pilot next Tuesday. Make a prep book with a map I can share."*
- *"Turn ~/Documents/q3-review.docx into a 15-minute talk for the plant leadership team."*
- *"Update my acme-review prep book: the meeting moved to Friday and Dana is joining."*

To start a skill directly, type `/prepdeck:prepdeck-book` or `/prepdeck:prepdeck-deck` (plugin, Path A) or `/prepdeck-book` or `/prepdeck-deck` (Paths B and C), followed by your request.

### What to give Claude for a prep book

The more of this you give, the less Claude has to guess or ask. Required items are marked.

| Give Claude | Why | Example |
|---|---|---|
| **The event** (required): date, start and end time with time zone, how it happens, who attends | The book's header, the run of show and the notepad's speaker tags | "Thursday Dec 10, 2 to 3 PM Eastern, Teams, with Dana Ruiz and Sam Okafor" |
| **What you want out of it** (required) | The cockpit card (the one card you could run the meeting from) is built around it | "Get to a paid pilot on one line" |
| **What you must not say** (required, even if "nothing") | Goes on private cards that never appear on a shared screen | "Pricing, the other client, that I'm also talking to their competitor" |
| **What it's about**: the job posting, agenda, proposal or invite | Sets the board's columns, maps and drill questions | The posting as a PDF, or pasted text |
| **About them**: the company, the people, anything from your mail | "Who they are" cards, with sources cited | Their website address, a forwarded email thread |
| **About you**: resume, stories, results with their numbers, earlier prep | Your stories, answers and "What I say" cards | "My resume is in ~/Documents/resume.pdf" |
| **What to put on screen**, if anything | The two or three maps you'll present | "A one-page view of our approach" |
| **Where to put the finished zip** | So you find it without digging | "~/Documents/prepbooks" |

### What to give Claude for a slide deck

| Give Claude | Why | Example |
|---|---|---|
| **The material** (required): the paper, memo, report or notes the talk is based on | Every slide comes from it, with sources on the slides | A Word file, a PDF, or pasted text |
| **Length** (required) | About one slide per minute | "15 minutes, then 5 of questions" |
| **The audience** (required) | Sets the level of detail and what needs explaining | "Plant leadership, not engineers" |
| **The one point the room should leave with** (required) | Shapes the order of slides and the closing slide | "Changeovers are the biggest loss and the cheapest to fix" |
| **The event, presenters and date** | The cover slide | "Lakeshore quarterly review, Dana Ruiz, December 2026" |
| **Anything you must not say** | Kept off the slides and out of the notes | "No customer names" |
| **A look**, if you have a preference | Two built-in color themes, `oak` (amber on dark) and `slate` (teal on slate) | "Use slate" |
| **Where to put the finished zip** | So you find it | "~/Documents/decks" |

### How to give Claude your files

In Claude Code, Claude can read files on your computer. Put your material in a folder and tell Claude the path, such as `~/Documents/harbor`, or drag a file into the terminal window to paste its path. You can also paste text straight into the chat. In the Claude apps, attach the files to your message.

### What Claude will ask you

Claude reads what you give it first and asks only about what that doesn't settle. Expect:

- What you want out of the meeting (or the one point of the talk), and anything you must not say, if you haven't said.
- Where your workspace is, if `PREPDECK_HOME` isn't set.
- Permission before installing anything on your computer (prepdeck or jsdom) if they are missing.
- Claude Code's own permission prompts before it runs a command. Allow the `prepdeck` commands (or see [the optional setting](#optional-let-claude-run-prepdeck-without-asking-each-time)).

### What Claude does

1. **Gathers** what you gave it and what it can reach: your files, the web pages you named, and, if you have connected them, your calendar and mail. It notes where each fact came from, because the book cites its sources.
2. **Plans** the board (columns, cards, maps) or the arc of the talk (one line per slide, each slide's title stating its point).
3. **Writes the text files** in your workspace, under `books/<name>/` or `decks/<name>/`.
4. **Checks** them with `prepdeck check` and fixes every error.
5. **Tests** the built page with `prepdeck test`: about 250 automatic checks for a prep book (about a minute) and 42 for a deck (a few seconds).
6. **Packs** it with `prepdeck pack`, which builds, tests, zips and copies the zip to the folder you named.
7. **Reports** back (next section).

You never need to touch the files Claude writes, but you can: they are plain text, and [Do it by hand](#do-it-by-hand) explains them.

### What you get back

Claude tells you:

- **Where the zip is**: `<workspace>/dist/<name>_<date>.zip`, for example `~/prepdeck/dist/acme-review_2026-12-09.zip`. If you named a folder, a copy of the zip is there too, and for a prep book, an unzipped copy ready to open.
- **Its SHA-256**: a fingerprint of the zip. If you send the zip to someone, they can check it arrived unchanged with `shasum -a 256 <file>` (Mac) or `sha256sum <file>` (Linux).
- **How to open it** (see [Use what you get](#use-what-you-get)).
- **What's inside**: the maps, or the slides in order.
- **The test result**, and **what was not checked**: the tests cannot see how the page looks, so Claude tells you what to look at yourself in Chrome. For a deck, press `O` to run the fit check.
- **Any fact it could not confirm.** Read these before the event.

### Changing it later

Ask Claude for changes in plain words: *"Add a card about their new plant"*, *"Make slide 4 shorter"*. Claude edits the text files and packs again. Each build gets a new stamp (the date plus a counter, such as `2026-12-09.3`) so you can tell versions apart. Never edit a built `index.html` directly: the next build replaces it. Notes you took in a delivered prep book are kept when it is packed again.

### Tips for good results

- Give real material: your actual stories, numbers and their sources. Claude cites sources and should not invent facts about you or them; tell it if anything looks wrong.
- Say what is private. Anything about your strategy, pay, other options or what to hold back goes on private cards that present mode never shows.
- Look at the result in Chrome before the event. Click through every map or slide once.
- Ask for a share copy or an audience copy only when you mean to send it, and open it before it goes anywhere.

## Use what you get

### Open a prep book

Unzip the zip anywhere (double-click it on a Mac). Inside the folder:

- **Option A: double-click `index.html`.** It opens in your browser. In Chrome or Edge, press `N` to open the notepad and choose **Connect notes folder** once: pick the `notes` folder next to `index.html`, then **Allow on every visit**. Your notes are then saved as files there. In other browsers, notes are kept in the browser; use **Download all (.md)** to take them with you.
- **Option B: run its small local server**, which saves notes straight into `notes/` with no prompts. In a terminal, in that folder: `uv run serve.py` (or `python3 serve.py`). It opens the book at an address like `http://127.0.0.1:4611/index.html`; only your computer can reach it. Press `Ctrl+C` in the terminal to stop it.

Every prep book folder also has a `README.md` that explains the book.

| Key | Does |
|---|---|
| `/` | Search: jump to any card, map, part or page |
| `N` | Open the notepad over whatever is on screen. Select text first to quote it in the note |
| `P` | Present mode: only the maps, full width, with private cards and pages refused. `P` again to stop |
| `Esc` | Close the notepad, else the open card. On the Glossary page, jump back to where you were |
| `←` `→` | Previous or next card while one is open; previous or next question in the drill |
| `Space` | In the drill, show or hide your answer |

Cards with an amber left edge are private. To screen-share, share the browser window, then press `P`.

### Present a deck

Unzip it and double-click `index.html`. Chrome is recommended. Press `F` for full screen.

| Key | Does |
|---|---|
| Right arrow, `Space`, `Page Down` or click | Next build or next slide (most clickers send `Page Down`) |
| Left arrow, `Page Up` or right-click | Back |
| `P` | Presenter view in a second window: notes, timer, build count, next slide. Allow pop-ups if your browser blocks it |
| `F` | Full screen |
| `B` | Black screen; press again to return |
| `G` | Glossary; `Esc`, `G` or the Back button returns to the same slide |
| `N`, or move to the left edge | Navigation panel |
| `Home`, `End` | First and last slide |
| `O` | Fit check: steps through every slide and lists any text that runs off the screen. The tab title then reads FIT OK or FIT FAIL |
| `?` or `H` | Keyboard help |

Add `#12` to the end of the address to open slide 12. To make a PDF in Chrome: Print, Destination **Save as PDF**, Margins **None**, **Background graphics** on.

Before you present: open the deck on the computer you will present from, press `O`, and step through every slide once.

### Share with others

- **Prep book:** `prepdeck share <name>` (or ask Claude for a share copy) writes `dist/<name>-share/` with every private card, story, private note, drill, question list and notepad removed. It keeps the maps, the glossary and any card marked for sharing. It refuses to finish if anything private is left.
- **Deck:** `prepdeck share <name>` writes `dist/<name>-share/`, an audience copy with your speaker notes removed. A PDF is another option.

Sending either is always your decision. Open it first and check it.

## Do it by hand

You can make books and decks without Claude, or read what Claude made. Start with a walkthrough; each takes about 20 minutes and leaves you with a finished zip.

- **[Your first prep book](docs/first-book.md)**: from an empty workspace to a packed prep book.
- **[Your first slide deck](docs/first-deck.md)**: from an empty workspace to a packed deck.

Then use the full references:

- **[Prep book reference](docs/book-reference.md)**: every file, setting and formatting option, how to lay out the board for interviews and business meetings, the checks, and the note files.
- **[Slide deck reference](docs/deck-reference.md)**: every setting, all eleven slide layouts, click builds, charts, custom slides, fit limits and the checks.

The quickest format reference is a new starter: `prepdeck new <name>` (book) or `prepdeck new <name> --deck` (deck) writes commented starter files that build with no edits.

## Update or remove

| Installed with | Update | Remove |
|---|---|---|
| The program (every path) | `uv tool upgrade prepdeck` | `uv tool uninstall prepdeck` |
| Path A, plugin | `claude plugin marketplace update prepdeck` then `claude plugin update prepdeck@prepdeck` | `claude plugin uninstall prepdeck@prepdeck` |
| Path B, linked | `git -C ~/src/prepdeck pull` | `rm ~/.claude/skills/prepdeck-book ~/.claude/skills/prepdeck-deck` |
| Path C, one project | Copy the skill folders again | Delete them from the project's `.claude/skills/` |

Restart Claude Code after an update. Updating or removing never touches your workspace (`~/prepdeck`); delete it yourself if you want your books and decks gone.

## Troubleshooting

| What you see | What it means | What to do |
|---|---|---|
| `prepdeck: command not found` | uv's program folder isn't on your PATH | Run `uv tool update-shell`, then open a new terminal |
| `uv: command not found` | uv isn't installed, or the terminal was open before you installed it | Open a new terminal; if it persists, install uv again ([What you need first](#uv-runs-python-programs)) |
| `jsdom not found: npm install jsdom@26, then --node-modules <dir>/node_modules or PREPDECK_NODE_MODULES` | The test tool is missing or prepdeck can't find it | Do [Step 3](#step-3-install-the-test-tool-jsdom) and open a new terminal; check `echo $PREPDECK_NODE_MODULES` |
| `node is not installed; install Node.js 18 or newer` | Node.js is missing | Install Node.js ([What you need first](#nodejs-runs-the-tests)). To pack without testing, add `--no-test`, then look at the result in a browser yourself |
| `no book.toml for <name> (create one with prepdeck new <name>)` | prepdeck is looking in the wrong workspace, or the name is misspelled | Check `echo $PREPDECK_HOME`, or put `--root ~/prepdeck` right after `prepdeck` |
| `new: slug must be 3 to 40 characters of a-z, 0-9 and -` | Names can only use lowercase letters, digits and hyphens | Use a name such as `acme-review` |
| `new: <name> already exists under books/ or decks/` | That name is taken in your workspace | Pick another name, or work on the existing one |
| `check` lists errors | A text file has a mistake | Each line names the file and line number and says what's wrong. Fix them and run `check` again |
| A warning that an acronym is missing from the glossary | A capitalized word looks like an acronym but has no glossary entry | Add it to `glossary.toml`, or, if it isn't an acronym, to `glossary_ignore` in the `[lint]` settings |
| Claude doesn't use the skill | The session started before the skill was installed, or it isn't installed | Restart Claude Code. Run `claude plugin list` (Path A) or `ls ~/.claude/skills` (Path B). Start the skill directly with `/prepdeck:prepdeck-book` or `/prepdeck-book` |
| Each skill appears twice | Both Path A and Path B are installed | Remove one of them ([Update or remove](#update-or-remove)) |
| The presenter view (`P`) doesn't open | The browser blocked the pop-up | Allow pop-ups for that page |
| Notes don't save to the `notes` folder | The book was opened from disk without connecting the folder | Use **Connect notes folder** in Chrome or Edge, or open the book with `serve.py` |
| Slide text runs off the screen | The slide has too much text | Press `O` to find it, then shorten or split the slide |
| `serve.py` prints a port other than 4611 | Another program is using port 4611 | Nothing to fix: use the address it prints |

If your problem isn't here, report it: see [Test it and report a problem](#test-it-and-report-a-problem).

## Test it and report a problem

prepdeck is new, and reports from people trying it on their own computers are the fastest way to find what needs fixing. [docs/testing.md](docs/testing.md) says what to try, what to look for and what to include in a report. Reports go in [GitHub issues](https://github.com/reh3376/prepdeck/issues/new/choose), which have forms for install problems, bugs and tester feedback.

Issues are public. Never attach your own prep books or decks, or paste their text: show the problem with a fictional example instead.

## Reference

### Commands

Every command except `selftest` takes the book's or deck's name (slug). Put `--root <folder>` right after `prepdeck` to use a workspace other than `PREPDECK_HOME`. `prepdeck <command> --help` lists every option.

| Command | Does |
|---|---|
| `prepdeck new <name>` | Create a new prep book in `books/<name>/`. Add `--deck` for a slide deck in `decks/<name>/` |
| `prepdeck check <name>` | Check the text files and name the file and line of every problem |
| `prepdeck build <name>` | Check, then build `dist/<name>/index.html` |
| `prepdeck serve <name>` | Build, then open it in your browser (`--no-browser` only prints the address; `--port` picks the port) |
| `prepdeck test <name>` | Build, then run the automatic tests (`--dir <folder>` tests a built folder instead) |
| `prepdeck pack <name>` | Build, test, zip as `dist/<name>_<date>.zip` and print its SHA-256. `--to <folder>` copies it there; `--no-test` skips the tests |
| `prepdeck share <name>` | Write `dist/<name>-share/`: private material removed (books) or speaker notes removed (decks) |
| `prepdeck selftest` | Test prepdeck itself, using its built-in fictional samples. Useful in a problem report |
| `prepdeck --version` | Print the installed version |

### Examples

The [`examples/`](examples/) folder is a workspace of fictional samples (made-up companies and people):

| Name | What it shows |
|---|---|
| `books/northwind-forge` | A business meeting: three maps to present, objections, a 12-card drill |
| `books/harbor-valley-interview` | An interview: run of show, story bank, two maps, drills |
| `books/demo` | The starter a new book begins from |
| `decks/line4-review` | A deck that uses every layout, including an interactive slide |

The built pages are in [`examples/dist/`](examples/dist/). To build one yourself from a downloaded copy of this repository, run this in the repository folder: `prepdeck --root examples serve line4-review`.

### Fonts and themes

Books and decks use the IBM Plex Sans and Mono fonts, which are included (SIL Open Font License, see `src/prepdeck/template/OFL.txt`). A deck can use other fonts: point `[fonts]` in `deck.toml` at a `fonts.css` file whose fonts are embedded as data (no web links) and at the fonts' license file. Decks have two color themes, `oak` and `slate`, and any color can be changed; see the [deck reference](docs/deck-reference.md#decktoml). A `template/` folder in your workspace replaces the built-in page engine, for people who want to change how pages work.

## Develop and release

```bash
git clone https://github.com/reh3376/prepdeck && cd prepdeck
uv sync
uv run ruff check && uv run ruff format --check
uv run pytest                                   # checker fixtures, determinism, every example builds
uv run prepdeck --root examples test line4-review --node-modules ~/tools/node_modules
```

The page engines are plain HTML, CSS and JavaScript in `src/prepdeck/template/`. The builder is a Python program whose only dependency is `markdown-it-py`. CI runs all of the above, plus the jsdom tests on every example, on each pull request. A second job, `macos`, follows the Start here steps on a Mac the way a new user would: it installs the program, makes a workspace, builds, tests and delivers a first book and deck, opens a book with `serve.py` on the Python that macOS ships, and installs the Claude Code plugin from the pull request's own files. It cannot sign in to Claude or look at pages in a browser. `main` is protected: changes land through pull requests that pass CI.

The skill files (`skills/*/SKILL.md`) and the references in `docs/` describe the same file formats, one for Claude and one for people. When a format changes, update both.

[CONTRIBUTING.md](CONTRIBUTING.md) says what a pull request should hold. A release is a pull request that raises the version; when it merges, GitHub tags and publishes the release automatically. See [docs/releasing.md](docs/releasing.md).

## Limits

- The automatic tests run in jsdom, which has no layout engine, so they cannot see how a page looks (text running off the edge, tooltips, narrow screens, contrast). Look at the page in a real browser; for decks, the fit check (`O`) finds text that runs off the screen.
- Chrome is the browser prepdeck is checked in. Edge, Firefox and Safari should work but have not been checked.
- Windows has not been tested.
- `test --browser` can run the same tests in Chromium through Playwright when it is installed; that path has not yet been run in CI.

## License

prepdeck is licensed under the [Apache License 2.0](LICENSE); see [NOTICE](NOTICE). The bundled IBM Plex fonts are under the SIL Open Font License 1.1 (`src/prepdeck/template/OFL.txt`).
