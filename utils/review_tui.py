#!/usr/bin/env python3
"""Review the stage-2 values in a terminal, one part and column at a time.

Walks through TODO/stage2/check_values.csv (values the build couldn't be sure of) and
lets you pick a candidate, type a value, or clear it. It can also set any column of the
current part: those values go to TODO/stage2/manual_values.csv, which the build applies
last (they win over every other source). Both files are saved after every change. Run
`python3 build_database.py` afterwards to apply them.

The two files are written by the build's datasheet stage (they live in TODO/, which is
kept locally); the program needs them, the vendor files and, for the text view and the
datasheet itself, the PDFs in datasheets/.

  python3 utils/review_tui.py                  all rows
  python3 utils/review_tui.py --column t_r_us  only one column
  python3 utils/review_tui.py --vendor Micron  only one vendor
  python3 utils/review_tui.py --open           start on the first row without an answer
  python3 utils/review_tui.py --core           only the core columns (ID, geometry, cell
                                               type, width, Vcc), grouped by datasheet
  python3 utils/review_tui.py --core --list    print those rows per datasheet and exit
  python3 utils/review_tui.py --overwrite      browse parts and change any value
  python3 utils/review_tui.py --overwrite --part MT29F4G   only parts starting with this

Overwrite mode (--overwrite): instead of the review rows, it walks through the parts
themselves. Each part's fields are shown with where they came from (the vendor's
source, a datasheet page and rule, or set by hand), and `f` changes any of them,
including values already filled. Without --overwrite, `f` only fills empty fields (or
changes values you set by hand), so nothing is overwritten by accident. Values set
either way go to manual_values.csv and win over every other source.

Keys (also shown with ?):
  → n Space   next row            ← p        previous row
  1-9         take that candidate e          type the value (prefilled)
  d           clear the value     f          set any field of this part (a prefix of its name is enough)
  o           open the datasheet  v          datasheet text around the value
  u           only rows without an answer (toggle)
  /           find a part         g          go to row number
  ?           help                q          quit (everything is already saved)

Keys in overwrite mode:
  → n Space   next part           ← p        previous part
  f           change a field      o          open the datasheet
  /           find a part         g          go to part number
  ?           help                q          quit
"""
import argparse
import csv
import curses
import os
import re
import subprocess
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent            # the repository (this file is in utils/)
STAGE2 = ROOT / "TODO" / "stage2" / "check_values.csv"
MANUAL = ROOT / "TODO" / "stage2" / "manual_values.csv"
MANUAL_FIELDS = ["vendor", "device_name", "column", "value", "note"]
CACHE = ROOT / "text_cache"
PROVENANCE = ROOT / "filled_from_datasheets.csv"
DATASHEETS = ROOT / "device_to_datasheet.csv"
# --core: the questions on the columns that identify a part and its layout, answered
# datasheet by datasheet. Page+spare comes first: once it is known, the build can
# often check or calculate the block count itself.
CORE_ORDER = ["page_size_b+oob_size_b", "pages_per_block", "block_count", "id_bytes",
              "cell_type", "bus_width", "vcc", "total_size_b"]

NUMBER_COLUMNS = {
    "vcc_min_v", "vcc_max_v", "vccq_min_v", "vccq_max_v", "page_size_b", "oob_size_b",
    "pages_per_block", "block_count", "planes_per_lun", "luns_per_ce", "ce_count",
    "total_size_b", "total_size_with_oob_b", "onfi_timing_mode", "t_rc_ns", "t_wc_ns",
    "t_r_us", "t_prog_us", "t_bers_ms", "spi_max_clock_mhz", "ecc_bits", "ecc_step_b",
    "min_valid_blocks", "pe_cycles", "nop",
}


# ---------------------------------------------------------------- data
def read_csv(path):
    if not path.exists():
        return [], []
    with open(path, encoding="utf-8", newline="") as f:
        r = csv.DictReader(f)
        return list(r), list(r.fieldnames or [])


