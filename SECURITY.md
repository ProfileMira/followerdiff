# Security policy

`followerdiff` reads files that people download from Instagram. It is built to
treat those files as untrusted data:

- it never opens a network connection and has no telemetry;
- it never executes anything found in a file, and never extracts a ZIP to disk;
- it caps how much it reads (256 MB per file, 512 MB per data download), so a
  damaged or hostile ZIP cannot exhaust memory;
- it skips symbolic links when reading a folder;
- it only writes the CSV files you ask for, and refuses to overwrite an
  existing file unless you pass `--force`;
- every username it outputs matches Instagram's username rules (ASCII letters,
  digits, `.` and `_`), so no output cell can start a spreadsheet formula.

No software is guaranteed to be free of vulnerabilities.

## Reporting a vulnerability

Please email **support@profilemira.com** with "followerdiff security" in the
subject. Do not open a public issue for a vulnerability, and never attach a
real data download: describe the problem or attach a synthetic file.

We aim to reply within 7 days.

## Supported versions

Only the latest release receives fixes.
