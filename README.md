# prepdeck

prepdeck turns short text files into two kinds of offline documents you present from: **prep books** for an interview or business meeting, and **slide decks** for a talk. Each one builds into a single `index.html` with its fonts inside it, so it opens by double-clicking, works with no network, no install and no account, and can be zipped and handed to anyone.

It is built to be driven by an AI agent through a skill (Claude Code, Claude in the apps, or any agent that can run shell commands), and it works just as well by hand. The engine lives once in this repository and is tested; the skills are short instructions that tell the agent when to use it and how to write the sources. Every build is checked the same way, so the agent never hand-writes hundreds of kilobytes of HTML and nothing goes out unchecked.

## What you get

**A prep book** is a browser board for one event:

- A home page of cards grouped by purpose (today, who they are, what I say, what I guard), with a cockpit card first.
- Maps you can put on a shared screen in present mode (`P`), with every private card out of reach.
- A notepad (`N`) that tags each note with where you were and what you had selected, and saves it as a Markdown file.
- A practice drill, a list of questions to ask, an interview story bank, jump-to search (`/`) and a one-page book view.
- A glossary: hover any acronym to see it spelled out, or open the full list and jump back.
- A share copy with every private card, story and note removed.

**A slide deck** is a 1920x1080 stage scaled to the window:

- Click-paced builds, count-up numbers and drawn SVG charts.
- A presenter window (`P`) with speaker notes, a timer and the next slide.
- A slide-out navigation panel (`N`), black screen (`B`), glossary (`G`), and `#12` addresses for any slide.
- A fit check (`O`, or `#fit` in the address) that flags any slide whose text runs off the screen.
- Print to PDF with every slide fully built, and an audience copy with the speaker notes removed.
- Custom interactive slides through an `html` layout with a small hook script.

## How it works

You write sources, prepdeck does the rest:

```
books/<slug>/        prep book: book.toml, then Markdown cards, map parts, stories, drill, glossary
decks/<slug>/        slide deck: deck.toml, glossary.toml, one Markdown file per slide
        |
        |  prepdeck check   validates every source file and names the file and line of each problem
        |  prepdeck build   compiles to dist/<slug>/index.html with fonts as data URIs
        |  prepdeck test    runs the behaviour checks in jsdom (about 250 for a book, 42 for a deck)
        |  prepdeck pack    builds, tests, zips with today's date and prints the SHA-256
        v
dist/<slug>_<YYYY-MM-DD>.zip
```

The page engines are plain HTML, CSS and JavaScript in `src/prepdeck/template/`. The builder is a Python CLI that depends only on `markdown-it-py`. A prep book also ships a small optional `serve.py` (standard library only, listens on 127.0.0.1) so notes land on disk.

## Install the CLI

