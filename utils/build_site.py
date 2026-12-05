#!/usr/bin/env python3
"""Build the database's website (GitHub Pages) into build/site/.

  python3 build.py                 # first: build/database.{csv,json,cborbin}
  python3 utils/build_site.py      # then:  build/site/
  python3 -m http.server -d build/site     # to look at it: http://localhost:8000/

The site is static: site/index.html (with app.js and style.css) is the parts browser,
which loads these files, written here beside it:

  database.json, .csv, .cborbin   the database, as build.py wrote it (also downloads)
  ic_packages.csv                 the IC package list
  columns.json                    each column's type, meaning and section, from the
                                  "Columns" tables of docs/database_structure.md
  provenance.json                 where each part's values came from:
                                  device_to_datasheet.csv and filled_from_datasheets.csv
                                  (file names and pages only, as in those files)
  meta.json                       part and vendor counts, build date and commit
  lookup.json                     for the ID lookup: the vendors of each maker code
                                  and the classic device-code rule (utils/check_ids.py),
                                  and each part's status in the Linux reports
                                  (docs/linux_spi_status.csv, docs/linux_parallel_status.csv)

and these documents, rendered from Markdown (the package markdown-it-py):

  why.html           docs/why_nanddb.md
  structure.html     docs/database_structure.md
  policy.html        docs/data_collection_policy.md
  part-numbers.html  part_numbers/README.md
  linux-spi-nand.html  docs/linux_spi_nand_missing.md
  linux-spi-nand-drafts.html  docs/linux_spi_nand_drafts.md
  linux-parallel-nand.html  docs/linux_parallel_nand_missing.md
  packages.html      ic_packages.csv, as a table

Links between these documents point to their pages; links to other files in the
repository point to the files on GitHub.
"""
import csv
import datetime
import html
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

try:
    from markdown_it import MarkdownIt
except ImportError:
    sys.exit("build_site.py needs the package markdown-it-py (pip install markdown-it-py)")

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "site"
DOCS = {  # source (relative to ROOT) -> page, in the order of the navigation
    "docs/why_nanddb.md": ("why.html", "Why"),
    "docs/database_structure.md": ("structure.html", "Structure"),
    "docs/data_collection_policy.md": ("policy.html", "Policy"),
    "part_numbers/README.md": ("part-numbers.html", "Part numbers"),
    "docs/linux_spi_nand_missing.md": ("linux-spi-nand.html", "Linux SPI NAND"),
    "docs/linux_spi_nand_drafts.md": ("linux-spi-nand-drafts.html", "SPI drafts"),
    "docs/linux_parallel_nand_missing.md": ("linux-parallel-nand.html", "Linux parallel NAND"),
}
NAV = [("index.html", "Parts")] + list(DOCS.values()) + [("packages.html", "Packages")]


def git(*args):
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def repo_name():
    """owner/name of the GitHub repository: from GitHub Actions, else from the remote."""
    if os.environ.get("GITHUB_REPOSITORY"):
        return os.environ["GITHUB_REPOSITORY"]
    m = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?$", git("remote", "get-url", "origin"))
    return m.group(1) if m else "nfiop/nanddb"


REPO = repo_name()
BRANCH = os.environ.get("GITHUB_REF_NAME") or git("rev-parse", "--abbrev-ref", "HEAD") or "master"
MD = MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"])


def slug(text, seen):
    """A heading's anchor, as GitHub makes it ("## Sources, per vendor" -> sources-per-vendor)."""
    s = re.sub(r"<[^>]+>", "", html.unescape(text)).strip().lower()
    s = re.sub(r"[^\w\- ]", "", s).replace(" ", "-")
    base, n = s, 1
    while s in seen:
        s, n = f"{base}-{n}", n + 1
    seen.add(s)
    return s


