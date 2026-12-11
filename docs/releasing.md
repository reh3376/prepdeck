# Releasing prepdeck

A release is a pull request. Nobody tags or publishes anything by hand: when a pull request that
raises the version is merged into `main` and CI passes, the Release workflow
(`.github/workflows/release.yml`) creates the tag `vX.Y.Z` on that commit and publishes a GitHub
release whose notes are the version's entry in `CHANGELOG.md`.

## Make a release

1. On a new branch, raise the version in all three places. A test fails if they differ:
   - `pyproject.toml`: `version = "X.Y.Z"`
   - `src/prepdeck/__init__.py`: `__version__ = "X.Y.Z"`
   - `.claude-plugin/plugin.json`: `"version": "X.Y.Z"`
2. At the top of `CHANGELOG.md`, under the intro, rename the `## [Unreleased]` heading to exactly
   `## [X.Y.Z] - YYYY-MM-DD` (or add an entry with that heading if there is none). Write what
   changed for someone deciding whether to update. A test fails if the entry for the current
   version is missing or empty.
3. Run `uv lock` so `uv.lock` records the new version, then the usual checks
   (`uv run ruff check`, `uv run pytest`) and, if you have Claude Code,
   `claude plugin validate .` to check the plugin manifests.
4. Open a pull request. When its `test` check passes, merge it.
5. Watch the **Actions** tab: the **Release** run starts once CI on `main` finishes. When it is
   green, the release is on the repository's **Releases** page and the tag exists.

Users then update with `uv tool upgrade prepdeck` for the CLI and, for the plugin,
`claude plugin marketplace update prepdeck` followed by `claude plugin update prepdeck@prepdeck`.

## How the workflow decides

- It runs after every successful CI run on a push to `main`, and never for pull requests.
- It reads the version from `pyproject.toml` and stops with an error if `plugin.json` or
  `__init__.py` disagree.
- If the tag `vX.Y.Z` already exists, it does nothing. So merging a change that leaves the version
  alone never makes a release, and running it twice never makes two.
- It stops with an error, publishing nothing, if `CHANGELOG.md` has no entry for the version.
- It uses the repository's built-in `GITHUB_TOKEN` with permission to write contents. No personal
  token or secret is involved.

## If something goes wrong

- **The Release run failed.** Open it in the Actions tab; the failing step says why (versions
  differ, or no changelog entry). Fix it in a new pull request. Since no tag was made, the next
  green CI run on `main` releases the version.
- **A release went out with a mistake.** Leave the tag in place, since people may have installed
  it. Fix the mistake and release the next patch version (for example 0.1.1).
- **To re-run a release** (rare), delete the release and its tag on GitHub first, then re-run the
  last CI run on `main` from the Actions tab.
