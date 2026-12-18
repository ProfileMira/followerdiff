"""CI-only: render docs/demo.svg from a real run of the installed CLI on synthetic data.

The image is a plain SVG "terminal" showing the exact text that followerdiff
printed for the repository's synthetic fixtures (tests/fixtures). Nothing is
typed by hand: CI renders it again on every run and fails if the committed
docs/demo.svg differs, so the picture can never drift from the real output.

Usage (CI, network removed): python ci/render_demo.py <followerdiff executable> <output.svg>
"""
import pathlib
import subprocess
import sys
import tempfile
import zipfile
from xml.sax.saxutils import escape

FIXTURES = pathlib.Path("tests/fixtures").resolve()
FONT = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"
SIZE, LINE, CHAR, PAD, BAR = 14, 21, 8.43, 22, 34


def run(exe, args, cwd):
    out = subprocess.run([exe] + args, cwd=cwd, check=True, capture_output=True, text=True)
    return out.stdout.rstrip("\n").splitlines()


def main(exe, target):
    with tempfile.TemporaryDirectory() as tmp:
        work = pathlib.Path(tmp)
        # The same layout as Instagram's ZIP: connections/followers_and_following/*.json
        with zipfile.ZipFile(work / "instagram-sample-export.zip", "w") as zf:
            for path in sorted((FIXTURES / "export").rglob("*.json")):
                zf.write(path, path.relative_to(FIXTURES / "export").as_posix())
        (work / "list_a.csv").write_bytes((FIXTURES / "list_a.csv").read_bytes())
        (work / "list_b.txt").write_bytes((FIXTURES / "list_b.txt").read_bytes())

        lines = []
        for args in (["account", "instagram-sample-export.zip"],
                     ["compare", "--a", "list_a.csv", "--b", "list_b.txt"]):
            if lines:
                lines.append("")
            lines.append("$ followerdiff " + " ".join(args))
            lines.extend(run(exe, args, work))

    width = int(PAD * 2 + CHAR * max(len(line) for line in lines))
    height = BAR + PAD + LINE * len(lines) + PAD - 6
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        'role="img" aria-labelledby="title desc">'.format(w=width, h=height),
        "<title id=\"title\">followerdiff run on synthetic sample data</title>",
        "<desc id=\"desc\">Terminal output of followerdiff account and followerdiff compare on the "
        "repository's synthetic test files. Rendered automatically by CI.</desc>",
        '<rect width="{}" height="{}" rx="10" fill="#0d1117"/>'.format(width, height),
        '<rect width="{}" height="{}" rx="10" fill="#161b22"/>'.format(width, BAR),
        '<rect y="{}" width="{}" height="10" fill="#161b22"/>'.format(BAR - 10, width),
        '<circle cx="20" cy="17" r="6" fill="#f85149"/><circle cx="40" cy="17" r="6" fill="#d29922"/>'
        '<circle cx="60" cy="17" r="6" fill="#3fb950"/>',
        '<text x="{}" y="22" fill="#8b949e" font-family="{}" font-size="12" text-anchor="middle">'
        "synthetic data · no network</text>".format(width // 2, FONT),
        '<g font-family="{}" font-size="{}" xml:space="preserve" style="white-space:pre">'.format(FONT, SIZE),
    ]
    y = BAR + PAD + 4
    for line in lines:
        if line.startswith("$ "):
            parts.append('<text x="{}" y="{}" fill="#7ee787">$ <tspan fill="#e6edf3">{}</tspan></text>'.format(
                PAD, y, escape(line[2:])))
        elif line:
            colour = "#79c0ff" if line.endswith("):") else "#c9d1d9"
            parts.append('<text x="{}" y="{}" fill="{}">{}</text>'.format(PAD, y, colour, escape(line)))
        y += LINE
    parts += ["</g>", "</svg>", ""]
    pathlib.Path(target).write_text("\n".join(parts), encoding="utf-8", newline="\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