def link_target(href, src):
    """Where a link in the Markdown file src should point on the site."""
    if re.match(r"[a-z]+:|#|//", href):
        return href
    path, _, frag = href.partition("#")
    target = os.path.normpath(os.path.join(os.path.dirname(src), path)).replace(os.sep, "/")
    if target in DOCS:
        return DOCS[target][0] + ("#" + frag if frag else "")
    kind = "tree" if (ROOT / target).is_dir() else "blob"
    return f"https://github.com/{REPO}/{kind}/{BRANCH}/{target}" + ("#" + frag if frag else "")


def render(md_text, src):
    """(title, body html, table of contents html) of one Markdown document."""
    body = MD.render(md_text)
    body = re.sub(r'href="([^"]*)"', lambda m: 'href="%s"' % html.escape(
        link_target(html.unescape(m.group(1)), src), quote=True), body)
    seen, toc = set(), []

    def heading(m):
        level, text = int(m.group(1)), m.group(2)
        hid = slug(text, seen)
        if level in (2, 3):
            toc.append((level, hid, re.sub(r"<[^>]+>", "", text)))
        anchor = f'<a class="anchor" href="#{hid}" aria-label="Link to this section">#</a>' if level > 1 else ""
        return f'<h{level} id="{hid}">{text}{anchor}</h{level}>'

    body = re.sub(r"<h([1-6])>(.*?)</h\1>", heading, body)
    m = re.search(r"<h1[^>]*>(.*?)<", body)
    title = html.unescape(m.group(1)) if m else "NAND flash database"
    toc_html = ""
    if len(toc) >= 3:
        toc_html = "<nav class=\"toc\" aria-label=\"Contents\"><p>Contents</p><ul>" + "".join(
            f'<li class="l{lv}"><a href="#{hid}">{text}</a></li>' for lv, hid, text in toc) + "</ul></nav>"
    return title, body, toc_html


def page(name, title, body, toc=""):
    current = ' aria-current="page"'
    nav = "".join(f'<a href="{href}"{current if href == name else ""}>{label}</a>' for href, label in NAV)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} · NAND flash database</title>
<link rel="stylesheet" href="style.css">
</head>
<body class="doc-page">
<header class="site-header">
  <a class="brand" href="index.html">NAND flash database</a>
  <nav class="site-nav">{nav}<a href="https://github.com/{REPO}">GitHub</a></nav>
