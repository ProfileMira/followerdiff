# Changelog

## 0.1.1

- First release published to PyPI (`pip install followerdiff`), uploaded from GitHub Actions with Trusted Publishing.
- No changes to the tool's code or behaviour since 0.1.0.
- README: PyPI installation, a demo image rendered by CI from synthetic data, how the offline guarantee is tested, limits and tested platforms.
- CI: Windows and macOS test runs, Bandit static analysis, stricter package-metadata checks, draft-release and PyPI workflows.

## 0.1.0

- `followerdiff account`: followers, following, mutuals, accounts that don't follow back and fans from Instagram's data download (ZIP or folder, JSON or HTML).
- `followerdiff compare`: compare any two username lists (JSON, HTML, CSV or text), with a segment CSV.
- `followerdiff list`: normalise and de-duplicate one or more files.
- Reads split follower files (`followers_1.json`, `followers_2.json`, ...).
- Reads both `following.json` shapes: username in `string_list_data[0].value` (older) and in `title` (2025 on).
- Hardened for untrusted input: capped reads (per file and per download), ZIPs never extracted, symbolic links skipped, deep JSON and oversized CSV fields rejected cleanly, non-ASCII look-alike usernames rejected, file names sanitised in messages, and existing CSVs never overwritten without `--force`.
- ZIPs declaring more than 200,000 entries (or a central directory over 32 MB) are refused before opening; folder reading stays inside the folder (links, Windows junctions and loops are skipped).
