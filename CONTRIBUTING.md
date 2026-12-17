# Contributing

Thanks for helping. A few rules keep this project useful and safe.

## Ground rules

- **Synthetic data only.** Never add a real data download, real usernames or screenshots of real accounts to an issue, a test or a pull request. Fixture usernames use the `sample.`, `demo.`, `test.` or `example.` prefixes.
- **No scraping, no login, no network.** This tool reads files people already downloaded from Instagram. Pull requests that fetch data from Instagram, automate a login or add network calls will be closed.
- **Standard library only.** No runtime dependencies, so the tool installs anywhere and runs offline.
- **Python 3.9+.**

## Reporting a new export shape

Instagram changes its export now and then. If a file is not read correctly:

1. Open an issue with the file's **name** and its **structure** with every username replaced, for example:
   `{"relationships_following": [{"title": "sample.user", "string_list_data": [{"href": "...", "timestamp": 1714000000}]}]}`
2. Say roughly when you requested the download (month and year).

## Development

```bash
python -m unittest discover -s tests
```

Add a fixture under `tests/fixtures/` and a test for any new shape. Keep functions pure (no printing in `core.py`).

## Disclosure

This project is maintained by the team behind ProfileMira, a commercial Instagram follower export service. The tool itself is free and complete; it does not require ProfileMira or any account.