</header>
<div class="doc-layout{' has-toc' if toc else ''}">
{toc}
<main class="doc">
{body}
</main>
</div>
</body>
</html>
"""


def column_meta(md_text):
    """{column: {type, html, section}} from the tables under "## Columns" of
    database_structure.md; a row may name several columns (`vcc_min_v`, `vcc_max_v`)."""
    sec = md_text.split("\n## Columns", 1)[1].split("\n## ", 1)[0]
    out, section = {}, ""
    for line in sec.splitlines():
        if line.startswith("### "):
            section = line[4:].strip()
        m = re.match(r"\|\s*(`[^|]+`)\s*\|\s*([^|]+?)\s*\|\s*(.+?)\s*\|\s*$", line)
        if not m:
            continue
        meaning = MD.renderInline(m.group(3))
        for col in re.findall(r"`([a-z0-9_]+)`", m.group(1)):
            out[col] = {"type": m.group(2), "html": meaning, "section": section}
    return out


def provenance():
    """{"files": [...], "parts": {"vendor\\tdevice": {"d": [[file, rev, how], ...],
    "f": [[column, value, replaced, file, rev, page, rule], ...]}}}, with file names
    as indexes into "files"."""
    files, index, parts = [], {}, {}

    def fi(name):
        name = re.sub(r"^datasheets/", "", name or "")
        if name not in index:
            index[name] = len(files)
            files.append(name)
        return index[name]

    with open(ROOT / "device_to_datasheet.csv", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            p = parts.setdefault(r["vendor"] + "\t" + r["device_name"], {"d": [], "f": []})
            p["d"].append([fi(r["datasheet_file"]), r["datasheet_rev"], r["how_matched"]])
    with open(ROOT / "filled_from_datasheets.csv", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            p = parts.setdefault(r["vendor"] + "\t" + r["device_name"], {"d": [], "f": []})
            p["f"].append([r["column"], r["value"], r["replaced"], fi(r["datasheet_file"]),
                           r["datasheet_rev"], r["page"], r["rule"]])
    return {"files": files, "parts": parts}


def packages_md():
    with open(ROOT / "ic_packages.csv", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    lines = ["# IC packages", "",
             f"The {len(rows)} IC packages the database's parts come in, and how many parts come in "
             "each, most used first (`ic_packages.csv`). Each package is named in one form, "
             "\"family-pins body-size\", as far as the sources state them; how the names are made "
             "is described in [the data collection policy](docs/data_collection_policy.md#ic-package-list-ic_packagescsv). A part "
             "offered in several packages counts once for each.", "",
             "| Package | Parts |", "|---|---:|"]
    lines += [f"| {r['package']} | {r['devices']} |" for r in rows]
    return "\n".join(lines) + "\n"


def main():
    db = ROOT / "build" / "database.json"
    if not db.exists():
        sys.exit("build/database.json is missing: run python3 build.py first")
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    for f in (ROOT / "site").iterdir():
        shutil.copy2(f, OUT / f.name)
    for name in ("database.json", "database.csv", "database.cborbin"):
        shutil.copy2(ROOT / "build" / name, OUT / name)
    shutil.copy2(ROOT / "ic_packages.csv", OUT / "ic_packages.csv")

    parts = json.loads(db.read_text(encoding="utf-8"))
    structure = (ROOT / "docs/database_structure.md").read_text(encoding="utf-8")
    cols = column_meta(structure)
    missing = [c for c in parts[0] if c not in cols]
    if missing:
        sys.exit(f"database_structure.md doesn't describe these columns: {missing}")
    dump = lambda obj, name: (OUT / name).write_text(  # noqa: E731
        json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    dump(cols, "columns.json")
    dump(provenance(), "provenance.json")
    dump({"parts": len(parts), "vendors": len({p["vendor"] for p in parts}),
          "built": datetime.date.today().isoformat(),
          "commit": (os.environ.get("GITHUB_SHA") or git("rev-parse", "HEAD"))[:7],
          "repo": REPO, "branch": BRANCH}, "meta.json")

    sys.path.insert(0, str(ROOT / "utils"))
    import check_ids
    makers = {}
    for vendor, codes in check_ids.MAKERS.items():
        for c in codes:
            makers.setdefault(c, []).append(vendor)
    linux = {}
    for name in ("linux_spi_status.csv", "linux_parallel_status.csv"):
        f = ROOT / "docs" / name
        if f.exists():
            with open(f, encoding="utf-8", newline="") as fh:
                for r in csv.DictReader(fh):
                    linux[r["vendor"] + "\t" + r["device_name"]] = [r["status"], r["linux_entries"]]
    dump({"makers": {c: sorted(v) for c, v in sorted(makers.items())}, "own_codes": sorted(check_ids.OWN_CODES),
          "size": check_ids._SIZE, "kind": {k: list(v) for k, v in check_ids._KIND.items()}, "linux": linux},
         "lookup.json")

    for src, (name, _) in DOCS.items():
        title, body, toc = render((ROOT / src).read_text(encoding="utf-8"), src)
        (OUT / name).write_text(page(name, title, body, toc), encoding="utf-8")
    title, body, _ = render(packages_md(), "ic_packages.csv")
    (OUT / "packages.html").write_text(page("packages.html", title, body), encoding="utf-8")
    size = sum(f.stat().st_size for f in OUT.iterdir())
    print(f"Wrote {OUT.relative_to(ROOT)}/: {len(list(OUT.iterdir()))} files, {size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
