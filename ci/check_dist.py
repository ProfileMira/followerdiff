"""CI-only check of the built sdist and wheel against the tracked files.

Fails if a distribution contains anything that is not a tracked source file or
standard packaging metadata, lacks a required file, declares a dependency, or
carries an e-mail address other than the project's public contact.
"""
import email.parser
import re
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

ALLOWED_EMAILS = {"support@profilemira.com"}
DENY = (".env", ".git/", "__pycache__", ".pyc", "_avast_", "ci/", ".github/", ".zip")
EMAIL = re.compile(rb"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
LOCAL_PATH = re.compile(rb"[A-Za-z]:\\Users|/home/(?!runner)|/Users/")


def main(dist_dir):
    dist = Path(dist_dir)
    tracked = set(subprocess.run(["git", "ls-files"], capture_output=True, text=True,
                                 check=True).stdout.split())
    sdists, wheels = sorted(dist.glob("*.tar.gz")), sorted(dist.glob("*.whl"))
    problems = []
    if len(sdists) != 1 or len(wheels) != 1:
        sys.exit("expected exactly one sdist and one wheel, got {} and {}".format(sdists, wheels))

    contents = {}
    with tarfile.open(sdists[0]) as tf:
        for member in tf.getmembers():
            if member.isfile():
                name = member.name.split("/", 1)[1]
                contents["sdist:" + name] = tf.extractfile(member).read()
                generated = name in ("PKG-INFO", "setup.cfg") or name.startswith("src/followerdiff.egg-info/")
                if name not in tracked and not generated:
                    problems.append("sdist has an untracked file: " + name)
            print("sdist {:<70} {:>7}  owner={}/{}".format(member.name, member.size, member.uname or "-", member.gname or "-"))
    with zipfile.ZipFile(wheels[0]) as zf:
        for name in zf.namelist():
            contents["wheel:" + name] = zf.read(name)
            package_file = name.startswith("followerdiff/") and ("src/" + name) in tracked
            if not (package_file or re.match(r"followerdiff-[^/]+\.dist-info/", name)):
                problems.append("wheel has an unexpected file: " + name)
            print("wheel " + name)

    sdist_names = {k.split(":", 1)[1] for k in contents if k.startswith("sdist:")}
    for required in [f for f in tracked if f.startswith("src/followerdiff/")] + ["LICENSE", "README.md", "SECURITY.md"]:
        if required not in sdist_names:
            problems.append("sdist is missing " + required)
    for key, data in contents.items():
        if any(d in key for d in DENY):
            problems.append("denied path in distribution: " + key)
        for found in set(EMAIL.findall(data)):
            if found.decode(errors="replace").lower() not in ALLOWED_EMAILS:
                problems.append("{}: unexpected e-mail address {}".format(key, found.decode(errors="replace")))
        if LOCAL_PATH.search(data):
            problems.append(key + ": contains a local user path")

    metadata_name = next(k for k in contents if k.endswith(".dist-info/METADATA"))
    metadata = email.parser.BytesParser().parsebytes(contents[metadata_name])
    for field in ("Name", "Version", "Requires-Python", "License-Expression", "Author", "Author-email"):
        print("METADATA {}: {}".format(field, metadata.get(field)))
    if metadata.get_all("Requires-Dist"):
        problems.append("runtime dependencies declared: {}".format(metadata.get_all("Requires-Dist")))
    if metadata.get("Author-email"):
        problems.append("an author e-mail is published in METADATA")
    if metadata.get("Author") != "ProfileMira":
        problems.append("Author must be the brand name ProfileMira, got {!r}".format(metadata.get("Author")))
    if metadata.get("License-Expression") != "MIT":
        problems.append("License-Expression must be MIT, got {!r}".format(metadata.get("License-Expression")))
    if "LICENSE" not in (metadata.get_all("License-File") or []):
        problems.append("LICENSE is not declared as a License-File")
    if not any(n.endswith(".dist-info/licenses/LICENSE") for n in contents):
        problems.append("the wheel does not contain LICENSE")
    for url in metadata.get_all("Project-URL") or []:
        target = url.split(",", 1)[1].strip()
        if not target.startswith(("https://github.com/ProfileMira/followerdiff", "https://profilemira.com/")):
            problems.append("unexpected project URL: " + url)

    if problems:
        print("\n".join("PROBLEM: " + p for p in problems))
        sys.exit(1)
    print("Distribution contents OK: {} sdist files, {} wheel files, 0 runtime dependencies.".format(
        len(sdist_names), sum(1 for k in contents if k.startswith("wheel:"))))


if __name__ == "__main__":
    main(sys.argv[1])
