# followerdiff

[![ci](https://github.com/ProfileMira/followerdiff/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ProfileMira/followerdiff/actions/workflows/ci.yml)

**Find who doesn't follow you back on Instagram, from Instagram's own data download, entirely offline.**

![followerdiff account and followerdiff compare run on the repository's synthetic test files](docs/demo.svg)

*The image above is not a mock-up: CI renders it on every run from the real output of `followerdiff` on the synthetic files in [`tests/fixtures/`](tests/fixtures), with the network removed, and fails if it changes.*

`followerdiff` reads the files Instagram gives you when you request your information: `followers_1.json` (plus `followers_2.json`, `followers_3.json`, … for larger accounts) and `following.json`, or the HTML versions. It tells you:

- who you follow that doesn't follow you back;
- your mutuals;
- your fans (people who follow you that you don't follow back);

and it compares any two username lists (JSON, HTML, CSV or plain text).

- **No Instagram login, no password, no network.** It only reads files on your computer.
- **No dependencies.** Python 3.9+ standard library only (use a Python version that still gets security updates; 3.11 or newer at the time of writing).
- **Handles the 2025 export change.** In newer exports, `following.json` stores the username in `title` instead of `string_list_data[0].value`. Many older scripts silently return an empty list because of this.
- **Reads split files.** Big accounts get several `followers_N.json` files; scripts that read only `followers_1.json` miss people.

> Prefer not to install anything? The same comparison runs in your browser, with nothing uploaded, at [profilemira.com/tools/compare-instagram-follower-lists](https://profilemira.com/tools/compare-instagram-follower-lists).
>
> Want to try it on test data first? This repository ships synthetic files in the same layout as Instagram's download: [`tests/fixtures/export/`](tests/fixtures/export) (new JSON shape, split follower files), [`tests/fixtures/legacy/`](tests/fixtures/legacy) (older JSON shape) and [`tests/fixtures/html/`](tests/fixtures/html), with the expected results in [`examples/`](examples). More synthetic samples, with the expected answers, are at [profilemira.com/guides/instagram-export-sample-files](https://profilemira.com/guides/instagram-export-sample-files).

## 1. Get your data from Instagram

1. In the Instagram app or on instagram.com: **Accounts Center → Your information and permissions → Export your information** (Instagram also calls this "Download your information").
2. Create an export **to your device**. Choose **Some of your information → Followers and following**, format **JSON** (HTML also works), date range **All time**.
3. When Instagram emails you, download the ZIP. You don't need to unzip it.

The files sit at `connections/followers_and_following/` inside the ZIP. The full field-by-field reference is in [FORMATS.md](FORMATS.md).

## 2. Install

You need Python 3.9 or newer (use a version that still gets security updates). `followerdiff` has no dependencies.

From [PyPI](https://pypi.org/project/followerdiff/):

```bash
pipx install followerdiff            # recommended: an isolated command-line install
# or
uv tool install followerdiff
# or, inside a virtual environment
python -m pip install followerdiff
```

Release files are uploaded to PyPI by GitHub Actions with [Trusted Publishing](https://docs.pypi.org/trusted-publishers/) (no stored API token). The same files, with `SHA256SUMS`, are attached to each [GitHub release](https://github.com/ProfileMira/followerdiff/releases).

To install the latest development version instead:

```bash
pipx install "git+https://github.com/ProfileMira/followerdiff"
```

Or run it without installing anything, from a copy of the repository:

```bash
PYTHONPATH=src python -m followerdiff --help            # macOS, Linux
$env:PYTHONPATH = "src"; python -m followerdiff --help  # Windows PowerShell
```

Check that it works on the synthetic files before using your own:

```bash
followerdiff account tests/fixtures/export
```

## 3. Use it

### Your account: who doesn't follow back

```bash
followerdiff account instagram-yourname-2026-12-16.zip
```

```text
Read 2 follower file(s) and 1 following file(s).
Followers: 4   Following: 4
Mutuals: 2   Not following you back: 2   Fans (you don't follow back): 2

Not following you back (2):
  test_eve
  example.fin
```

Write the three lists to CSV (they open in Excel, Numbers or Google Sheets):

```bash
followerdiff account instagram-yourname-2026-12-16.zip --csv results/
# results/not_following_back.csv, results/mutuals.csv, results/fans.csv
```

Each CSV has `username`, `profile_url` and `followed_at_utc`. That is when the follow happened, according to Instagram's export.

`followerdiff` never overwrites an existing CSV. Add `--force` to replace one.

### Compare any two lists

```bash
followerdiff compare --a brand_a_followers.csv --b brand_b_followers.csv --csv overlap.csv
```

```text
List A: 3 usernames (1 duplicates, 0 skipped)
List B: 3 usernames (0 duplicates, 2 skipped)
In both: 1 (33.3% of A, 33.3% of B)
Only in A: 2   Only in B: 2
```

`--a` and `--b` each accept several files. The CSV has one row per username: `username,in_a,in_b,segment`, with segment `both`, `only_a` or `only_b`.

### Clean a list

```bash
followerdiff list followers_1.json followers_2.json --csv followers.csv
```

### As a library

```python
from followerdiff import load_account, parse_file, compare

account = load_account("instagram-yourname-2026-12-16.zip")
print(account.not_following_back)

a = parse_file("list_a.csv").usernames
b = parse_file("list_b.txt").usernames
print(compare(a, b).both)
```

## What it accepts

| Input | How it is read |
|---|---|
| `followers_1.json`, `followers_2.json`, … | top-level list; username in `string_list_data[0].value` |
| `following.json` (2025 on) | `relationships_following`; username in `title` |
| `following.json` (older) | `relationships_following`; username in `string_list_data[0].value` |
| `followers_1.html`, `following.html` | every `instagram.com/<username>` (or `/_u/<username>`) link |
| CSV / TSV | the `username` column (also `handle`, `user_name`…), otherwise the first column |
| Text | one username, `@username` or profile URL per line (commas, semicolons and tabs also separate entries) |

Usernames are lower-cased, de-duplicated and checked against Instagram's rules: letters, digits, `.` and `_`, up to 30 characters. Display names such as "Sample Person", and words copied from the Instagram page ("Follow", "Remove"), are skipped and counted.

## Privacy and offline processing

- **Nothing leaves your computer.** `followerdiff` never opens a network connection, has no telemetry, never asks for an Instagram login and stores nothing. It reads the files you point it at and writes only the CSVs you ask for.
- **This is tested, not just promised.** In [CI](.github/workflows/ci.yml), the test suite runs under an [audit-hook guard](ci/offline_guard/sitecustomize.py) that blocks and fails the build on any socket, HTTP, e-mail, browser or subprocess call, and the installed command is smoke-tested inside a Linux network namespace with no network at all.
- **Your download is personal data** about you and the people you follow. Keep it, and any CSVs you create, private. Don't attach it to an issue: use synthetic files instead (see [CONTRIBUTING.md](CONTRIBUTING.md)).

## Safety

Data downloads are treated as untrusted files. A ZIP is read in memory and never extracted, each file is capped at 256 MB (512 MB per download), symbolic links in folders are skipped, and nothing in a file is ever executed. Every username written to a CSV matches Instagram's username rules, so no cell can start a spreadsheet formula. See [SECURITY.md](SECURITY.md) to report a problem.

## Limits

- It works on **your own** data download, or on lists you already have. It does not collect data from Instagram, and it can't see another account's followers.
- It works with **usernames** and the follow dates the export records. Instagram's export has no follower counts or profile details, so neither does `followerdiff`.
- A data download is a snapshot. To see who **unfollowed** you, compare two downloads taken at different times (`followerdiff compare --a old/followers_1.json --b new/followers_1.json`).
- Instagram's export lists accounts as they were when the export was made. Deactivated accounts may still appear.
- Instagram changes the export format from time to time. If a file isn't read, please open an issue with its structure, with usernames replaced (see [CONTRIBUTING.md](CONTRIBUTING.md)).
- Tested in CI on CPython 3.9 to 3.15 on Linux, and on Python 3.13 on Windows and macOS. Other interpreters are not tested.

## About

Made by the team behind [ProfileMira](https://profilemira.com). ProfileMira is a paid web app that exports the followers or following of **any public** Instagram account to Excel, CSV or JSON, with no login. This tool is free, standalone and complete. It does not need ProfileMira or any account.

ProfileMira and this project are independent, and are not affiliated with, endorsed by or sponsored by Instagram or Meta. Instagram is a trademark of Meta Platforms, Inc.

License: MIT (see [LICENSE](LICENSE)).
