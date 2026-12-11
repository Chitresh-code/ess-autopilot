# Contributing

Issues and pull requests are welcome.

## Develop

```bash
uv sync && uv run playwright install chromium
uv run ess-autopilot --selfcheck
```

`--selfcheck` must print `selfcheck ok` before you open a pull request.

## Guidelines

- Keep changes small and focused; one change per pull request.
- Never commit cookies, browser profiles, ESS data or credentials.
- Test against ESS with `dry_run=True` unless you mean to file a real timesheet.
- Add a line under `[Unreleased]` in `CHANGELOG.md` for anything users would notice.
- Use [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `docs:` …).

## Releasing

1. Move `[Unreleased]` entries in `CHANGELOG.md` under a new version heading.
2. Bump `version` in `pyproject.toml` by [semver](https://semver.org/): major for changes that break setups or tool calls, minor for new tools or options, patch for fixes.
3. Tag and publish: `git tag vX.Y.Z && git push --tags && gh release create vX.Y.Z --notes-from-tag`.