prepdeck needs [uv](https://docs.astral.sh/uv/) (which brings Python 3.12 or newer).

```bash
uv tool install git+https://github.com/reh3376/prepdeck
prepdeck --help
```

To run it once without installing: `uvx --from git+https://github.com/reh3376/prepdeck prepdeck --help`. To update later: `uv tool upgrade prepdeck`.

The tests that drive the page need Node.js 18 or newer and jsdom, installed once in a folder you choose:

```bash
mkdir -p ~/tools && cd ~/tools && npm install jsdom@26
export PREPDECK_NODE_MODULES=~/tools/node_modules     # add to your shell profile
```

## Pick a workspace

prepdeck works in a workspace folder that holds `books/`, `decks/` and `dist/`. It uses `--root`, else `$PREPDECK_HOME`, else the current folder.

```bash
mkdir -p ~/prepdeck && export PREPDECK_HOME=~/prepdeck   # add to your shell profile
prepdeck new acme-review                # a prep book that builds as is
prepdeck new q3-talk --deck             # a deck with one example of every layout
prepdeck serve acme-review              # build it and open it in your browser
```

The scaffolds are commented and build with no edits; they are the quickest format reference.

## Add it to your agent as a skill

The two skills live in `skills/`:

- `skills/prepdeck-book/`: meeting and interview prep books.
- `skills/prepdeck-deck/`: presentations.

Each is one `SKILL.md`. They call the `prepdeck` CLI, so install the CLI first (above). Then add the skills to the agent you use.

**Claude Code, as a plugin (quickest).** One command adds both skills to every Claude Code session on your computer (next section).

**Claude Code, in every repository, by hand.** Link the skill folders into `~/.claude/skills` yourself (see Install globally for Claude Code). Use this or the plugin, not both, or each skill shows up twice.

**Claude Code, for one repository.** Copy the same folders into that repository's `.claude/skills/` and commit them, so everyone who clones it gets them.

**Claude in the apps (claude.ai, desktop, mobile).** Zip each skill folder (`cd skills && zip -r prepdeck-book.zip prepdeck-book`) and upload the zip in the Skills section of your Claude settings. The skill is then available in your Claude sessions. In the apps the agent needs a shell that can reach GitHub to run `prepdeck`; where it has none, it can still write the sources for you to build on your own computer.

**Any other agent.** Anything that can run shell commands can use prepdeck: install the CLI, point the agent at the `SKILL.md` files as instructions, and set `PREPDECK_HOME`.

Then ask for what you want in plain words, for example "build me a prep book for Thursday's call with Acme" or "turn this memo into a 12-minute deck".

## Install as a Claude Code plugin

The repository is also a Claude Code plugin marketplace, so one command installs both skills for every Claude Code session on your computer, in any repository or none. Inside Claude Code (version 2.1.275 or later):

```
/plugin install prepdeck --marketplace reh3376/prepdeck
```

On an older Claude Code, or from a terminal:

```bash
claude plugin marketplace add reh3376/prepdeck
claude plugin install prepdeck@prepdeck
```

The plugin brings the skills; the `prepdeck` CLI they call is installed once with uv, as in steps 1 and 2 of the next section (the CLI, the workspace and jsdom). Skip step 3 there, since the plugin replaces it. Plugin skills carry the plugin's name, so you can also call them directly as `/prepdeck:prepdeck-book` and `/prepdeck:prepdeck-deck`.

Update with `claude plugin marketplace update prepdeck` and then `claude plugin update prepdeck@prepdeck`, plus `uv tool upgrade prepdeck` for the CLI. Remove with `claude plugin uninstall prepdeck@prepdeck`.

## Install globally for Claude Code

This makes prepdeck available to Claude in every Claude Code session on your computer, in any repository or none. Skills in `~/.claude/skills/` are personal skills: Claude Code loads them in every session, alongside any skills a project brings. Four steps, about five minutes. The commands are for macOS or Linux with [uv](https://docs.astral.sh/uv/), Node.js 18+ and git installed.

**1. Install the CLI** so `prepdeck` is on your PATH everywhere:

```bash
uv tool install git+https://github.com/reh3376/prepdeck
uv tool update-shell        # adds uv's tool folder (~/.local/bin) to your PATH, if it isn't already
```

Open a new terminal and run `prepdeck --help` to confirm.

**2. Choose a workspace and install jsdom.** prepdeck keeps every book and deck in one workspace folder, and needs jsdom for its tests:

```bash
mkdir -p ~/prepdeck ~/tools
cd ~/tools && npm install jsdom@26
```

Tell every Claude Code session where they are by adding an `env` block to `~/.claude/settings.json` (use full paths, and merge it into the file if it already exists):

```json
{
  "env": {
    "PREPDECK_HOME": "/Users/you/prepdeck",
    "PREPDECK_NODE_MODULES": "/Users/you/tools/node_modules"
  }
}
```

To use prepdeck yourself in a terminal too, add the same two variables to `~/.zshrc` (or `~/.bashrc`): `export PREPDECK_HOME=~/prepdeck` and `export PREPDECK_NODE_MODULES=~/tools/node_modules`.

**3. Add the skills.** Clone the repository and link both skill folders into your personal skills folder, so a `git pull` updates them:

```bash
git clone https://github.com/reh3376/prepdeck ~/src/prepdeck
mkdir -p ~/.claude/skills
ln -s ~/src/prepdeck/skills/prepdeck-book ~/.claude/skills/prepdeck-book
ln -s ~/src/prepdeck/skills/prepdeck-deck ~/.claude/skills/prepdeck-deck
```

If you would rather not keep a clone, copy the folders instead (`cp -R` in place of `ln -s`) and copy them again after each update.

**4. Check it works from an unrelated folder:**

```bash
cd /tmp && claude
```

Ask "Which skills do you have for prep books and slide decks?" Claude should name `prepdeck-book` and `prepdeck-deck`. You can also call one directly, for example `/prepdeck-deck turn this memo into a 10-minute talk`. Claude Code reads skills when a session starts, so restart any session that was already open.

**Optional: skip the permission prompt.** Claude Code asks before it runs a shell command it hasn't been allowed. To let it run prepdeck without asking each time, add an allow rule to `~/.claude/settings.json`:

```json
{
  "permissions": {
    "allow": ["Bash(prepdeck:*)"]
  }
}
```

**Update** both the CLI and the skills:

```bash
uv tool upgrade prepdeck
git -C ~/src/prepdeck pull
```

**Remove:**

```bash
uv tool uninstall prepdeck
rm ~/.claude/skills/prepdeck-book ~/.claude/skills/prepdeck-deck
```

## Examples

`examples/` is a workspace of fictional samples (made-up companies and people):

| Slug | What it shows |
|---|---|
| `books/northwind-forge` | a business meeting: three maps to present, objections, a 12-card drill |
| `books/harbor-valley-interview` | an interview: run of show, story bank, two maps, drills |
| `books/demo` | the scaffold a new book starts from |
| `decks/line4-review` | a deck that uses every layout, including an interactive `html` slide |

```bash
prepdeck --root examples serve line4-review
```

## Commands

| Command | Does |
|---|---|
| `new <slug>` | scaffold `books/<slug>/`; add `--deck` for `decks/<slug>/` |
| `check <slug>` | validate the sources (prep books BLD-C01 to C12, decks DCK-C01 to C11) |
| `build <slug>` | check, then compile to `dist/<slug>/` |
| `serve <slug>` | build, then open it served locally |
| `test <slug>` | build, then run the server tests and the jsdom behaviour checks |
| `pack <slug>` | build, test, zip with today's date and print the SHA-256; `--to DIR` copies it |
| `share <slug>` | write `dist/<slug>-share/`: private material (books) or speaker notes (decks) removed |
| `selftest` | check the builder itself: checker fixtures and build determinism |

`prepdeck <command> --help` lists every option.

## Fonts and themes

Books and decks ship with IBM Plex Sans and Mono (SIL Open Font License, see `src/prepdeck/template/OFL.txt`). A deck can use other fonts by pointing `[fonts]` in `deck.toml` at an offline `fonts.css` with data URIs and its license file. Decks have two theme presets, `oak` (amber on dark oak) and `slate` (teal on slate), and any colour can be overridden in `[theme]`. A `template/` folder in your workspace overrides the built-in template if you want to change the engine itself.

## Develop

```bash
git clone https://github.com/reh3376/prepdeck && cd prepdeck
uv sync
uv run ruff check && uv run ruff format --check
uv run pytest                                   # checker fixtures, determinism, every example builds
uv run prepdeck --root examples test line4-review --node-modules ~/tools/node_modules
```

CI runs all of these, plus the jsdom suites on every example, on each pull request. A release bumps the version in three places that a test keeps equal: `pyproject.toml`, `src/prepdeck/__init__.py` and `.claude-plugin/plugin.json`. Check the plugin manifests with `claude plugin validate .` before a release. `main` is protected: changes land through pull requests that pass CI.

## Limits

- The tests run in jsdom, which has no layout engine. How a page looks (overflow, tooltips, breakpoints, contrast) is only seen in a real browser, which is what the deck fit check (`O`) is for.
- Chrome is the browser it is checked in. Edge, Firefox and Safari should work but have not been checked.
- `test --browser` can run the same checks in Chromium through Playwright when it is importable; that path has not yet been run in CI.

## License

prepdeck is licensed under the [Apache License 2.0](LICENSE); see [NOTICE](NOTICE). The bundled IBM Plex fonts are under the SIL Open Font License 1.1 (`src/prepdeck/template/OFL.txt`).
