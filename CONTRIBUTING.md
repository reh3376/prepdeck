# Contributing to prepdeck

Thanks for helping. There are three ways to contribute, from quickest to most involved:

1. **Test it and report what you find.** [docs/testing.md](docs/testing.md) says what to try and how to report it. This is the most useful help right now.
2. **Report a problem or suggest a change** with one of the [issue forms](https://github.com/reh3376/prepdeck/issues/new/choose).
3. **Send a pull request** with a fix or an improvement, as described below.

## Keep private material out

Everything in this repository and its issues is public. Prep books and decks are made for real meetings and talks, so take care:

- Examples, test fixtures and screenshots use fictional companies and people only. The ones in [`examples/`](examples/) show the style.
- Never commit, attach or paste a real prep book or deck, its source files, or text from one.

## Before a pull request

For anything larger than a small fix, open an issue first and describe the change, so we can agree on it before you spend time on it.

Set up a copy and run the checks (Node.js 18 or newer is needed for the last one; [README: What you need first](README.md#what-you-need-first) explains each tool):

```bash
git clone https://github.com/reh3376/prepdeck && cd prepdeck
uv sync
mkdir -p ~/tools && (cd ~/tools && npm install jsdom@26)
uv run ruff check && uv run ruff format --check
uv run pytest
for slug in demo harbor-valley-interview northwind-forge line4-review; do
  uv run prepdeck --root examples test "$slug" --node-modules ~/tools/node_modules
done
```

Every one of these must pass. CI runs the same checks on every pull request, plus a `macos` job that follows the README's Start here steps on a Mac.

## What a pull request should hold

- **One change.** A fix and an unrelated cleanup go in separate pull requests.
- **A test** for a fix or a new feature, in `tests/` (Python) or the page checks (jsdom) in `src/prepdeck/template/checks.js` for books or `src/prepdeck/template/deck/checks.js` for decks. Never skip or remove a test to make a change pass.
- **Both descriptions of a file format.** The skill files (`skills/*/SKILL.md`) are written for Claude, and the references in `docs/` for people. When a format changes, update both in the same pull request.
- **Docs that match.** If a command, an output line or a step changes, update the README or the walkthrough that shows it.
- **A changelog line** for anything a user would notice, in `CHANGELOG.md` under a `## [Unreleased]` heading at the top (add the heading if it isn't there). The next release turns it into that version's notes.
- **A clear description:** what a user saw before, what they see after, and how the change works.

Code style is whatever `ruff` accepts, with Python 3.12 or newer. The builder's only dependency is `markdown-it-py`; please don't add another without discussing it first. The page engines in `src/prepdeck/template/` are plain HTML, CSS and JavaScript with nothing loaded from the internet, and must stay that way so books and decks work offline.

## How changes land

`main` is protected. Every change arrives through a pull request whose checks pass, and the maintainer reviews and merges it. Releases are pull requests too: see [docs/releasing.md](docs/releasing.md).

## License

prepdeck is licensed under the [Apache License 2.0](LICENSE). By sending a pull request you agree that your contribution is licensed under the same terms (section 5 of the license).
