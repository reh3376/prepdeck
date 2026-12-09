"""Builder tests that need only Python. The jsdom behaviour suites run in CI through `prepdeck test`."""

from pathlib import Path

import pytest

from prepdeck import cli

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
BOOKS = sorted(p.parent.name for p in (EXAMPLES / "books").glob("*/book.toml"))
DECKS = sorted(p.parent.name for p in (EXAMPLES / "decks").glob("*/deck.toml"))


def run(*args: str) -> int:
    return cli.main(["--root", str(EXAMPLES), *args])


def test_selftest_fixtures_and_determinism():
    assert run("selftest") == 0


@pytest.mark.parametrize("slug", BOOKS + DECKS)
def test_example_checks_clean(slug):
    assert run("check", slug) == 0


@pytest.mark.parametrize("slug", BOOKS + DECKS)
def test_example_builds(slug, tmp_path):
    root = tmp_path / "ws"
    import shutil

    shutil.copytree(EXAMPLES, root)
    assert cli.main(["--root", str(root), "build", slug]) == 0
    assert (root / "dist" / slug / "index.html").is_file()


def test_new_book_and_deck_build(tmp_path):
    for args in (["new", "acme-review"], ["new", "acme-talk", "--deck"]):
        assert cli.main(["--root", str(tmp_path), *args]) == 0
    for slug in ("acme-review", "acme-talk"):
        assert cli.main(["--root", str(tmp_path), "build", slug]) == 0


def test_versions_match():
    import json
    import tomllib

    import prepdeck

    repo = EXAMPLES.parent
    py = tomllib.loads((repo / "pyproject.toml").read_text())["project"]["version"]
    plugin = json.loads((repo / ".claude-plugin" / "plugin.json").read_text())["version"]
    assert py == prepdeck.__version__ == plugin


def test_changelog_has_current_version():
    import tomllib

    import prepdeck

    repo = EXAMPLES.parent
    version = tomllib.loads((repo / "pyproject.toml").read_text())["project"]["version"]
    assert version == prepdeck.__version__
    lines = (repo / "CHANGELOG.md").read_text(encoding="utf-8").splitlines()
    heads = [i for i, line in enumerate(lines) if line.startswith("## [")]
    start = next((i for i in heads if lines[i].startswith(f"## [{version}] - ")), None)
    assert start is not None, f"CHANGELOG.md needs a '## [{version}] - YYYY-MM-DD' entry"
    end = next((i for i in heads if i > start), len(lines))
    assert "\n".join(lines[start + 1 : end]).strip(), f"the CHANGELOG.md entry for {version} is empty"
