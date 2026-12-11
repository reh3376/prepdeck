# Test prepdeck and report what you find

Thank you for testing prepdeck. This guide says what to try, what to look for, and how to report a problem so it can be fixed. Plan on about an hour for all of it. Doing only the first step or two still helps.

Three questions matter most:

1. Does prepdeck install and run on your computer?
2. Can you make a prep book and a slide deck by following the docs, without help?
3. When you ask Claude for a prep book or a deck for a real meeting, is the result something you would use?

## Contents

1. [Before you start](#before-you-start)
2. [What to try](#what-to-try)
3. [What to write down as you go](#what-to-write-down-as-you-go)
4. [How to report a problem](#how-to-report-a-problem)
5. [What is already known](#what-is-already-known)

## Before you start

**Keep your private material out of public reports.** GitHub issues on this repository are public: anyone on the internet can read them. A prep book holds notes about real people, companies and plans, and a deck can hold unreleased work. Never attach your books, decks, zips, source files or screenshots of them to an issue, and never paste their text. To show a problem, reproduce it with one of the fictional examples in [`examples/`](../examples/), or with a book made by `prepdeck new`, and describe what you see in your own words.

**Use the latest release.** After you install the prepdeck program (every install path except D does), run:

```bash
prepdeck --version
```

It should print `prepdeck 0.1.1` or later. The [releases page](https://github.com/reh3376/prepdeck/releases) lists the newest version. If you installed prepdeck before, update it first ([Update or remove](../README.md#update-or-remove)).

**You need a GitHub account to report through GitHub.** If you don't have one, send your notes to the person who invited you to test, and they will file them.

## What to try

Do these in order. Each step builds on the one before. Note anything that confuses you, even if you work it out in the end: an unclear step is worth fixing.

### 1. Install it

Follow [Start here](../README.md#start-here) in the README, using the install path that fits how you work ([Pick your path](../README.md#pick-your-path)).

Look for:

- A step whose meaning you had to guess.
- A command that printed an error, or printed something different from what the README says it prints.
- How long the install took.

Steps 2 and 3 of this guide run prepdeck yourself in a terminal, so make sure your terminal knows where your workspace and jsdom are: open a new terminal and check that `echo $PREPDECK_HOME` and `echo $PREPDECK_NODE_MODULES` each print a folder. Start here sets both, and so do [Steps 2 and 3 of Install](../README.md#step-2-choose-your-workspace-folder).

When you finish:

- On every path except D, `prepdeck --version` should print the version. Path D (the Claude apps) doesn't install the program on your computer, so skip steps 2 and 3 of this guide.
- On path A or B, [Step 6. Check it works](../README.md#step-6-check-it-works) should pass.

If any of these fails, that is an install problem: see [How to report a problem](#how-to-report-a-problem).

### 2. Make a first prep book by hand

Follow [Your first prep book, by hand](first-book.md) from start to end. It takes about 20 minutes.

Look for:

- Whether `prepdeck pack` ends with every test passed.
- Whether the book opens with a double-click on its `index.html`, and with `serve.py`.
- Whether the maps, the practice drill and the notepad work the way the guide says.

### 3. Make a first slide deck by hand

Follow [Your first slide deck, by hand](first-deck.md) from start to end. It also takes about 20 minutes.

Look for:

- Whether every slide and every click build appears as the guide says.
- Whether the presenter view (`P`), the glossary (`G`) and the fit check (`O`) work.
- Whether the audience copy opens and shows no speaker notes.

### 4. Ask Claude for a prep book

Skip this step if you don't use Claude. In a Claude session with the skills installed, ask for a prep book for a meeting or interview you actually have coming up, or for one you make up. [Use it with Claude](../README.md#use-it-with-claude) says what to ask and what to give Claude.

Look for:

- Whether Claude used the skill. If it didn't, [Troubleshooting](../README.md#troubleshooting) has the usual causes; note what you tried.
- Whether its questions to you were sensible, and whether it asked too many or too few.
- Whether the finished book is something you would bring to the meeting. What would you change?
- How long it took from your request to the finished zip.

### 5. Ask Claude for a slide deck

As in step 4, ask for a short deck, five to ten slides, on a subject you know.

Look for:

- Whether the slides say what you meant, and whether any text runs off a slide (press `O` to check).
- Whether the speaker notes read like something you would say.

### 6. Try it in another browser (optional)

prepdeck is checked in Chrome. If you use Edge, Firefox or Safari, open the books and decks you made there and note anything that looks or works differently.

## What to write down as you go

Keep a few notes while you test. They make a report quick to write:

- Your operating system and its version, for example macOS 15.2 or Ubuntu 24.04.
- The install path you used: A (plugin), B (skills linked by hand), C (one project), D (Claude apps) or E (by hand, or another AI agent).
- For each problem: the command you ran or what you clicked, what you expected, and what happened instead.
- For each step: whether you finished it, and roughly how long it took.

## How to report a problem

Open a new issue at [github.com/reh3376/prepdeck/issues/new/choose](https://github.com/reh3376/prepdeck/issues/new/choose) and pick the form that fits:

| Form | Use it for |
|---|---|
| **Install problem** | Anything during install: a command not found, an install step that fails, Claude not finding the skills |
| **Bug report** | prepdeck installed fine, but a command, a built page or a skill does the wrong thing |
| **Tester feedback** | Everything else: what was confusing, what you liked, what you would change, how long each step took |

Each form asks for the details below. Gather them before you start:

1. **Versions.** Run these and copy what they print. Leave out any that say "command not found" and say so instead.

   ```bash
   prepdeck --version
   uv --version
   node --version
   claude --version
   ```

2. **The exact command and its full output.** Copy the text from the terminal rather than taking a screenshot, so it can be searched. Read it first and remove anything private, such as a folder name that names a company.

3. **For a failing test,** also run this and copy its last few lines. It tests prepdeck itself, using only its built-in fictional samples:

   ```bash
   prepdeck selftest
   ```

4. **Whether it happens with a fictional example.** If you can, repeat the problem with a book or deck made by `prepdeck new`, or with an example from this repository. A problem that happens there can be fixed fastest.

One problem per issue makes each one easier to track. If you're not sure whether something is a problem, report it anyway as tester feedback.

## What is already known

These are known and need no report unless you see something new about them:

- Windows has not been tested. Reports from Windows are especially welcome.
- prepdeck is checked in Chrome only.
- The automatic tests cannot see layout, so a slide or card that looks wrong in the browser can still pass every test. Report it as a bug with a description of what you see.
- Path D, the Claude apps (claude.ai, desktop and mobile), has not been checked end to end.

The README's [Limits](../README.md#limits) section has the full list.
