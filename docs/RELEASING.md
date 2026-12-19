# Releasing followerdiff

Every build, test and upload runs on GitHub-hosted runners. Nothing is built on a maintainer's computer.

## 1. Prepare

1. Set `__version__` in `src/followerdiff/__init__.py`.
2. Add a `## <version>` section to `CHANGELOG.md`.
3. Write the release notes in `docs/releases/v<version>.md`.
4. Merge to `main` and wait for [ci](../.github/workflows/ci.yml) to pass.

## 2. Build a draft release

Push the release commit to a branch named `release/v<version>`. The
[release workflow](../.github/workflows/release.yml) then:

- checks that the branch, the version, the changelog and the notes agree;
- builds the sdist and wheel;
- checks their contents against the tracked files, scans them for secrets, installs the wheel with no package index and smoke-tests it with no network;
- writes `SHA256SUMS`;
- creates a **draft** GitHub release with the three files attached.

A draft is not public and creates no tag. Re-pushing the branch replaces the draft. The workflow refuses to change a release that is already published.

## 3. Publish

Review the draft, then publish it. Publishing creates the `v<version>` tag on the release commit.

## 4. PyPI (Trusted Publishing)

[pypi.yml](../.github/workflows/pypi.yml) runs when a release is published. It downloads the files attached to the release, verifies `SHA256SUMS`, and uploads them to PyPI with
[Trusted Publishing](https://docs.pypi.org/trusted-publishers/): a short-lived OpenID Connect token, so no PyPI API token exists anywhere.

It is **off** until both of these are done:

1. On PyPI, a maintainer adds a pending trusted publisher for project `followerdiff`:
   owner `ProfileMira`, repository `followerdiff`, workflow `pypi.yml`, environment `pypi`.
2. In this repository, the Actions variable `PYPI_TRUSTED_PUBLISHING` is set to `enabled`.

The `pypi` environment only accepts deployments from `v*` tags. The draft-release run reports whether the variable is visible.

If an upload fails because of the PyPI configuration, fix it and then edit the published release (for example, its notes): the workflow runs again and skips files that are already on PyPI.