def write_csv(path, fields, rows):
    """Write through a temporary file, so a crash never leaves half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, path)


def read_parts():
    """{(vendor, part): row} and the column list, from vendors/*/devices.csv."""
    parts, header = {}, []
    for f in sorted((ROOT / "vendors").glob("*/devices.csv")):
        rows, h = read_csv(f)
        header = header or h
        for r in rows:
            parts[(r["vendor"], r["device_name"])] = r
    return parts, header


def check(column, value):
    """None if the value is acceptable for the column, else what's wrong with it."""
    v = value.strip()
    if not v:
        return None
    if v == "n/a":                      # the column doesn't apply to the part
        return None if column not in ("vendor", "device_name", "interface") else "can't be n/a"
    if column == "vcc":
        return None if re.fullmatch(r"\d+(\.\d+)?\s*-\s*\d+(\.\d+)?", v) else "write min-max, e.g. 2.7-3.6"
    if column == "page_size_b+oob_size_b":
        return None if re.fullmatch(r"\d+\s*\+\s*\d+", v) else "write page+spare, e.g. 2048+64"
    if column == "t_r_us" and ";" in v:
        if not re.fullmatch(r"(\d+(\.\d+)?)?;(\d+(\.\d+)?)?", v) or v == ";":
            return "a number, or the read times with on-chip ECC disabled;enabled (25;60, ;280)"
        return None
    if column in NUMBER_COLUMNS:
        try:
            float(v)
        except ValueError:
            return "a number is expected" + (" (or off;on, e.g. 25;60)" if column == "t_r_us" else "")
    if column == "id_bytes" and not re.fullmatch(r"([0-9A-Fa-f]{2})( [0-9A-Fa-f]{2})*", v):
        return "hex bytes separated by spaces, e.g. EC F1 00 95 40"
    if column == "cell_type" and v not in ("SLC", "MLC", "TLC", "QLC"):
        return "SLC, MLC, TLC or QLC"
    if column == "bus_width" and v not in ("x8", "x16", "x1/x2/x4", "x1", "x8 (octal)"):
        return "x8, x16 or x1/x2/x4"
    return None


