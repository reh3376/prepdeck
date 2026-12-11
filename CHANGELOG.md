# Changelog

Every release of prepdeck has an entry here. The release workflow publishes the entry for the
version in `pyproject.toml` as that release's notes, so write it for someone deciding whether to
update. See [docs/releasing.md](docs/releasing.md) for how a release happens.

## [Unreleased]

**Added**

- `prepdeck --version` prints the installed version.
- [docs/testing.md](docs/testing.md), a guide for people testing prepdeck: what to try, what to look for, and how to report a problem.
- GitHub issue forms for install problems, bugs and tester feedback, and a CONTRIBUTING guide.

**Changed**

- The README's Start here now sets `PREPDECK_HOME` and `PREPDECK_NODE_MODULES` for your terminal, so the walkthroughs work right after it, and points testers to the tester guide at the top.

## [0.1.1] - 2026-12-10

A fix release for Mac users and for deck tests. Nothing about how you write a book or a deck changes.

**Fixed**

- On a Mac, a prep book's `serve.py` could take ten seconds or more to start, or seem to hang, while it looked up the computer's own host name. It no longer does that lookup, so it starts at once.
- `prepdeck test` (and so `prepdeck pack`) no longer fails a deck whose glossary terms appear only in the speaker notes, or a deck of only two slides.
- `prepdeck test <name> --dir dist/<name>-share` now passes on a deck's audience copy. There the presenter view test checks that no notes are sent, instead of expecting them.
- A Mac now runs every CI check too: the README's Start here steps, from installing the program to opening a delivered book with the Python that macOS ships.

**Install this version**

```bash
uv tool install git+https://github.com/reh3376/prepdeck@v0.1.1
```

For the plugin, see the README.

## [0.1.0] - 2026-12-09

First release of prepdeck: one builder for offline prep books and slide decks, with two skills that drive it.

**What's in it**

- `prepdeck` CLI: build, check and test prep books and decks into a single self-contained `index.html` and zip.
- Two skills, `prepdeck-book` and `prepdeck-deck`, usable as a Claude Code plugin or linked into `~/.claude/skills`.
- Deck layouts: cover, stats, compare, cards, bars, rows, chart, text, close and html, with click builds and a glossary check.

**Fixed since the plugin landed (#2), found by building a real 15-slide talk**

- Glossary terms can carry a hyphen and number, such as GLP-1.
- Fiscal, calendar and model year codes (FY2026, CY25, MY2027) no longer count as acronyms.
- Stats can show a range with `low` and `value`, such as 2M to 4M.

**Install this version**

```bash
uv tool install git+https://github.com/reh3376/prepdeck@v0.1.0
```

For the plugin, see the README.