def context(datasheet, stated_as, width=2000):
    """The datasheet's text around the first words of `stated_as`."""
    stem = Path(datasheet).stem
    f = CACHE / (stem + ".txt")
    if f.exists():
        t = f.read_text(errors="ignore")
    else:
        try:
            t = subprocess.run(["pdftotext", "-layout", str(ROOT / datasheet), "-"],
                               capture_output=True, text=True, timeout=60).stdout
        except (OSError, subprocess.TimeoutExpired):
            return "(datasheet text not available)"
    flat = " ".join(t.split())
    probe = " ".join(stated_as.split("|")[0].split())
    probe = re.sub(r"^(?:labelled for this part|parameter page|numbering chart|AC table|timing table)[^:]*:\s*",
                   "", probe)
    for n in (60, 40, 25, 15):
        i = flat.find(probe[:n].strip())
        if i >= 0 and n <= len(probe):
            return flat[max(0, i - width // 2):i + width // 2]
    return "(could not find the stated text in the datasheet; open it with o)"


# ---------------------------------------------------------------- app
class App:
    def __init__(self, scr, args):
        self.scr = scr
        self.rows, self.fields = read_csv(STAGE2)
        if not self.rows:
            raise SystemExit(f"nothing to review: {STAGE2} is empty or missing (run build_database.py)")
        self.manual, mf = read_csv(MANUAL)
        self.mfields = mf or MANUAL_FIELDS
        self.parts, self.columns = read_parts()
        self.col_filter, self.vendor_filter = args.column, args.vendor
        self.core = getattr(args, "core", False)
        self.overwrite = getattr(args, "overwrite", False)
        self.only_open = args.open
        self.msg = "? for help"
        self.view = self.visible()
        self.i = 0
        if not self.view:
            raise SystemExit("no rows match the filter")

    # rows shown, after the filters
    def visible(self):
        out = []
        for n, r in enumerate(self.rows):
            if self.col_filter and r["column"] != self.col_filter:
                continue
            if self.vendor_filter and r["vendor"].lower() != self.vendor_filter.lower():
                continue
            if self.only_open and r["value"].strip():
                continue
            if self.core and r["column"] not in CORE_ORDER:
                continue
            out.append(n)
        if self.core:
            out.sort(key=lambda n: core_key(self.rows[n]))
        return out

    def row(self):
        return self.rows[self.view[self.i]]

    def save(self):
        write_csv(STAGE2, self.fields, self.rows)

    def save_manual(self):
        write_csv(MANUAL, self.mfields, self.manual)

    # ------------------------------------------------ drawing
    KEYS = [("→/n", "next"), ("←/p", "back"), ("1-9", "take candidate"), ("e", "edit"),
            ("d", "clear"), ("f", "set any field"), ("o", "open PDF"), ("v", "text around"),
            ("u", "unanswered only"), ("/", "find"), ("g", "go to row"), ("?", "help"), ("q", "quit")]
    PAGER_KEYS = [("↑/↓", "scroll"), ("PgUp/PgDn", "page"), ("q/Esc", "close")]

    def keybar(self, y, keys, pinned=(("?", "help"), ("q", "quit"))):
        """A line of key hints: each key highlighted, then what it does. The pinned keys
        (help, quit) always show at the right end; the others fill the line from the left
        as far as they fit."""
        w = self.scr.getmaxyx()[1]
        self.put(y, 0, " " * (w - 1), curses.A_REVERSE)
        size = lambda k: len(k[0]) + len(k[1]) + 3
        right = w - 1 - sum(size(k) for k in pinned)

        def draw(x, key, what):
            self.put(y, x, key, curses.A_REVERSE | curses.A_BOLD)
            self.put(y, x + len(key) + 1, what, curses.A_REVERSE)

        x = 1
        for key, what in keys:
            if (key, what) in pinned:
                continue
            if x + size((key, what)) > right:
                break
            draw(x, key, what)
            x += size((key, what))
        x = max(x, right)
        for key, what in pinned:
            draw(x, key, what)
            x += size((key, what))

    def put(self, y, x, text, attr=0):
        h, w = self.scr.getmaxyx()
        if 0 <= y < h and x < w:
            self.scr.addnstr(y, x, text, max(0, w - x - 1), attr)

    def wrap(self, y, label, text, attr=0, maxlines=4):
        w = self.scr.getmaxyx()[1]
        lines = textwrap.wrap(text, max(20, w - len(label) - 3)) or [""]
        for k, ln in enumerate(lines[:maxlines]):
            self.put(y + k, 1, (label if k == 0 else " " * len(label)) + ln, attr)
        return y + min(len(lines), maxlines)

    def draw(self):
        s = self.scr
        s.erase()
        h, w = s.getmaxyx()
        r = self.row()
        done = sum(1 for n in self.view if self.rows[n]["value"].strip())
        flt = " ".join(x for x in (self.core and "core columns, by datasheet",
                                   self.col_filter and f"column={self.col_filter}",
                                   self.vendor_filter and f"vendor={self.vendor_filter}",
                                   self.only_open and "unanswered only") if x)
        self.put(0, 0, f" Stage 2 review   row {self.i + 1}/{len(self.view)}   answered {done}"
                       f"   {flt}".ljust(w - 1), curses.A_REVERSE)
        y = 2
        self.put(y, 1, f"{r['vendor']}  ", curses.A_BOLD)
        self.put(y, 3 + len(r["vendor"]), r["device_name"], curses.A_BOLD | curses.A_UNDERLINE)
        y += 1
        page = (r.get("page") or "").strip()
        y = self.wrap(y, "datasheet: ", r["datasheet_file"] + (f"   page {page}" if page else ""), curses.A_DIM, 2)
        y += 1
        self.put(y, 1, "column:    ", 0)
        self.put(y, 12, r["column"], curses.A_BOLD)
        y += 1
        y = self.wrap(y, "reason:    ", r["reason"], 0, 3)
        y += 1
        self.put(y, 1, "candidates:")
        cands = [c.strip() for c in r["candidates"].split(";") if c.strip()]
        for k, c in enumerate(cands[:9]):
            self.put(y + k, 13, f"{k + 1}) {c}", curses.A_BOLD if c == r["value"].strip() else 0)
        y += max(1, min(len(cands), 9)) + 1
        y = self.wrap(y, "stated as: ", r["stated_as"], curses.A_DIM, 4)   # local file only: quotes stay local
        y += 1
        val = r["value"].strip()
        self.put(y, 1, "value:     ")
        self.put(y, 12, val or "(none: the cell stays empty)", curses.A_BOLD if val else curses.A_DIM)
        y += 2
        # the part's other fields, in columns
        part = self.parts.get((r["vendor"], r["device_name"]), {})
        manual = {m["column"]: m["value"] for m in self.manual
                  if (m["vendor"], m["device_name"]) == (r["vendor"], r["device_name"])}
        self.put(y, 1, "this part's fields  (* = set by hand, · = empty; f to set one)", curses.A_DIM)
        y += 1
        cols = [c for c in self.columns if c not in ("vendor", "device_name")]
        cw = 38
        ncol = max(1, (w - 2) // cw)
        for k, c in enumerate(cols):
            v = manual.get(c, part.get(c, ""))
            mark = "*" if c in manual else (" " if v else "·")
            yy, xx = y + k // ncol, 1 + (k % ncol) * cw
            if yy >= h - 3:
                break
            self.put(yy, xx, f"{mark}{c[:17]:17} {v[:cw - 20]}", 0 if v else curses.A_DIM)
        self.keybar(h - 2, self.KEYS)
        self.put(h - 1, 0, (" " + self.msg)[:w - 1].ljust(w - 1))
        s.refresh()

    # ------------------------------------------------ input
    def ask(self, prompt, initial=""):
        """A one-line editor at the bottom: Enter accepts, Esc cancels."""
        s = self.scr
        buf, pos = list(initial), len(initial)
        curses.curs_set(1)
        try:
            while True:
                h, w = s.getmaxyx()
                line = prompt + "".join(buf)
                s.move(h - 1, 0)
                s.clrtoeol()
                s.addnstr(h - 1, 0, line, w - 1, curses.A_REVERSE)
                s.move(h - 1, min(len(prompt) + pos, w - 2))
                k = s.get_wch()
                if k in ("\n", "\r", curses.KEY_ENTER):
                    return "".join(buf)
                if k == "\x1b":
                    return None
                if k in (curses.KEY_BACKSPACE, "\x7f", "\b"):
                    if pos:
                        del buf[pos - 1]
                        pos -= 1
                elif k == curses.KEY_DC:
                    if pos < len(buf):
                        del buf[pos]
                elif k == curses.KEY_LEFT:
                    pos = max(0, pos - 1)
                elif k == curses.KEY_RIGHT:
                    pos = min(len(buf), pos + 1)
                elif k == curses.KEY_HOME or k == "\x01":
                    pos = 0
                elif k == curses.KEY_END or k == "\x05":
                    pos = len(buf)
                elif k == "\x15":                       # Ctrl-U: clear
                    buf, pos = [], 0
                elif isinstance(k, str) and k.isprintable():
                    buf.insert(pos, k)
                    pos += 1
        finally:
            curses.curs_set(0)

    def pager(self, title, text):
        """Scrollable text; q / Esc closes."""
        s = self.scr
        top = 0
        while True:
            h, w = s.getmaxyx()
            lines = []
            for para in text.split("\n"):
                lines += textwrap.wrap(para, w - 4) or [""]
            s.erase()
            self.put(0, 0, f" {title}".ljust(w - 1), curses.A_REVERSE)
            for k, ln in enumerate(lines[top:top + h - 3]):
                self.put(k + 1, 2, ln)
            self.keybar(h - 2, self.PAGER_KEYS, pinned=())
            s.refresh()
            c = s.get_wch()
            if c in ("q", "\x1b"):
                return
            if c == curses.KEY_DOWN:
                top = min(max(0, len(lines) - 1), top + 1)
            elif c == curses.KEY_UP:
                top = max(0, top - 1)
            elif c in (curses.KEY_NPAGE, " "):
                top = min(max(0, len(lines) - 1), top + h - 3)
            elif c == curses.KEY_PPAGE:
                top = max(0, top - (h - 3))

    # ------------------------------------------------ actions
    def set_value(self, value):
        r = self.row()
        bad = check(r["column"], value)
        if bad:
            self.msg = f"not saved: {bad}"
            return False
        r["value"] = value.strip()
        self.save()
        self.msg = (f"saved {r['column']} = {r['value']}" if r["value"] else "cleared") + \
                   "   (run build_database.py to apply)"
        return True

    def set_field(self):
        r = self.row()
        cols = [c for c in self.columns if c not in ("vendor", "device_name")]
        col = self.ask("field (a unique prefix is enough): ", "")
        if col is None:
            return
        col = col.strip()
        match = [c for c in cols if c.startswith(col)]
        if col not in cols:
            if len(match) == 1:
                col = match[0]
            else:
                self.msg = "no such field" if not match else "which one? " + ", ".join(match[:8])
                return
        key = (r["vendor"], r["device_name"])
        old = next((m for m in self.manual if (m["vendor"], m["device_name"], m["column"]) == key + (col,)), None)
        current = old["value"] if old else self.parts.get(key, {}).get(col, "")
        if current and not old and not self.overwrite:
            self.msg = f"{col} already has a value ({current}); start with --overwrite to change it"
            return
        val = self.ask(f"{col} = ", current)
        if val is None:
            return
        bad = check(col, val)
        if bad:
            self.msg = f"not saved: {bad}"
            return
        note = self.ask("note (where it's stated; optional): ", old["note"] if old else "") or ""
        if old:
            if val.strip():
                old["value"], old["note"] = val.strip(), note.strip()
            else:
                self.manual.remove(old)
        elif val.strip():
            self.manual.append({"vendor": r["vendor"], "device_name": r["device_name"], "column": col,
                                "value": val.strip(), "note": note.strip()})
        self.save_manual()
        self.msg = f"saved by hand: {col} = {val.strip() or '(removed)'}   (run build_database.py to apply)"

    def open_datasheet(self):
        f = self.row().get("datasheet_file") or ""
        path = ROOT / f
        if not f or not path.is_file():
            self.msg = f"not found: {path}"
            return
        opener = "open" if sys.platform == "darwin" else "xdg-open"
        try:
            subprocess.Popen([opener, str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
            self.msg = f"opened {path.name}"
        except OSError as e:
            self.msg = f"could not open: {e}"

    def find(self):
        q = self.ask("find part: ")
        if not q:
            return
        q = q.upper()
        n = len(self.view)
        for step in range(1, n + 1):
            k = (self.i + step) % n
            if q in self.rows[self.view[k]]["device_name"].upper():
                self.i = k
                self.msg = f"found {self.rows[self.view[k]]['device_name']}"
                return
        self.msg = "not found"

    def refilter(self):
        cur = self.view[self.i]
        self.view = self.visible()
        if not self.view:
            self.only_open = False
            self.view = self.visible()
            self.msg = "every row is answered; showing all"
        self.i = min(range(len(self.view)), key=lambda k: abs(self.view[k] - cur))

    def run(self):
        curses.curs_set(0)
        self.scr.keypad(True)
        while True:
            self.draw()
            k = self.scr.get_wch()
            if k in ("q", "Q"):
                return
            if k in (curses.KEY_RIGHT, "n", " ", curses.KEY_DOWN):
                self.i = min(len(self.view) - 1, self.i + 1)
                self.msg = "last row" if self.i == len(self.view) - 1 else "? for help"
            elif k in (curses.KEY_LEFT, "p", curses.KEY_UP):
                self.i = max(0, self.i - 1)
            elif isinstance(k, str) and k in "123456789":
                cands = [c.strip() for c in self.row()["candidates"].split(";") if c.strip()]
                if int(k) <= len(cands):
                    if self.set_value(cands[int(k) - 1]) and self.only_open:
                        self.refilter()
                else:
                    self.msg = "no such candidate"
            elif k == "e":
                v = self.ask(f"{self.row()['column']} = ", self.row()["value"])
                if v is not None and self.set_value(v) and self.only_open:
                    self.refilter()
            elif k == "d":
                self.set_value("")
            elif k == "f":
                self.set_field()
            elif k == "o":
                self.open_datasheet()
            elif k == "v":
                r = self.row()
                self.pager(f"{Path(r['datasheet_file']).name}", context(r["datasheet_file"], r["stated_as"]))
            elif k == "u":
                self.only_open = not self.only_open
                self.refilter()
                self.msg = "only rows without an answer" if self.only_open else "all rows"
            elif k == "/":
                self.find()
            elif k == "g":
                v = self.ask("go to row: ")
                if v and v.isdigit():
                    self.i = max(0, min(len(self.view) - 1, int(v) - 1))
            elif k == "?":
                self.pager("help", __doc__)
            elif k == curses.KEY_RESIZE:
                pass


class PartsApp(App):
    """Overwrite mode: one screen per part, every field with where it came from."""

    KEYS = [("→/n", "next part"), ("←/p", "back"), ("f", "change a field"), ("o", "open PDF"),
            ("/", "find"), ("g", "go to part"), ("?", "help"), ("q", "quit")]

    def __init__(self, scr, args):
        self.scr = scr
        self.rows, self.fields = [], []
        self.manual, mf = read_csv(MANUAL)
        self.mfields = mf or MANUAL_FIELDS
        self.parts, self.columns = read_parts()
        self.overwrite = True
        self.only_open = False
        self.msg = "overwrite mode: f changes any field   ? for help"
        prefix = re.sub(r"[^A-Z0-9]", "", (args.part or "").upper())
        self.keys = sorted(k for k in self.parts
                           if (not args.vendor or k[0].lower() == args.vendor.lower())
                           and re.sub(r"[^A-Z0-9]", "", k[1].upper()).startswith(prefix))
        if not self.keys:
            raise SystemExit("no parts match the filter")
        self.view = list(range(len(self.keys)))
        self.i = 0
        ds, _ = read_csv(DATASHEETS)
        self.datasheet = {(r["vendor"], r["device_name"]): r["datasheet_file"] for r in ds}
        prov, _ = read_csv(PROVENANCE)
        self.where = {(r["vendor"], r["device_name"], r["column"]): r for r in prov}

    def key(self):
        return self.keys[self.view[self.i]]

    def row(self):
        """What the shared actions need: the part, and its datasheet."""
        v, p = self.key()
        return {"vendor": v, "device_name": p, "datasheet_file": self.datasheet.get((v, p), "")}

    def origin(self, k, col, manual):
        if col in manual:
            return "set by hand"
        e = self.where.get(k + (col,))
        if not e:
            return "vendor source" if self.parts[k].get(col) else ""
        page = f" p.{e['page']}" if e.get("page") else ""
        return ("calculated" if e["datasheet_file"] == "calculated" else "datasheet" + page) + ": " + e["rule"]

    def draw(self):
        s = self.scr
        s.erase()
        h, w = s.getmaxyx()
        k = self.key()
        part = self.parts[k]
        manual = {m["column"]: m["value"] for m in self.manual if (m["vendor"], m["device_name"]) == k}
        self.put(0, 0, f" Parts (overwrite mode)   part {self.i + 1}/{len(self.view)}".ljust(w - 1), curses.A_REVERSE)
        self.put(2, 1, f"{k[0]}  ", curses.A_BOLD)
        self.put(2, 3 + len(k[0]), k[1], curses.A_BOLD | curses.A_UNDERLINE)
        y = self.wrap(3, "datasheet: ", self.datasheet.get(k, "(none)"), curses.A_DIM, 2) + 1
        self.put(y, 1, "field                  value                   from   (* = set by hand; f to change)", curses.A_DIM)
        y += 1
        for col in (c for c in self.columns if c not in ("vendor", "device_name")):
            if y >= h - 2:
                break
            v = manual.get(col, part.get(col, ""))
            mark = "*" if col in manual else " "
            self.put(y, 1, f"{mark}{col[:21]:21}  {v[:22]:22}", 0 if v else curses.A_DIM)
            self.put(y, 48, self.origin(k, col, manual)[:max(0, w - 50)], curses.A_DIM)
            y += 1
        self.keybar(h - 2, self.KEYS)
        self.put(h - 1, 0, (" " + self.msg)[:w - 1].ljust(w - 1))
        s.refresh()

    def find(self):
        q = self.ask("find part: ")
        if not q:
            return
        q = q.upper()
        for step in range(1, len(self.view) + 1):
            j = (self.i + step) % len(self.view)
            if q in self.keys[self.view[j]][1].upper():
                self.i = j
                self.msg = f"found {self.keys[self.view[j]][1]}"
                return
        self.msg = "not found"

    def run(self):
        curses.curs_set(0)
        self.scr.keypad(True)
        while True:
            self.draw()
            c = self.scr.get_wch()
            if c in ("q", "Q"):
                return
            if c in (curses.KEY_RIGHT, "n", " ", curses.KEY_NPAGE):
                self.i = min(len(self.view) - 1, self.i + 1)
            elif c in (curses.KEY_LEFT, "p", curses.KEY_PPAGE):
                self.i = max(0, self.i - 1)
            elif c == "f":
                self.set_field()
            elif c == "o":
                self.open_datasheet()
            elif c == "/":
                self.find()
            elif c == "g":
                v = self.ask("go to part: ")
                if v and v.isdigit():
                    self.i = max(0, min(len(self.view) - 1, int(v) - 1))
            elif c == "?":
                self.pager("help", __doc__)


def core_key(r):
    """Order of the --core rows: datasheet, then part, then column (page+spare first)."""
    return (r["datasheet_file"], r["vendor"].lower(), r["device_name"], CORE_ORDER.index(r["column"]))


def list_core(args):
    """--core --list: the core questions per datasheet, without the screen interface."""
    rows, _ = read_csv(STAGE2)
    rows = [r for r in rows if r["column"] in CORE_ORDER
            and (not args.vendor or r["vendor"].lower() == args.vendor.lower())
            and (not args.open or not r["value"].strip())]
    rows.sort(key=core_key)
    last = None
    for r in rows:
        if r["datasheet_file"] != last:
            last = r["datasheet_file"]
            n = sum(1 for x in rows if x["datasheet_file"] == last)
            print(f"\n{last}  ({n} question{'s' if n > 1 else ''})")
        mark = "answered: " + r["value"] if r["value"].strip() else "candidates: " + r["candidates"][:60]
        print(f"  {r['vendor']} {r['device_name']:28s} {r['column']:24s} {mark}")
    nds = len({r["datasheet_file"] for r in rows})
    print(f"\n{len(rows)} core questions in {nds} datasheets, "
          f"{sum(1 for r in rows if r['value'].strip())} answered")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--column", help="only rows of this column (e.g. t_r_us, vcc)")
    ap.add_argument("--vendor", help="only rows of this vendor")
    ap.add_argument("--open", action="store_true", help="only rows without an answer")
    ap.add_argument("--overwrite", action="store_true",
                    help="browse the parts and change any field, including values already filled")
    ap.add_argument("--part", help="with --overwrite: only parts whose number starts with this")
    ap.add_argument("--core", action="store_true",
                    help="only the core columns (ID, geometry, cell type, width, Vcc), grouped by datasheet")
    ap.add_argument("--list", action="store_true", help="with --core: print the rows per datasheet and exit")
    args = ap.parse_args()
    if args.part and not args.overwrite:
        ap.error("--part is for --overwrite mode")
    if args.list and not args.core:
        ap.error("--list is for --core")
    if args.core and (args.overwrite or args.column):
        ap.error("--core can't be combined with --overwrite or --column")
    if args.list:
        list_core(args)
        return
    os.environ.setdefault("ESCDELAY", "25")
    curses.wrapper(lambda scr: (PartsApp if args.overwrite else App)(scr, args).run())


if __name__ == "__main__":
    main()
