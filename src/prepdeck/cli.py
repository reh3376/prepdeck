"""prepdeck: build offline, single-file prep books and slide decks from Markdown and TOML sources.

    prepdeck new <slug>        scaffold books/<slug>/ that builds with no edits
    prepdeck check <slug>      validate the sources (BLD-C01 to C12)
    prepdeck build <slug>      check, then compile to dist/<slug>/
    prepdeck serve <slug>      build, then run the built serve.py
    prepdeck test <slug>       build, then server tests and the jsdom smoke run
    prepdeck pack <slug>       build, test, zip; --to DIR (or deliver_to) copies it
    prepdeck share <slug>      write dist/<slug>-share/, a copy safe to send
    prepdeck selftest          check fixtures (T-40) and build determinism (T-41, T-42)
    prepdeck new <slug> --deck scaffold a presentation in decks/<slug>/

Every command takes a book slug (books/<slug>/) or a deck slug (decks/<slug>/, see deck.py).
The workspace root holds books/, decks/ and dist/. It is --root, else $PREPDECK_HOME, else the current
folder. A template/ folder in the root, if present, overrides the template that ships with prepdeck.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import os
import queue
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from markdown_it import MarkdownIt

from prepdeck import __version__

PKG = Path(__file__).resolve().parent


def tpl_dir(root: Path) -> Path:
    """The template folder: root/template if the workspace has one, else the one that ships with prepdeck."""
    own = root / "template"
    return own if own.is_dir() else PKG / "template"


# ----------------------------------------------------------------------------- constants

ID_RE = re.compile(r"^[A-Za-z0-9-]{1,80}$")
KEY_RE = re.compile(r"^[a-z0-9-]{3,40}$")
MAP_ID_RE = re.compile(r"^[a-z]{1,40}$")
STAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}\.\d+$")
NOTE_NAME = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{4}_n-[a-z0-9-]{1,40}\.md$")
CHIP_KEY_RE = re.compile(r"^[a-z0-9-]{1,40}$")
TIME_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
CONTAINERS = ("say", "q", "guard", "big", "tagline", "formula")
RESERVED = {"home", "drill", "ask", "fun", "book", "notes", "glossary"}
# BLD-C12: an acronym-looking word (two or more capitals); these never need a glossary entry
# A hyphen and a short number belong to the acronym (GLP-1, COVID-19), so a glossary term can be written that way.
ACRONYM_RE = re.compile(r"\b[A-Z][A-Z0-9&]{1,9}(?:-[0-9]{1,3})?s?\b")
# Fiscal, calendar and model years (FY2026, FY26, CY2025, MY2027) look like acronyms but never need a glossary entry.
YEAR_CODE_RE = re.compile(r"(?:FY|CY|MY)(?:[0-9]{2}|[0-9]{4})s?")
DEFAULT_GLOSSARY_IGNORE = ["AM", "PM", "ET", "CT", "MT", "PT", "OK", "US", "USA", "ID"]
NO_FONTS = b"/* No IBM Plex fonts were bundled with this build; the book uses system fonts. */\n"
MARK_START = "<!-- ======================= CONTENT START ======================= -->"
MARK_END = "<!-- ======================= CONTENT END ========================= -->"
CONFIG_RE = re.compile(r'(<script type="application/json" id="book-config">)(.*?)(</script>)', re.DOTALL)
OLD_CONFIG_RE = re.compile(r'(<script type="application/json" id="config">)(.*?)(</script>)', re.DOTALL)
PRIVATE_SENTENCE = "Cards with an amber edge are private and never go on screen."
DEFAULT_TYPES = [
    ["question", "Question"],
    ["answer", "Answer heard"],
    ["action", "Action"],
    ["decision", "Decision"],
    ["risk", "Risk"],
]
INDEX_WARN_BYTES = 400 * 1024
ZIP_WARN_BYTES = 1024 * 1024
PACKAGE_FILES = ["index.html", "assets/fonts.css", "assets/fonts/OFL.txt", "notes/README.md", "serve.py", "README.md"]
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
US_ZONE_SHORT = {
    "EST": "ET",
    "EDT": "ET",
    "CST": "CT",
    "CDT": "CT",
    "MST": "MT",
    "MDT": "MT",
    "PST": "PT",
    "PDT": "PT",
    "AKST": "AKT",
    "AKDT": "AKT",
    "HST": "HT",
}
CHECK_NAMES = {
    "SRC": "source format",
    "TPL": "template",
    "BLD-C01": "ids",
    "BLD-C02": "storage key",
    "BLD-C03": "columns and map slots",
    "BLD-C04": "links",
    "BLD-C05": "private material in maps",
    "BLD-C06": "remote resources and scripts",
    "BLD-C07": "map shape",
    "BLD-C08": "drill and ask",
    "BLD-C09": "forbidden phrases",
    "BLD-C10": "output size",
    "BLD-C11": "glossary",
    "BLD-C12": "glossary coverage",
}


# ----------------------------------------------------------------------------- findings


@dataclass
class Finding:
    check: str
    severity: str  # "error" | "warning"
    file: Path | None
    line: int
    msg: str


class Report:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.items: list[Finding] = []

    def err(self, check: str, file: Path | None, line: int, msg: str) -> None:
        self.items.append(Finding(check, "error", file, line, msg))

    def warn(self, check: str, file: Path | None, line: int, msg: str) -> None:
        self.items.append(Finding(check, "warning", file, line, msg))

    @property
    def errors(self) -> list[Finding]:
        return [f for f in self.items if f.severity == "error"]

    @property
    def warnings(self) -> list[Finding]:
        return [f for f in self.items if f.severity == "warning"]

    def where(self, f: Finding) -> str:
        if f.file is None:
            return "-"
        try:
            p = f.file.resolve().relative_to(self.root.resolve())
        except ValueError:
            p = f.file
        return f"{p}:{f.line}" if f.line else str(p)

    def print(self, out=None) -> None:
        out = out or sys.stdout  # looked up at call time, so redirected output (and pytest) sees the report
        seen: set[tuple] = set()
        for f in self.items:
            k = (f.check, f.severity, str(f.file), f.line, f.msg)
            if k in seen:
                continue
            seen.add(k)
            print(f"{f.severity:7} {f.check:8} {self.where(f)}: {f.msg}", file=out)
        print(f"{len(self.errors)} error(s), {len(self.warnings)} warning(s)", file=out)


def line_of(text: str, needle: str, start: int = 1, default: int | None = None) -> int:
    """1-based line of the first line at or after `start` containing `needle` (case-insensitive)."""
    low = needle.lower()
    for i, ln in enumerate(text.splitlines()[start - 1 :], start):
        if low in ln.lower():
            return i
    return default if default is not None else start


# ----------------------------------------------------------------------------- markdown


@dataclass
class Block:
    kind: str
    html: str
    line: int


@dataclass
class Rendered:
    html: str
    blocks: list[Block]


_MD = MarkdownIt("commonmark", {"html": True}).enable("table")
FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
OPEN_RE = re.compile(r"^:::\s*([A-Za-z][\w-]*)\s*$")
CLOSE_RE = re.compile(r"^:::\s*$")


def render_md(text: str, rep: Report, file: Path, line0: int) -> Rendered:
    """Render Markdown with ::: containers. line0 is the file line of the body's first line."""
    out: list[str] = []
    blocks: list[Block] = []
    buf: list[str] = []
    inner: list[str] = []
    kind: str | None = None
    kind_line = 0
    fence: str | None = None

    def flush_plain() -> None:
        if buf:
            out.append(_MD.render("\n".join(buf) + "\n"))
            buf.clear()

    for i, ln in enumerate(text.splitlines()):
        here = line0 + i
        fm = FENCE_RE.match(ln)
        if fence is not None:
            (inner if kind else buf).append(ln)
            if fm and fm.group(1)[0] == fence[0] and len(fm.group(1)) >= len(fence):
                fence = None
            continue
        if fm:
            fence = fm.group(1)
            (inner if kind else buf).append(ln)
            continue
        if kind is None:
            m = OPEN_RE.match(ln)
            if m:
                name = m.group(1)
                if name not in CONTAINERS:
                    rep.err("SRC", file, here, f"unknown container `::: {name}` (use {', '.join(CONTAINERS)})")
                flush_plain()
                kind, kind_line = name, here
                continue
            if CLOSE_RE.match(ln):
                rep.err("SRC", file, here, "`:::` closes no open container")
                continue
            buf.append(ln)
        else:
            if CLOSE_RE.match(ln):
                body = _MD.render("\n".join(inner) + "\n")
                cls = kind if kind in CONTAINERS else "say"
                out.append(f'<div class="{cls}">\n{body}</div>\n')
                blocks.append(Block(kind, body, kind_line))
                inner.clear()
                kind = None
                continue
            if OPEN_RE.match(ln):
                rep.err("SRC", file, here, f"containers do not nest; close `::: {kind}` (line {kind_line}) first")
                continue
            inner.append(ln)
    if kind is not None:
        rep.err("SRC", file, kind_line, f"`::: {kind}` is never closed with `:::`")
        out.append(f'<div class="{kind}">\n{_MD.render(chr(10).join(inner) + chr(10))}</div>\n')
        blocks.append(Block(kind, "", kind_line))
    flush_plain()
    return Rendered("".join(out).strip(), blocks)


TAG_RE = re.compile(r"<[^>]+>")


def plain(h: str) -> str:
    return html.unescape(TAG_RE.sub(" ", h))


def attr(s: str) -> str:
    return html.escape(s, quote=True)


def txt(s: str) -> str:
    return html.escape(s, quote=False)


# ----------------------------------------------------------------------------- source model


@dataclass
class Section:
    id: str
    column: str
    title: str
    summary: str
    private: bool
    share: bool
    order: float
    path: Path
    line: int
    src: str
    r: Rendered


@dataclass
class Story:
    id: str
    label: str
    title: str
    summary: str
    order: float
    path: Path
    line: int
    src: str
    r: Rendered


@dataclass
class Part:
    id: str
    map: str
    eyebrow: str
    title: str
    private: bool
    path: Path
    line: int
    src: str
    r: Rendered


@dataclass
class Slot:
    part: str
    label: str
    title: str
    text: str
    line: int


@dataclass
class MapCol:
    heading: str
    description: str
    width: int
    grid: int
    slots: list[Slot]
    line: int


@dataclass
class MapDef:
    id: str
    label: str
    order: float
    title: str
    subtitle: str
    layout: str
    sources: str
    summary: str
    cascade: list[tuple[str, str]]
    heading: str
    description: str
    seq: list[Slot]
    supporting: list[Slot]
    cols: list[MapCol]
    path: Path
    src: str
    raw: dict

    def slots(self) -> list[Slot]:
        if self.layout == "columns":
            return [s for c in self.cols for s in c.slots]
        return self.seq + self.supporting


@dataclass
class Card:
    category: str
    question: str
    r: Rendered
    line: int


@dataclass
class GlossTerm:
    term: str
    full: str
    definition: str
    line: int


@dataclass
class AskGroup:
    title: str
    questions: list[str]
    line: int


@dataclass
class Book:
    slug: str
    dir: Path
    toml_path: Path
    toml_src: str
    raw: dict
    key: str = ""
    brand: str = ""
    title: str = ""
    default_theme: str = "dark"
    fun: str = "koi"
    deliver_to: str = ""
    event: dict = field(default_factory=dict)
    columns: list[dict] = field(default_factory=list)
    ref_title: str = "Reference"
    ref_subtitle: str = ""
    note_types: list[list[str]] = field(default_factory=list)
    speakers: list[list[str]] = field(default_factory=list)
    forbidden: list[str] = field(default_factory=list)
    forbidden_scope: str = "presentable"
    links: list[dict] = field(default_factory=list)
    ask_title: str = "Questions to ask them"
    export_title: str = ""
    sections: list[Section] = field(default_factory=list)
    stories: list[Story] = field(default_factory=list)
    maps: list[MapDef] = field(default_factory=list)
    parts: list[Part] = field(default_factory=list)
    drill: list[Card] = field(default_factory=list)
    ask: list[AskGroup] = field(default_factory=list)
    drill_path: Path | None = None
    ask_path: Path | None = None
    glossary: list[GlossTerm] = field(default_factory=list)
    glossary_path: Path | None = None
    glossary_src: str = ""
    glossary_ignore: list[str] = field(default_factory=list)


def read_toml(path: Path, rep: Report) -> tuple[dict, str] | None:
    try:
        src = path.read_text(encoding="utf-8")
    except OSError as e:
        rep.err("SRC", path, 0, f"cannot read: {e}")
        return None
    try:
        return tomllib.loads(src), src
    except tomllib.TOMLDecodeError as e:
        m = re.search(r"line (\d+)", str(e))
        rep.err("SRC", path, int(m.group(1)) if m else 0, f"TOML error: {e}")
        return None


def read_front(path: Path, rep: Report) -> tuple[dict, str, str, int] | None:
    """Return (front matter, body, whole file, body's first line)."""
    src = path.read_text(encoding="utf-8")
    lines = src.splitlines()
    if not lines or lines[0].strip() != "+++":
        rep.err("SRC", path, 1, "file must start with TOML front matter between `+++` lines")
        return None
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "+++")
    except StopIteration:
        rep.err("SRC", path, 1, "front matter is never closed with `+++`")
        return None
    try:
        meta = tomllib.loads("\n".join(lines[1:end]))
    except tomllib.TOMLDecodeError as e:
        m = re.search(r"line (\d+)", str(e))
        rep.err("SRC", path, (int(m.group(1)) + 1) if m else 1, f"front matter TOML error: {e}")
        return None
    return meta, "\n".join(lines[end + 1 :]), src, end + 2


class Fields:
    """Typed access to a TOML table with findings for missing, mistyped and unknown keys."""

    def __init__(self, d: Any, rep: Report, path: Path, line: int, what: str, allowed: set[str]) -> None:
        self.d = d if isinstance(d, dict) else {}
        self.rep, self.path, self.line, self.what = rep, path, line, what
        if not isinstance(d, dict):
            rep.err("SRC", path, line, f"{what} must be a table")
        for k in self.d:
            if k not in allowed:
                rep.warn("SRC", path, line, f"{what}: unknown key `{k}` (ignored)")

    def get(self, key: str, typ: type | tuple, default: Any = None, required: bool = False) -> Any:
        if key not in self.d:
            if required:
                self.rep.err("SRC", self.path, self.line, f"{self.what}: missing `{key}`")
            return default
        v = self.d[key]
        if typ is float and isinstance(v, int) and not isinstance(v, bool):
            return float(v)
        if not isinstance(v, typ) or (typ is int and isinstance(v, bool)):
            name = typ.__name__ if isinstance(typ, type) else "/".join(t.__name__ for t in typ)
            self.rep.err("SRC", self.path, self.line, f"{self.what}: `{key}` must be {name}")
            return default
        return v

    def text(self, key: str, default: str = "", required: bool = False) -> str:
        v = self.get(key, str, default, required)
        if required and isinstance(v, str) and not v.strip():
            self.rep.err("SRC", self.path, self.line, f"{self.what}: `{key}` is empty")
        return v.strip() if isinstance(v, str) else default


def str_pairs(v: Any, rep: Report, path: Path, line: int, what: str) -> list[list[str]] | None:
    if not isinstance(v, list) or not all(
        isinstance(p, list) and len(p) == 2 and all(isinstance(x, str) for x in p) for p in v
    ):
        rep.err("SRC", path, line, f"{what} must be a list of [key, label] pairs")
        return None
    bad = [p[0] for p in v if not CHIP_KEY_RE.match(p[0])]
    if bad:
        rep.err("SRC", path, line, f"{what}: keys must match [a-z0-9-]: {', '.join(bad)}")
    keys = [p[0] for p in v]
    if len(set(keys)) != len(keys):
        rep.err("SRC", path, line, f"{what}: keys must be unique")
    return v


def default_speakers(attendees: list[str]) -> list[list[str]]:
    out: list[list[str]] = []
    used = {"me", "other"}
    for a in attendees:
        first = a.split()[0] if a.split() else a
        k = re.sub(r"[^a-z0-9-]", "", first.lower()) or "guest"
        base, n = k, 2
        while k in used:
            k, n = f"{base}-{n}", n + 1
        used.add(k)
        out.append([k, first])
    return out + [["me", "Me"], ["other", "Other"]]


def load_book(root: Path, slug: str, rep: Report) -> Book | None:
    bdir = root / "books" / slug
    tpath = bdir / "book.toml"
    if not tpath.is_file():
        rep.err("SRC", tpath, 0, f"no book.toml for `{slug}` (create one with `prepdeck new {slug}`)")
        return None
    got = read_toml(tpath, rep)
    if got is None:
        return None
    raw, src = got
    b = Book(slug=slug, dir=bdir, toml_path=tpath, toml_src=src, raw=raw)
    allowed = {
        "slug",
        "key",
        "brand",
        "title",
        "default_theme",
        "fun",
        "deliver_to",
        "event",
        "columns",
        "reference",
        "notes",
        "lint",
        "links",
        "ask_title",
        "export_title",
    }
    f = Fields(raw, rep, tpath, 1, "book.toml", allowed)
    if f.text("slug", slug) != slug:
        rep.err("SRC", tpath, line_of(src, "slug"), f"slug must equal the folder name `{slug}`")
    b.key = f.text("key", required=True)
    if b.key and not KEY_RE.match(b.key):
        rep.err("BLD-C02", tpath, line_of(src, "key"), f"key `{b.key}` must match ^[a-z0-9-]{{3,40}}$")
    b.brand = f.text("brand", required=True)
    b.title = f.text("title") or f"{b.brand} · prep book"
    b.default_theme = f.text("default_theme", "dark")
    if b.default_theme not in ("dark", "light"):
        rep.err("SRC", tpath, line_of(src, "default_theme"), "default_theme must be `dark` or `light`")
    b.fun = f.text("fun", "koi")
    if b.fun not in ("koi", "none"):
        rep.err("SRC", tpath, line_of(src, "fun"), "fun must be `koi` or `none`")
    b.deliver_to = f.text("deliver_to")
    b.ask_title = f.text("ask_title") or "Questions to ask them"
    b.export_title = f.text("export_title") or f"{b.brand} notes"

    # [event]
    eline = line_of(src, "[event]")
    ev = Fields(
        raw.get("event", {}),
        rep,
        tpath,
        eline,
        "[event]",
        {"date", "start", "end", "tz", "medium", "place", "attendees", "line", "share_line"},
    )
    if "event" not in raw:
        rep.err("SRC", tpath, 1, "missing [event] table")
    d = ev.get("date", (dt.date, str), required=True)
    if isinstance(d, str):
        try:
            d = dt.date.fromisoformat(d)
        except ValueError:
            rep.err("SRC", tpath, eline, "[event] date must be YYYY-MM-DD")
            d = None
    if isinstance(d, dt.datetime):
        d = d.date()
    start, end = ev.text("start", required=True), ev.text("end", required=True)
    for k, v in (("start", start), ("end", end)):
        if v and not TIME_RE.match(v):
            rep.err("SRC", tpath, line_of(src, k, eline), f"[event] {k} must be HH:MM (24-hour)")
    tz = ev.text("tz", required=True)
    try:
        if tz:
            ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError):
        rep.err("SRC", tpath, line_of(src, "tz", eline), f"[event] tz `{tz}` is not an IANA time zone")
    att = ev.get("attendees", list, [])
    if not all(isinstance(a, str) and a.strip() for a in att):
        rep.err("SRC", tpath, line_of(src, "attendees", eline), "[event] attendees must be names")
        att = []
    b.event = {
        "date": d,
        "start": start,
        "end": end,
        "tz": tz,
        "medium": ev.text("medium"),
        "place": ev.text("place"),
        "attendees": [a.strip() for a in att],
        "line": ev.text("line"),
        "share_line": ev.text("share_line"),
    }

    # [[columns]]
    cols = raw.get("columns", [])
    cline = line_of(src, "[[columns]]")
    if not isinstance(cols, list) or not (2 <= len(cols) <= 5):
        rep.err("SRC", tpath, cline, "book.toml needs 2 to 5 [[columns]]")
        cols = cols if isinstance(cols, list) else []
    for c in cols:
        ln = line_of(src, f'"{c.get("id", "")}"', cline) if isinstance(c, dict) else cline
        cf = Fields(c, rep, tpath, ln, "[[columns]]", {"id", "title", "subtitle"})
        cid = cf.text("id", required=True)
        if cid and (not re.match(r"^[a-z0-9-]{1,40}$", cid) or cid in ("ref", "story")):
            rep.err("SRC", tpath, ln, f"column id `{cid}` must match [a-z0-9-] and not be `ref` or `story`")
        b.columns.append({"id": cid, "title": cf.text("title", required=True), "subtitle": cf.text("subtitle")})
    ids = [c["id"] for c in b.columns]
    if len(set(ids)) != len(ids):
        rep.err("SRC", tpath, cline, "column ids must be unique")

    rf = Fields(raw.get("reference", {}), rep, tpath, line_of(src, "[reference]"), "[reference]", {"title", "subtitle"})
    b.ref_title = rf.text("title") or "Reference"
    b.ref_subtitle = rf.text("subtitle")

    nline = line_of(src, "[notes]")
    nf = Fields(raw.get("notes", {}), rep, tpath, nline, "[notes]", {"types", "speakers"})
    b.note_types = DEFAULT_TYPES
    if "types" in nf.d:
        b.note_types = str_pairs(nf.d["types"], rep, tpath, line_of(src, "types", nline), "[notes] types") or []
    b.speakers = default_speakers(b.event["attendees"])
    if "speakers" in nf.d:
        b.speakers = str_pairs(nf.d["speakers"], rep, tpath, line_of(src, "speakers", nline), "[notes] speakers") or []

    lf = Fields(
        raw.get("lint", {}),
        rep,
        tpath,
        line_of(src, "[lint]"),
        "[lint]",
        {"forbidden", "forbidden_scope", "glossary_ignore"},
    )
    fb = lf.get("forbidden", list, [])
    b.forbidden = [w for w in fb if isinstance(w, str) and w.strip()]
    gi = lf.get("glossary_ignore", list, DEFAULT_GLOSSARY_IGNORE)
    if not all(isinstance(w, str) for w in gi):
        rep.err("SRC", tpath, line_of(src, "glossary_ignore"), "[lint] glossary_ignore must be a list of words")
    b.glossary_ignore = [w.strip() for w in gi if isinstance(w, str) and w.strip()]
    b.forbidden_scope = lf.text("forbidden_scope", "presentable")
    if b.forbidden_scope not in ("presentable", "all"):
        rep.err("SRC", tpath, line_of(src, "forbidden_scope"), "forbidden_scope must be `presentable` or `all`")

    links = raw.get("links", [])
    lline = line_of(src, "[[links]]")
    if not isinstance(links, list):
        rep.err("SRC", tpath, lline, "[[links]] must be an array of tables")
        links = []
    for lk in links:
        ln = line_of(src, str(lk.get("href", "")) or "[[links]]", lline) if isinstance(lk, dict) else lline
        lf2 = Fields(lk, rep, tpath, ln, "[[links]]", {"label", "href"})
        b.links.append({"label": lf2.text("label", required=True), "href": lf2.text("href", required=True)})

    load_content(b, rep)
    return b


def sort_key(order: float, path: Path) -> tuple[float, str]:
    return (order, path.name)


def load_content(b: Book, rep: Report) -> None:
    c = b.dir / "content"
    secs = []
    for p in sorted((c / "sections").glob("*.md")):
        got = read_front(p, rep)
        if got is None:
            continue
        meta, body, src, bl = got
        f = Fields(meta, rep, p, 2, "section", {"id", "column", "title", "summary", "private", "order", "share"})
        sid = f.text("id", required=True)
        secs.append(
            Section(
                id=sid,
                column=f.text("column", required=True),
                title=f.text("title", required=True),
                summary=f.text("summary"),
                private=bool(f.get("private", bool, False)),
                share=bool(f.get("share", bool, False)),
                order=f.get("order", float, 0.0),
                path=p,
                line=line_of(src, "id", 1, 2),
                src=src,
                r=render_md(body, rep, p, bl),
            )
        )
    col_rank = {cc["id"]: i for i, cc in enumerate(b.columns)}
    col_rank["ref"] = len(col_rank)
    b.sections = sorted(secs, key=lambda s: (col_rank.get(s.column, 99), *sort_key(s.order, s.path)))

    for p in sorted((c / "stories").glob("*.md")):
        got = read_front(p, rep)
        if got is None:
            continue
        meta, body, src, bl = got
        f = Fields(meta, rep, p, 2, "story", {"id", "label", "title", "summary", "order"})
        b.stories.append(
            Story(
                id=f.text("id", required=True),
                label=f.text("label"),
                title=f.text("title", required=True),
                summary=f.text("summary"),
                order=f.get("order", float, 0.0),
                path=p,
                line=line_of(src, "id", 1, 2),
                src=src,
                r=render_md(body, rep, p, bl),
            )
        )
    b.stories.sort(key=lambda s: sort_key(s.order, s.path))
    for i, s in enumerate(b.stories):
        if not s.label:
            s.label = f"Story {chr(65 + i) if i < 26 else i + 1}"

    maps = []
    for p in sorted((c / "maps").glob("*.toml")):
        m = load_map(p, rep)
        if m:
            maps.append(m)
    b.maps = sorted(maps, key=lambda m: sort_key(m.order, m.path))

    for p in sorted((c / "parts").glob("*.md")):
        got = read_front(p, rep)
        if got is None:
            continue
        meta, body, src, bl = got
        f = Fields(meta, rep, p, 2, "part", {"id", "map", "eyebrow", "title", "private", "order"})
        pid = f.text("id", required=True)
        b.parts.append(
            Part(
                id=pid,
                map=f.text("map", required=pid != "sources"),
                eyebrow=f.text("eyebrow"),
                title=f.text("title", required=True),
                private=bool(meta.get("private", False)),
                path=p,
                line=line_of(src, "id", 1, 2),
                src=src,
                r=render_md(body, rep, p, bl),
            )
        )

    dp = c / "drill.toml"
    if dp.is_file():
        b.drill_path = dp
        got = read_toml(dp, rep)
        if got:
            raw, src = got
            Fields(raw, rep, dp, 1, "drill.toml", {"card"})
            cards = raw.get("card", [])
            if not isinstance(cards, list):
                rep.err("SRC", dp, 1, "drill.toml: use [[card]] tables")
                cards = []
            pos = 1
            for cd in cards:
                ln = line_of(src, "[[card]]", pos)
                pos = ln + 1
                f = Fields(cd, rep, dp, ln, "[[card]]", {"category", "question", "answer"})
                cat, q, a = (f.text("category"), f.text("question"), f.get("answer", str, ""))
                missing = [k for k, v in (("category", cat), ("question", q), ("answer", a.strip())) if not v]
                if missing:
                    rep.err("BLD-C08", dp, ln, f"drill card is missing {', '.join(missing)}")
                aline = line_of(src, "answer", ln)
                b.drill.append(Card(cat, q, render_md(a, rep, dp, aline + 1 if '"""' in src else aline), ln))

    ap = c / "ask.toml"
    if ap.is_file():
        b.ask_path = ap
        got = read_toml(ap, rep)
        if got:
            raw, src = got
            f = Fields(raw, rep, ap, 1, "ask.toml", {"group", "title"})
            if f.text("title"):
                b.ask_title = f.text("title")
            groups = raw.get("group", [])
            if not isinstance(groups, list):
                rep.err("SRC", ap, 1, "ask.toml: use [[group]] tables")
                groups = []
            pos = 1
            for g in groups:
                ln = line_of(src, "[[group]]", pos)
                pos = ln + 1
                gf = Fields(g, rep, ap, ln, "[[group]]", {"title", "questions"})
                title = gf.text("title")
                qs = gf.get("questions", list, [])
                qs = [q.strip() for q in qs if isinstance(q, str) and q.strip()]
                if not title:
                    rep.err("BLD-C08", ap, ln, "ask group has no title")
                if not qs:
                    rep.err("BLD-C08", ap, ln, f"ask group `{title}` has no questions")
                b.ask.append(AskGroup(title, qs, ln))

    gp = c / "glossary.toml"
    if gp.is_file():
        b.glossary_path = gp
        got = read_toml(gp, rep)
        if got:
            raw, src = got
            b.glossary_src = src
            Fields(raw, rep, gp, 1, "glossary.toml", {"term"})
            terms = raw.get("term", [])
            if not isinstance(terms, list):
                rep.err("SRC", gp, 1, "glossary.toml: use [[term]] tables")
                terms = []
            pos = 1
            for t in terms:
                ln = line_of(src, "[[term]]", pos)
                pos = ln + 1
                f = Fields(t, rep, gp, ln, "[[term]]", {"term", "full", "definition"})
                b.glossary.append(GlossTerm(f.text("term"), f.text("full"), f.text("definition"), ln))


def load_map(p: Path, rep: Report) -> MapDef | None:
    got = read_toml(p, rep)
    if got is None:
        return None
    raw, src = got
    allowed = {
        "id",
        "label",
        "order",
        "title",
        "subtitle",
        "layout",
        "sources",
        "summary",
        "cascade",
        "sequence",
        "columns",
        "private",
    }
    f = Fields(raw, rep, p, 1, "map", allowed)

    def slot(d: Any, ln: int) -> Slot:
        sf = Fields(d, rep, p, ln, "map slot", {"part", "label", "title", "text"})
        return Slot(
            sf.text("part", required=True), sf.text("label"), sf.text("title", required=True), sf.text("text"), ln
        )

    def slots(v: Any, start: int) -> list[Slot]:
        if not isinstance(v, list):
            rep.err("SRC", p, start, "slot list must be an array of { part, label, title, text }")
            return []
        out = []
        for d in v:
            ln = line_of(src, f'"{d.get("part", "")}"', start) if isinstance(d, dict) else start
            out.append(slot(d, ln))
        return out

    m = MapDef(
        id=f.text("id", required=True),
        label=f.text("label", required=True),
        order=f.get("order", float, 0.0),
        title=f.text("title", required=True),
        subtitle=f.text("subtitle"),
        layout=f.text("layout", "sequence"),
        sources=f.text("sources"),
        summary="",
        cascade=[],
        heading="",
        description="",
        seq=[],
        supporting=[],
        cols=[],
        path=p,
        src=src,
        raw=raw,
    )
    m.summary = f.text("summary") or m.subtitle
    if m.layout not in ("sequence", "columns"):
        rep.err("SRC", p, line_of(src, "layout"), "layout must be `sequence` or `columns`")
    for cd in raw.get("cascade", []) if isinstance(raw.get("cascade", []), list) else []:
        cf = Fields(cd, rep, p, line_of(src, "[[cascade]]"), "[[cascade]]", {"label", "text"})
        m.cascade.append((cf.text("label", required=True), cf.text("text", required=True)))
    if m.layout == "sequence":
        sline = line_of(src, "[sequence]")
        if "columns" in raw:
            rep.err("BLD-C07", p, line_of(src, "[[columns]]"), "a sequence map has no [[columns]]")
        sq = Fields(
            raw.get("sequence", {}), rep, p, sline, "[sequence]", {"heading", "description", "parts", "supporting"}
        )
        if "sequence" not in raw:
            rep.err("BLD-C07", p, 1, "a sequence map needs a [sequence] table")
        m.heading, m.description = sq.text("heading"), sq.text("description")
        m.seq = slots(sq.d.get("parts", []), line_of(src, "parts", sline))
        m.supporting = slots(sq.d.get("supporting", []), line_of(src, "supporting", sline))
    elif m.layout == "columns":
        if "sequence" in raw:
            rep.err("BLD-C07", p, line_of(src, "[sequence]"), "a columns map has no [sequence]")
        pos = 1
        cols = raw.get("columns", [])
        for cd in cols if isinstance(cols, list) else []:
            ln = line_of(src, "[[columns]]", pos)
            pos = ln + 1
            cf = Fields(cd, rep, p, ln, "[[columns]]", {"heading", "description", "width", "grid", "parts"})
            width, grid = cf.get("width", int, 1), cf.get("grid", int, 1)
            if width not in (1, 2):
                rep.err("BLD-C07", p, ln, "column width must be 1 or 2")
            if grid not in (1, 2):
                rep.err("BLD-C07", p, ln, "column grid must be 1 or 2")
            m.cols.append(
                MapCol(
                    cf.text("heading", required=True),
                    cf.text("description"),
                    width,
                    grid,
                    slots(cf.d.get("parts", []), ln),
                    ln,
                )
            )
    return m


# ----------------------------------------------------------------------------- checks


URL_REMOTE = r"(?:https?:)?//"
REMOTE_RES = [
    (re.compile(r"\b(?:src|srcset|poster|data)\s*=\s*[\"']?\s*" + URL_REMOTE, re.IGNORECASE), "remote src/srcset"),
    (re.compile(r"url\(\s*[\"']?\s*" + URL_REMOTE, re.IGNORECASE), "remote url()"),
    (re.compile(r"@import", re.IGNORECASE), "@import"),
    (re.compile(r"<link\b[^>]*\bhref\s*=\s*[\"']?\s*" + URL_REMOTE, re.IGNORECASE), "remote <link>"),
]
SCRIPTY = [
    (re.compile(r"<\s*(script|iframe|object|embed)\b", re.IGNORECASE), "embedded <{0}>"),
    (re.compile(r"<[^>]*\son[a-z]+\s*=", re.IGNORECASE), "inline event handler"),
    (re.compile(r"href\s*=\s*[\"']?\s*javascript:", re.IGNORECASE), "javascript: link"),
]
HREF_HASH = re.compile(r"""href\s*=\s*["']#([^"']*)["']""", re.IGNORECASE)
CLASS_PRIVATE = re.compile(r"""class\s*=\s*["'][^"']*\b(guard|pv)\b""", re.IGNORECASE)


def template_ids(root: Path) -> set[str]:
    tpl = (tpl_dir(root) / "index.html").read_text(encoding="utf-8")
    a, z = tpl.find(MARK_START), tpl.find(MARK_END)
    if a >= 0 and z > a:
        tpl = tpl[:a] + tpl[z:]
    return set(re.findall(r'\bid="([^"]+)"', tpl))


def check_book(root: Path, b: Book, rep: Report) -> None:
    # BLD-C01 ids
    tids = template_ids(root) if (tpl_dir(root) / "index.html").is_file() else set()
    reserved = set(RESERVED) | {f"map-{m.id}" for m in b.maps} | {f"m-{m.id}" for m in b.maps}
    if b.stories:
        reserved.add("stories")
    seen: dict[str, tuple[Path, int]] = {}
    items: list[tuple[str, Path, int, str]] = (
        [(s.id, s.path, s.line, "section") for s in b.sections]
        + [(p.id, p.path, p.line, "part") for p in b.parts]
        + [(s.id, s.path, s.line, "story") for s in b.stories]
    )
    for iid, path, ln, kind in items:
        if not iid:
            continue
        if not ID_RE.match(iid):
            rep.err("BLD-C01", path, ln, f"{kind} id `{iid}` must match ^[A-Za-z0-9-]{{1,80}}$")
        if iid in reserved:
            rep.err("BLD-C01", path, ln, f"{kind} id `{iid}` is a reserved route name")
        if iid.startswith("g-"):
            rep.err("BLD-C01", path, ln, f"{kind} id `{iid}`: ids starting `g-` are reserved for glossary entries")
        if iid in tids:
            rep.err("BLD-C01", path, ln, f"{kind} id `{iid}` is used by the page template")
        if iid.startswith("b-") and iid[2:] in {x[0] for x in items}:
            rep.err("BLD-C01", path, ln, f"{kind} id `{iid}` collides with the book-view id of `{iid[2:]}`")
        if iid in seen:
            op, ol = seen[iid]
            rep.err(
                "BLD-C01", path, ln, f"{kind} id `{iid}` is already used ({rep.where(Finding('', '', op, ol, ''))})"
            )
        else:
            seen[iid] = (path, ln)
        if kind == "section" and not iid.startswith("s-"):
            rep.warn("BLD-C01", path, ln, f"section id `{iid}` should start with `s-` (CM-01)")
        if kind == "story" and not iid.startswith("st-"):
            rep.warn("BLD-C01", path, ln, f"story id `{iid}` should start with `st-`")
    map_ids = [m.id for m in b.maps]
    for m in b.maps:
        if m.id and not MAP_ID_RE.match(m.id):
            rep.err("BLD-C01", m.path, line_of(m.src, "id"), f"map id `{m.id}` must be lowercase letters only (CM-04)")
        if map_ids.count(m.id) > 1:
            rep.err("BLD-C01", m.path, line_of(m.src, "id"), f"map id `{m.id}` is used by two maps")
    for p in b.parts:
        if p.id != "sources" and p.map and not p.id.startswith(p.map + "-"):
            rep.warn("BLD-C01", p.path, p.line, f"part id `{p.id}` should start with `{p.map}-` (CM-01)")
    if not b.maps:
        rep.err("BLD-C03", b.toml_path, 0, "the book needs at least one map in content/maps/")

    # BLD-C02 key unique among books
    for other in sorted((root / "books").glob("*/book.toml")):
        if other.parent.name == b.slug:
            continue
        try:
            okey = tomllib.loads(other.read_text(encoding="utf-8")).get("key")
        except (OSError, tomllib.TOMLDecodeError):
            continue
        if okey and okey == b.key:
            rep.err(
                "BLD-C02",
                b.toml_path,
                line_of(b.toml_src, "key"),
                f"key `{b.key}` is also used by books/{other.parent.name}",
            )

    # BLD-C03 columns, slots
    col_ids = {c["id"] for c in b.columns} | {"ref"}
    for s in b.sections:
        if s.column and s.column not in col_ids:
            rep.err("BLD-C03", s.path, line_of(s.src, "column"), f"column `{s.column}` is not defined in book.toml")
        if s.share and s.private:
            rep.err("BLD-C05", s.path, line_of(s.src, "share"), "a private section cannot be shared (share = true)")
    parts_by_id = {p.id: p for p in b.parts}
    used: dict[str, list[str]] = {}
    for m in b.maps:
        for sl in m.slots():
            if not sl.part:
                continue
            used.setdefault(sl.part, []).append(m.id)
            p = parts_by_id.get(sl.part)
            if p is None:
                rep.err("BLD-C03", m.path, sl.line, f"slot names part `{sl.part}`, which does not exist")
            elif p.id == "sources":
                rep.err("BLD-C03", m.path, sl.line, "the `sources` part is linked from the footer, not a slot")
            elif p.map != m.id:
                rep.err("BLD-C03", m.path, sl.line, f"part `{sl.part}` belongs to map `{p.map}`, not `{m.id}`")
    for p in b.parts:
        if p.id == "sources":
            if b.maps and p.map and p.map != b.maps[-1].id:
                rep.err(
                    "BLD-C03",
                    p.path,
                    line_of(p.src, "map"),
                    f"the sources part belongs to the last map (`{b.maps[-1].id}`)",
                )
            continue
        if p.map and p.map not in map_ids:
            rep.err("BLD-C03", p.path, line_of(p.src, "map"), f"map `{p.map}` does not exist")
        n = len(used.get(p.id, []))
        if n != 1:
            rep.err("BLD-C03", p.path, p.line, f"part `{p.id}` appears in {n} map slots; it must appear in exactly one")

    # BLD-C04 internal links; sidebar links https
    targets = set(seen) | {"home", "book"} | {f"map-{m}" for m in map_ids}
    targets |= {f"b-{x}" for x in seen} | {f"b-chap-{m}" for m in map_ids}
    if b.drill:
        targets.add("drill")
    if b.ask:
        targets.add("ask")
    if b.fun == "koi":
        targets.add("fun")
    if b.stories:
        targets.add("stories")
    if glossary_terms(b):
        targets |= {"glossary", "b-chap-glossary"} | set(glossary_slugs([g.term for g in glossary_terms(b)]))

    def scan_links(h: str, path: Path, src: str, ln0: int) -> None:
        for t in HREF_HASH.findall(h):
            if t not in targets:
                rep.err("BLD-C04", path, line_of(src, "#" + t, ln0) if t else ln0, f"link `#{t}` goes nowhere")

    for lk in b.links:
        if lk["href"] and not lk["href"].lower().startswith("https://"):
            rep.err(
                "BLD-C04", b.toml_path, line_of(b.toml_src, lk["href"]), f"sidebar link `{lk['href']}` must be https://"
            )

    # walk every rendered body: C04, C06
    bodies: list[tuple[str, Path, str, int]] = []
    bodies += [(s.r.html, s.path, s.src, s.line) for s in b.sections]
    bodies += [(s.r.html, s.path, s.src, s.line) for s in b.stories]
    bodies += [(p.r.html, p.path, p.src, p.line) for p in b.parts]
    if b.drill_path:
        dsrc = b.drill_path.read_text(encoding="utf-8")
        bodies += [(c.r.html, b.drill_path, dsrc, c.line) for c in b.drill]
    for h, path, src, ln in bodies:
        scan_links(h, path, src, ln)
        for rx, what in REMOTE_RES:
            mm = rx.search(h)
            if mm:
                rep.err(
                    "BLD-C06",
                    path,
                    line_of(src, mm.group(0).split("=")[-1].strip(" \"'(") or "http", ln),
                    f"{what}: embed no remote resources (plain <a href> links are fine)",
                )
        for rx, what in SCRIPTY:
            mm = rx.search(h)
            if mm:
                w = what.format(*(mm.groups() or ("",)))
                rep.err("BLD-C06", path, line_of(src, mm.group(0).strip()[:12], ln), f"{w}: content may not run code")
    for m in b.maps:
        for k, v in map_texts(m):
            if re.search(r"<\s*\w", v):
                rep.warn(
                    "SRC", m.path, line_of(m.src, v[:30]), f"map field `{k}` is plain text; HTML in it is shown as text"
                )

    # BLD-C05 private material in maps and parts
    for p in b.parts:
        if p.private:
            rep.err(
                "BLD-C05",
                p.path,
                line_of(p.src, "private"),
                "parts are always presentable; `private = true` is refused here",
            )
        for blk in p.r.blocks:
            if blk.kind == "guard":
                rep.err("BLD-C05", p.path, blk.line, "`::: guard` is refused in a map part (move it to a section)")
        if CLASS_PRIVATE.search(p.r.html.replace('<div class="guard">', "")):
            rep.err(
                "BLD-C05",
                p.path,
                line_of(p.src, "guard", default=p.line),
                "a `.guard`/`.pv` element is refused in a map part",
            )
    for m in b.maps:
        if "private" in m.raw:
            rep.err(
                "BLD-C05", m.path, line_of(m.src, "private"), "maps are always presentable; `private` is refused here"
            )
        for k, v in map_texts(m):
            if "::: guard" in v or re.search(r"\bguard\b", v) and "class" in v:
                rep.err("BLD-C05", m.path, line_of(m.src, v[:30]), f"map field `{k}` holds private material")

    # BLD-C07 map shape
    for m in b.maps:
        if m.layout == "sequence":
            if not 1 <= len(m.seq) <= 8:
                rep.err(
                    "BLD-C07", m.path, line_of(m.src, "parts"), f"sequence map `{m.id}` has {len(m.seq)} parts (1 to 8)"
                )
            if len(m.supporting) > 4:
                rep.err(
                    "BLD-C07",
                    m.path,
                    line_of(m.src, "supporting"),
                    f"sequence map `{m.id}` has {len(m.supporting)} supporting parts (0 to 4)",
                )
            if len(m.cascade) > 3:
                rep.err("BLD-C07", m.path, line_of(m.src, "[[cascade]]"), "a cascade has 1 to 3 cells")
        elif m.layout == "columns":
            total = sum(c.width for c in m.cols)
            if not 1 <= len(m.cols) <= 4 or total != 5:
                rep.err(
                    "BLD-C07",
                    m.path,
                    line_of(m.src, "[[columns]]"),
                    f"columns map `{m.id}` has {len(m.cols)} columns of total width {total} (1 to 4 columns, total width 5)",
                )
            for c in m.cols:
                if not c.slots:
                    rep.err("BLD-C07", m.path, c.line, f"column `{c.heading}` has no parts")

    # BLD-C08 drill and ask (per-card findings are raised while loading)
    if b.drill_path is None:
        rep.warn("BLD-C08", b.dir / "content" / "drill.toml", 0, "no drill.toml; the book has no question drill")
    if b.ask_path is None:
        rep.warn("BLD-C08", b.dir / "content" / "ask.toml", 0, "no ask.toml; the book has no questions to ask")

    # BLD-C09 forbidden phrases in presentable content
    if b.forbidden:
        alts = "|".join(re.escape(w) for w in b.forbidden)
        rx = re.compile(r"(?<![\w-])(" + alts + r")(?![\w-])", re.IGNORECASE)  # "only" is not in "read-only"

        def lint(text: str, path: Path, src: str, ln0: int, what: str) -> None:
            for mm in rx.finditer(text):
                rep.warn("BLD-C09", path, line_of(src, mm.group(0), ln0), f"forbidden phrase “{mm.group(0)}” in {what}")

        for m in b.maps:
            for k, v in map_texts(m):
                lint(v, m.path, m.src, 1, f"map field `{k}`")
        for p in b.parts:
            lint(p.title + "\n" + p.eyebrow, p.path, p.src, 1, "a part heading")
            lint(plain(p.r.html), p.path, p.src, p.line, "a map part")
        everything = b.forbidden_scope == "all"
        for s in b.sections:
            if everything:
                lint(s.title + " " + s.summary + " " + plain(s.r.html), s.path, s.src, 1, "a section")
                continue
            for blk in s.r.blocks:
                if blk.kind in ("say", "q"):
                    lint(plain(blk.html), s.path, s.src, blk.line, f"a `::: {blk.kind}` block")
        if b.drill_path:
            dsrc = b.drill_path.read_text(encoding="utf-8")
            for c in b.drill:
                for blk in c.r.blocks:
                    if blk.kind in ("say", "q"):
                        lint(plain(blk.html), b.drill_path, dsrc, blk.line, f"a `::: {blk.kind}` block")

    check_glossary(b, rep)


def glossary_terms(b: Book) -> list[GlossTerm]:
    """The terms that reach the page (config `glossary`), sorted case-insensitively (GLO-01)."""
    seen: set[str] = set()
    out = []
    for g in b.glossary:
        if g.term and (g.full or g.definition) and g.term not in seen:
            seen.add(g.term)
            out.append(g)
    return sorted(out, key=lambda g: (g.term.lower(), g.term))


def glossary_slugs(terms: list[str]) -> list[str]:
    """Entry ids `g-<slug>` exactly as the page makes them (GLO-03)."""
    used: set[str] = set()
    out = []
    for t in terms:
        base = re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")[:60] or "term"
        slug, n = base, 2
        while slug in used:
            slug, n = f"{base}-{n}", n + 1
        used.add(slug)
        out.append("g-" + slug)
    return out


def is_acronym(w: str) -> bool:
    return bool(ACRONYM_RE.fullmatch(w)) and sum(ch.isupper() for ch in w) >= 2 and not YEAR_CODE_RE.fullmatch(w)


def word_line(src: str, word: str, start: int = 1) -> int:
    """1-based line of the first whole-word, case-sensitive occurrence of `word` at or after `start`."""
    rx = re.compile(r"(?<![A-Za-z0-9])" + re.escape(word) + r"(?![A-Za-z0-9])")
    lines = src.splitlines()
    for i, ln in list(enumerate(lines[start - 1 :], start)) + list(enumerate(lines[: start - 1], 1)):
        if rx.search(ln):
            return i
    return start


CODE_RE = re.compile(r"<(code|pre)\b[^>]*>.*?</\1>", re.IGNORECASE | re.DOTALL)


def check_glossary(b: Book, rep: Report) -> None:
    # BLD-C11 glossary entries
    gp, src = b.glossary_path, b.glossary_src
    first: dict[str, int] = {}
    for g in b.glossary:
        if not g.term:
            rep.err("BLD-C11", gp, g.line, "glossary entry has no `term`")
            continue
        if not g.full and not g.definition:
            rep.err("BLD-C11", gp, g.line, f"glossary term `{g.term}` needs `full` or `definition`")
        elif is_acronym(g.term) and not g.full:
            rep.err("BLD-C11", gp, g.line, f"`{g.term}` is an acronym: give its spelled-out form as `full`")
        if g.term in first:
            rep.err("BLD-C11", gp, g.line, f"glossary term `{g.term}` is already defined at line {first[g.term]}")
        else:
            first[g.term] = g.line
        for k, v in (("term", g.term), ("full", g.full), ("definition", g.definition)):
            if "::: guard" in v or re.search(r"\.guard\b", v) or CLASS_PRIVATE.search(v):
                rep.err(
                    "BLD-C11", gp, line_of(src, "guard", g.line), f"glossary `{k}` of `{g.term}` holds private material"
                )
    # BLD-C12 acronyms in presentable content and sections that the glossary does not explain
    known = {g.term for g in b.glossary} | set(DEFAULT_GLOSSARY_IGNORE) | set(b.glossary_ignore)
    flagged: set[tuple[str, str]] = set()

    def scan(text: str, path: Path, src: str, what: str) -> None:
        for mm in ACRONYM_RE.finditer(text):
            w = mm.group(0)
            if not is_acronym(w) or w in known or (w.endswith("s") and w[:-1] in known):
                continue
            if (str(path), w) in flagged:
                continue
            flagged.add((str(path), w))
            rep.warn(
                "BLD-C12",
                path,
                word_line(src, w),
                f"`{w}` in {what} looks like an acronym but is not in content/glossary.toml "
                "(add it, or list it in [lint].glossary_ignore)",
            )

    def body(h: str) -> str:
        return plain(CODE_RE.sub(" ", h))

    for m in b.maps:
        for k, v in map_texts(m):
            if k != f"cascade {v}":  # cascade labels are capitalised captions, not acronyms
                scan(v, m.path, m.src, f"map field `{k}`")
    for p in b.parts:
        scan(p.title + "\n" + p.eyebrow + "\n" + body(p.r.html), p.path, p.src, "a map part")
    for s in b.sections:
        scan(s.title + "\n" + s.summary + "\n" + body(s.r.html), s.path, s.src, "a section")
    for st in b.stories:
        scan(st.title + "\n" + st.summary + "\n" + body(st.r.html), st.path, st.src, "a story")


def map_texts(m: MapDef) -> list[tuple[str, str]]:
    out = [
        ("title", m.title),
        ("subtitle", m.subtitle),
        ("sources", m.sources),
        ("summary", m.summary),
        ("label", m.label),
    ]
    out += [(f"cascade {lab}", t) for lab, t in m.cascade] + [(f"cascade {lab}", lab) for lab, _ in m.cascade]
    out += [("heading", m.heading), ("description", m.description)]
    for c in m.cols:
        out += [("column heading", c.heading), ("column description", c.description)]
    for s in m.slots():
        out += [(f"slot {s.part}", s.label), (f"slot {s.part}", s.title), (f"slot {s.part}", s.text)]
    return [(k, v) for k, v in out if v]


# ----------------------------------------------------------------------------- compile


def event_parts(ev: dict) -> tuple[str, str]:
    """Return (date and time, medium/place/attendees) phrases."""
    d: dt.date | None = ev.get("date")
    datestr = f"{DAYS[d.weekday()]}, {MONTHS[d.month - 1]} {d.day}, {d.year}" if d else ""

    def hm(s: str) -> tuple[int, int]:
        h, m = s.split(":")
        return int(h), int(m)

    def clock(h: int, m: int) -> str:
        return f"{(h % 12) or 12}:{m:02d}"

    timestr = ""
    if TIME_RE.match(ev.get("start", "")) and TIME_RE.match(ev.get("end", "")):
        (h1, m1), (h2, m2) = hm(ev["start"]), hm(ev["end"])
        a1, a2 = ("AM" if h1 < 12 else "PM"), ("AM" if h2 < 12 else "PM")
        timestr = f"{clock(h1, m1)}–{clock(h2, m2)} {a2}" if a1 == a2 else f"{clock(h1, m1)} {a1}–{clock(h2, m2)} {a2}"
        zone = zone_short(ev.get("tz", ""), d, h1, m1)
        if zone:
            timestr += f" {zone}"
    first = ", ".join(x for x in (datestr, timestr) if x)
    att = ev.get("attendees", [])
    if len(att) > 1:
        who = "with " + ", ".join(att[:-1]) + " and " + att[-1]
    elif att:
        who = "with " + att[0]
    else:
        who = ""
    rest = ", ".join(x for x in (ev.get("medium", ""), ev.get("place", ""), who) if x)
    return first, rest


def zone_short(tz: str, d: dt.date | None, h: int, m: int) -> str:
    if not tz:
        return ""
    try:
        z = ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError):
        return tz
    when = dt.datetime(d.year, d.month, d.day, h, m, tzinfo=z) if d else dt.datetime(2026, 1, 1, tzinfo=z)
    abbr = when.tzname() or tz
    if (tz.startswith(("America/", "US/")) or tz == "Pacific/Honolulu") and abbr in US_ZONE_SHORT:
        return US_ZONE_SHORT[abbr]
    return abbr


def event_line(ev: dict, share: bool = False) -> str:
    first, rest = event_parts(ev)
    head = ", ".join(x for x in (first, rest) if x)
    head = head + "." if head else ""
    if share:
        return ev.get("share_line") or head
    return " ".join(x for x in (head, ev.get("line", ""), PRIVATE_SENTENCE) if x)


def strip_private(h: str) -> str:
    """Remove every element whose class includes guard or pv (with its content)."""
    void = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
    out, pos = [], 0
    tag_rx = re.compile(r"<(/?)([a-zA-Z][\w-]*)([^>]*)>")
    while True:
        m = tag_rx.search(h, pos)
        if not m:
            out.append(h[pos:])
            break
        if m.group(1) or not CLASS_PRIVATE.search(m.group(0)):
            out.append(h[pos : m.end()])
            pos = m.end()
            continue
        out.append(h[pos : m.start()])
        name = m.group(2).lower()
        if name in void or m.group(3).rstrip().endswith("/"):
            pos = m.end()
            continue
        depth, j = 1, m.end()
        same = re.compile(rf"<(/?){name}\b[^>]*>", re.IGNORECASE)
        while depth:
            n = same.search(h, j)
            if not n:
                j = len(h)
                break
            depth += -1 if n.group(1) else 1
            j = n.end()
        pos = j
    return "".join(out)


def slot_card(s: Slot) -> str:
    return f'<a class="card" href="#{attr(s.part)}"><span class="k">{txt(s.label)}</span><b>{txt(s.title)}</b><span>{txt(s.text)}</span></a>'


def map_html(m: MapDef, nxt: MapDef | None, has_sources: bool) -> str:
    o = [
        f'<div class="mapv" id="m-{attr(m.id)}" hidden>',
        f'<h1>{txt(m.title)}</h1><p class="sub">{txt(m.subtitle)}</p>',
    ]
    if m.layout == "sequence":
        if m.cascade:
            cells = "".join(f'<div><span class="lab">{txt(lab)}</span><p>{txt(t)}</p></div>' for lab, t in m.cascade)
            o.append(f'<div class="cascade">{cells}</div>')
        if m.heading or m.description:
            o.append(f'<h2 class="sec">{txt(m.heading)}</h2><p>{txt(m.description)}</p>')
        o.append(f'<div class="build" style="--n:{len(m.seq)}">' + "".join(slot_card(s) for s in m.seq) + "</div>")
        if m.supporting:
            o.append('<div class="row4">' + "".join(slot_card(s) for s in m.supporting) + "</div>")
    else:
        cols = []
        for c in m.cols:
            cards = "".join(slot_card(s) for s in c.slots)
            if c.grid == 2:
                cards = f'<div class="g2">{cards}</div>'
            cls = "col w2" if c.width == 2 else "col"
            desc = f"<p>{txt(c.description)}</p>" if c.description else ""
            cols.append(f'<div class="{cls}"><h3>{txt(c.heading)}</h3>{desc}{cards}</div>')
        o.append(f'<div class="amap" style="--n:{sum(c.width for c in m.cols)}">' + "".join(cols) + "</div>")
    left = txt(m.sources)
    if has_sources:
        left = (left + " · " if left else "") + '<a href="#sources">All sources</a>'
    foot = f"<span>{left}</span>"
    if nxt:
        foot += f'<span>Next: <a href="#map-{attr(nxt.id)}">{txt(nxt.label)} →</a></span>'
    o.append(f'<div class="foot">{foot}</div>')
    o.append("</div>")
    return "\n".join(o)


def part_order(b: Book) -> list[Part]:
    by_id = {p.id: p for p in b.parts}
    out: list[Part] = []
    done: set[str] = set()
    for m in b.maps:
        for s in m.slots():
            p = by_id.get(s.part)
            if p and p.id not in done and p.id != "sources":
                out.append(p)
                done.add(p.id)
        for p in b.parts:
            if p.map == m.id and p.id not in done and p.id != "sources":
                out.append(p)
                done.add(p.id)
    if "sources" in by_id:
        out.append(by_id["sources"])
    return out


def content_html(b: Book, share: bool) -> str:
    out: list[str] = []
    for s in b.sections:
        if share and not s.share:
            continue
        cls = "sec pv" if s.private else "sec"
        body = strip_private(s.r.html) if share else s.r.html
        out.append(
            f'<article class="{cls}" id="{attr(s.id)}" data-col="{attr(s.column)}" data-title="{attr(s.title)}" '
            f'data-sum="{attr(s.summary)}" hidden>\n{body}\n</article>'
        )
    if not share:
        for s in b.stories:
            out.append(
                f'<article class="sec story" id="{attr(s.id)}" data-col="story" data-k="{attr(s.label)}" '
                f'data-title="{attr(s.title)}" data-sum="{attr(s.summary)}" hidden>\n{s.r.html}\n</article>'
            )
    has_sources = any(p.id == "sources" for p in b.parts)
    for i, m in enumerate(b.maps):
        nxt = b.maps[i + 1] if i + 1 < len(b.maps) else None
        out.append(map_html(m, nxt, has_sources))
    last = b.maps[-1].id if b.maps else ""
    for p in part_order(b):
        tab = last if p.id == "sources" else p.map
        eb = p.eyebrow or ("Sources" if p.id == "sources" else "")
        body = strip_private(p.r.html) if share else p.r.html
        out.append(
            f'<article class="det" id="{attr(p.id)}" data-tab="{attr(tab)}" data-eb="{attr(eb)}" hidden>'
            f"<h2>{txt(p.title)}</h2>\n{body}\n</article>"
        )
    return "\n".join(out)


def book_config(b: Book, stamp: str, share: bool) -> dict:
    cfg: dict[str, Any] = {
        "brand": b.brand,
        "title": b.title,
        "event": event_line(b.event, share),
        "storageKey": b.key,
        "build": stamp,
        "columns": [{"id": c["id"], "title": c["title"], "subtitle": c["subtitle"]} for c in b.columns],
        "refTitle": b.ref_title,
        "refSubtitle": b.ref_subtitle,
        "maps": [{"id": m.id, "label": m.label, "layout": m.layout, "summary": m.summary} for m in b.maps],
        "drill": []
        if share
        else [{"category": c.category, "question": c.question, "answer": c.r.html} for c in b.drill],
        "ask": [] if share else [{"group": g.title, "questions": g.questions} for g in b.ask],
        "askTitle": b.ask_title,
        "noteTypes": b.note_types,
        "speakers": b.speakers,
        "fun": "none" if share else b.fun,
        "exportTitle": b.export_title,
        "defaultTheme": b.default_theme,
        "links": b.links,
        "share": share,
        "glossary": [{"term": g.term, "full": g.full, "definition": g.definition} for g in glossary_terms(b)],
    }
    return cfg


class TemplateError(Exception):
    pass


def assemble(root: Path, b: Book, stamp: str, share: bool = False) -> str:
    tpl = (tpl_dir(root) / "index.html").read_text(encoding="utf-8")
    js = json.dumps(book_config(b, stamp, share), ensure_ascii=False, indent=1).replace("</", "<\\/")
    m = CONFIG_RE.search(tpl) or OLD_CONFIG_RE.search(tpl)
    if not m:
        raise TemplateError('template/index.html has no <script type="application/json" id="book-config"> block')
    if len(CONFIG_RE.findall(tpl)) > 1:
        raise TemplateError("template/index.html has more than one book-config block")
    tpl = tpl[: m.end(1)] + "\n" + js + "\n" + tpl[m.start(3) :]
    a, z = tpl.find(MARK_START), tpl.find(MARK_END)
    if a < 0 or z < a or tpl.count(MARK_START) != 1 or tpl.count(MARK_END) != 1:
        raise TemplateError("template/index.html needs exactly one CONTENT START and one CONTENT END marker line")
    tpl = tpl[: a + len(MARK_START)] + "\n" + content_html(b, share) + "\n" + tpl[z:]
    tpl = re.sub(r"<title>[^<]*</title>", lambda _m: f"<title>{txt(b.brand)} prep book</title>", tpl, count=1)
    return tpl


def template_findings(root: Path, rep: Report) -> None:
    p = tpl_dir(root) / "index.html"
    for f in ("index.html", "serve.py", "OFL.txt"):
        if not (tpl_dir(root) / f).is_file():
            rep.err("TPL", tpl_dir(root) / f, 0, "missing template file")
    if not (tpl_dir(root) / "fonts.css").is_file():
        rep.warn(
            "TPL",
            tpl_dir(root) / "fonts.css",
            0,
            "no fonts.css: the book will use system fonts (copy one from an earlier book, or run make_fonts.py)",
        )
    if not p.is_file():
        return
    tpl = p.read_text(encoding="utf-8")
    if not CONFIG_RE.search(tpl):
        if OLD_CONFIG_RE.search(tpl):
            rep.warn(
                "TPL",
                p,
                line_of(tpl, 'id="config"'),
                'template still uses id="config"; the contract says id="book-config"',
            )
        else:
            rep.err("TPL", p, 0, 'no <script type="application/json" id="book-config"> block')
    if tpl.count(MARK_START) != 1 or tpl.count(MARK_END) != 1:
        rep.err("TPL", p, 0, "needs exactly one CONTENT START and one CONTENT END marker line")


def run_checks(root: Path, slug: str) -> tuple[Report, Book | None]:
    rep = Report(root)
    template_findings(root, rep)
    b = load_book(root, slug, rep)
    if b is not None:
        check_book(root, b, rep)
        if not rep.errors:
            page = assemble(root, b, "2000-01-01.1").encode("utf-8")
            if len(page) > INDEX_WARN_BYTES:
                rep.warn("BLD-C10", b.dir, 0, f"index.html would be {len(page) // 1024} KB (over 400 KB)")
    return rep, b


# ----------------------------------------------------------------------------- package files


KEYS_TABLE = """| Key | Does |
|---|---|
| `/` | Jump to any section, part or page (not while presenting) |
| `N` | Open the notepad from anywhere |
| `P` | Start or stop present mode |
| `Esc` | Close the notepad, else the open card; in the search box, clear it |
| `Ctrl+Enter` / `Cmd+Enter` | Close the notepad and go back to where you were |
| `←` `→` | Previous or next card while a card is open; previous or next question in the drill. On a map with no card open they do nothing. |
| `Space` | Show or hide the answer in the drill |
| `↑` `↓` `Enter` | Move through and open search results |
"""

HEADER_TABLE = """| Field | Holds |
|---|---|
| `id` | The note's id, `n-<time in base 36>-<5 characters>`. The book finds a note by this id. |
| `title` | The title you typed (JSON string) |
| `created`, `updated` | Local time with UTC offset |
| `tz` | Your time zone (IANA name) |
| `where` | Where you were when the note started (JSON string) |
| `link` | The route of that place (a card id, `map-<id>`, `book`, `drill`, …) |
| `anchor` | In the book view, the section you were reading (`b-<id>`) |
| `quote` | Text you had selected when you opened the notepad (JSON string) |
| `presenting` | `true` if present mode was on |
| `type` | One of the book's note types, or `""` |
| `speaker` | One of the book's speakers, or `""` |
| `book` | The build stamp of the book you wrote it in |
"""


def plural(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def package_readme(b: Book, stamp: str, share: bool) -> str:
    first, rest = event_parts(b.event)
    when = ", ".join(x for x in (first, rest) if x)
    sec_count = len([s for s in b.sections if s.share]) if share else len(b.sections)
    cols = ", ".join(c["title"] for c in b.columns)
    o = [f"# {b.title}", ""]
    o.append(f"{'Share copy' if share else 'Prep book'} for {when}. Build {stamp}.")
    o.append("")
    if share:
        o += [
            "This is a share copy: it holds the maps and their parts"
            + (", and the sections chosen for sharing" if sec_count else "")
            + ". Private cards, the question drill, the questions to ask, the story bank and the notepad are not in it.",
            "",
        ]
    o += [
        "## Open it",
        "",
        "**Option A: double-click `index.html`.** It opens in any modern browser with no network and no install.",
    ]
    if not share:
        o += [
            "In Chrome or Edge, open the notepad (`N`) and choose **Connect notes folder** once: pick the `notes` folder",
            "next to `index.html` and choose **Allow on every visit**. Other browsers keep notes in the browser; use",
            "**Download all (.md)** to take them with you.",
        ]
    o += [
        "",
        "**Option B: run the local server** from this folder:",
        "",
        "    uv run serve.py        (or: python3 serve.py, Python 3.9 or newer)",
        "",
        "It opens the book at `http://127.0.0.1:4611/index.html` (or the next free port, printed in the terminal)"
        + ("" if share else " and saves every note into `notes/` with no folder prompt")
        + ". Only this computer can reach it. Stop it with Ctrl+C.",
        "",
        "## What is inside",
        "",
    ]
    o.append(
        f"- **Home**: {plural(sec_count, 'section card')} in the columns {cols} and {b.ref_title}."
        + ("" if share else " Cards with an amber edge are private and never go on screen.")
    )
    o.append("- **Maps to present**, in order:")
    for i, m in enumerate(b.maps, 1):
        n = len([s for s in m.slots() if s.part])
        o.append(f"  {i}. {m.label}: {m.summary or m.title} ({m.layout} layout, {plural(n, 'part')})")
    if any(p.id == "sources" for p in b.parts):
        o.append("- **Sources**: one card listing every source, linked from each map's footer.")
    o.append("- **Present mode** (`P`): maps and their parts only, full width, no sidebar; everything else is refused.")
    if not share:
        if b.stories:
            o.append(
                f"- **Story bank**: {len(b.stories)} stories, each with what it proves (private; never presented)."
            )
        if b.drill:
            cats = list(dict.fromkeys(c.category for c in b.drill))
            o.append(
                f"- **Question drill**: {plural(len(b.drill), 'card')} ({', '.join(cats)}); `Space` shows your answer."
            )
        if b.ask:
            nq = sum(len(g.questions) for g in b.ask)
            o.append(
                f"- **{b.ask_title}**: {plural(nq, 'question')} in {plural(len(b.ask), 'group')}; ticks are kept in this browser."
            )
        o.append("- **Notepad** (`N`): notes from anywhere, saved as Markdown files (below).")
        if b.fun == "koi":
            o.append("- **Fun page**: a koi pond to unwind before the event.")
    o.append("- **The book**: every section and map chapter on one page.")
    if glossary_terms(b):
        o.append(
            f"- **Glossary**: {plural(len(glossary_terms(b)), 'term')}; hover a dotted acronym anywhere to see it "
            "spelled out, and use **Jump back** (or `Esc`) to return from the Glossary page."
        )
    o += [
        "",
        "## Keys",
        "",
        KEYS_TABLE.rstrip()
        if not share
        else KEYS_TABLE.replace("| `N` | Open the notepad from anywhere |\n", "")
        .replace(
            "| `Esc` | Close the notepad, else the open card; in the search box, clear it |",
            "| `Esc` | Close the open card; in the search box, clear it |",
        )
        .replace("| `Ctrl+Enter` / `Cmd+Enter` | Close the notepad and go back to where you were |\n", "")
        .replace("; previous or next question in the drill", "")
        .replace("| `Space` | Show or hide the answer in the drill |\n", "")
        .rstrip(),
    ]
    if not share:
        types = ", ".join(lab for _, lab in b.note_types)
        who = ", ".join(lab for _, lab in b.speakers)
        o += [
            "",
            "## Notepad",
            "",
            "- Opens from anywhere without closing what is underneath; `Esc`, `Ctrl+Enter` or **Done** saves and takes you back.",
            "- Select text before pressing `N` and the note starts with it as a quote.",
            "- `N` continues the current note in the same place, and starts a fresh one when you have moved",
            "  (another card, map or page, or present mode switched on or off).",
            f"- Tag each note with one type ({types}) and one speaker ({who}).",
            "- Notes save as you type. The list filters by type and speaker; **Go to where I wrote it** reopens the",
            "  place and highlights the quote; **Delete** takes two clicks.",
            "- **Copy all** and **Download all (.md)** export every note, oldest first.",
            "- While presenting, the notepad warns you that it is on the shared screen.",
            "",
            "## Note files",
            "",
            "One Markdown file per note in `notes/`, named `YYYY-MM-DD_HHMM_<id>.md`, with this header:",
            "",
            HEADER_TABLE.rstrip(),
        ]
    o += ["", "## Files", ""]
    o += [
        "- `index.html`: the whole book (HTML, CSS, script and content)",
        "- `assets/fonts.css`: IBM Plex Sans and Mono, embedded",
        "- `assets/fonts/OFL.txt`: the font licence (SIL Open Font License 1.1)",
    ]
    if not share:
        o.append("- `notes/README.md`: about the note files; your notes are saved next to it")
    o += ["- `serve.py`: the optional local server (standard library only)", "- `README.md`: this file", ""]
    return "\n".join(o)


def notes_readme(b: Book) -> str:
    return "\n".join(
        [
            f"# Notes for {b.title}",
            "",
            "Every note you write in the book's notepad is saved here as one Markdown file, when the book is served by",
            "`serve.py` or when this folder is connected with **Connect notes folder**. Otherwise notes stay in the",
            "browser; use **Download all (.md)** to keep them.",
            "",
            "## File names",
            "",
            "`YYYY-MM-DD_HHMM_<id>.md`: the date and time the note was started (local time), then the note's id,",
            "`n-<time in base 36>-<5 random characters>`. For example `2026-12-04_1115_n-mx96qlgv-0nnev.md`.",
            "",
            "## Header",
            "",
            "Each file starts with a header between `---` lines, every field always present and in this order, then a",
            "blank line and the note text (a quote, if any, as `> ` lines first). Text values are JSON strings; fixed",
            'values are bare words; an unset value is `""`.',
            "",
            HEADER_TABLE.rstrip(),
            "",
            "## How the book finds notes",
            "",
            "The book matches notes by the `id` in the header, not by the file name, and merges them with its browser",
            "copy: for each id the newer `updated` wins. Keep the file names as they are (the server only reads names",
            "that follow the pattern above). To remove a note, use **Delete** in the notepad (two clicks), or delete",
            "the file here and clear the browser copy.",
            "",
        ]
    )


def next_stamp(out_dir: Path, override: str | None, today: dt.date | None = None) -> str:
    if override:
        if not STAMP_RE.match(override):
            raise SystemExit(f"--stamp must look like YYYY-MM-DD.N, not {override!r}")
        return override
    today = today or dt.datetime.now().astimezone().date()
    n = 1
    try:
        last = (out_dir / ".build").read_text(encoding="utf-8").strip()
        if STAMP_RE.match(last) and last.split(".")[0] == today.isoformat():
            n = int(last.split(".")[1]) + 1
    except OSError:
        pass
    return f"{today.isoformat()}.{n}"


def write_bytes(p: Path, data: bytes) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)


def write_package(root: Path, b: Book, out: Path, stamp: str, share: bool) -> list[str]:
    """Write the package; keeps note files already in out/notes (never packaged). Returns kept note names."""
    kept: dict[str, bytes] = {}
    if out.exists():
        nd = out / "notes"
        if nd.is_dir() and not share:
            kept = {p.name: p.read_bytes() for p in nd.iterdir() if p.is_file() and NOTE_NAME.match(p.name)}
        shutil.rmtree(out)
    out.mkdir(parents=True)
    tdir = tpl_dir(root)
    write_bytes(out / "index.html", assemble(root, b, stamp, share).encode("utf-8"))
    fonts = tdir / "fonts.css"
    write_bytes(out / "assets" / "fonts.css", fonts.read_bytes() if fonts.is_file() else NO_FONTS)
    write_bytes(out / "assets" / "fonts" / "OFL.txt", (tdir / "OFL.txt").read_bytes())
    write_bytes(out / "serve.py", (tdir / "serve.py").read_bytes())
    write_bytes(out / "README.md", package_readme(b, stamp, share).encode("utf-8"))
    if share:
        (out / "notes").mkdir()
    else:
        write_bytes(out / "notes" / "README.md", notes_readme(b).encode("utf-8"))
        for name, data in kept.items():
            write_bytes(out / "notes" / name, data)
    (out / "serve.py").chmod(0o755)
    return sorted(kept)


def do_build(
    root: Path, slug: str, stamp_override: str | None = None, quiet: bool = False
) -> tuple[int, Book | None, str]:
    rep, b = run_checks(root, slug)
    if rep.items and not quiet:
        rep.print()
    if rep.errors or b is None:
        print(f"build: {slug} has errors; nothing written.")
        return 1, b, ""
    out = root / "dist" / slug
    stamp = next_stamp(out, stamp_override)
    kept = write_package(root, b, out, stamp, share=False)
    (out / ".build").write_text(stamp + "\n", encoding="utf-8")
    size = (out / "index.html").stat().st_size
    print(f"built {out} (build {stamp}, index.html {size // 1024} KB)")
    if size > INDEX_WARN_BYTES:
        print(f"warning BLD-C10 index.html is {size // 1024} KB (over 400 KB)")
    if kept:
        print(f"kept {len(kept)} note file(s) in {out / 'notes'} (never packaged)")
    return 0, b, stamp


# ----------------------------------------------------------------------------- share


def private_snippets(b: Book) -> list[str]:
    """Sentences of private text that must not reach a share copy."""
    texts: list[str] = []
    for s in b.sections:
        if s.private or not s.share:
            texts.append(plain(s.r.html))
        texts += [plain(blk.html) for blk in s.r.blocks if blk.kind == "guard"]
    texts += [plain(s.r.html) for s in b.stories]
    texts += [plain(c.r.html) for c in b.drill] + [c.question for c in b.drill]
    texts += [q for g in b.ask for q in g.questions]
    public = " ".join(
        [plain(p.r.html) for p in b.parts]
        + [v for m in b.maps for _, v in map_texts(m)]
        + [plain(strip_private(s.r.html)) for s in b.sections if s.share]
    )
    public = re.sub(r"\s+", " ", public)
    out = []
    for t in texts:
        for piece in re.split(r"(?<=[.!?])\s+|\n+", re.sub(r"[ \t]+", " ", t)):
            piece = re.sub(r"\s+", " ", piece).strip()
            if len(piece) >= 24 and piece not in public:
                out.append(piece)
    return out


def share_postcheck(b: Book, page: str) -> list[str]:
    a, z = page.find(MARK_START), page.find(MARK_END)
    region = page[a:z]
    m = CONFIG_RE.search(page) or OLD_CONFIG_RE.search(page)
    cfg = json.loads(m.group(2).replace("<\\/", "</")) if m else {}
    problems = []
    if CLASS_PRIVATE.search(region):
        problems.append("a .guard or .pv element remains")
    if 'data-col="story"' in region:
        problems.append("a story remains")
    if cfg.get("drill") or cfg.get("ask") or cfg.get("fun") != "none" or cfg.get("share") is not True:
        problems.append("config still holds drill, ask or fun, or lacks share:true")
    hay = re.sub(r"\s+", " ", html.unescape(TAG_RE.sub(" ", region)) + " " + json.dumps(cfg, ensure_ascii=False))
    for snip in private_snippets(b):
        if snip in hay:
            problems.append(f"private text remains: “{snip[:60]}…”")
    return problems


def cmd_share(root: Path, args: argparse.Namespace) -> int:
    rep, b = run_checks(root, args.slug)
    if rep.items:
        rep.print()
    if rep.errors or b is None:
        print("share: fix the errors first; nothing written.")
        return 1
    last = root / "dist" / args.slug / ".build"
    prev = last.read_text(encoding="utf-8").strip() if last.is_file() else ""
    # a share copy carries the stamp of the last build it was taken from
    stamp = args.stamp or (prev if STAMP_RE.match(prev) else next_stamp(last.parent, None))
    if args.stamp:
        next_stamp(last.parent, args.stamp)
    out = root / "dist" / f"{args.slug}-share"
    write_package(root, b, out, stamp, share=True)
    page = (out / "index.html").read_text(encoding="utf-8")
    problems = share_postcheck(b, page)
    kept_ids = {s.id for s in b.sections if s.share} | {p.id for p in b.parts}
    kept_ids |= {f"map-{m.id}" for m in b.maps} | {"home", "book"}
    if glossary_terms(b):
        kept_ids |= {"glossary", "b-chap-glossary"} | set(glossary_slugs([g.term for g in glossary_terms(b)]))
    a, z = page.find(MARK_START), page.find(MARK_END)
    for t in sorted(set(HREF_HASH.findall(page[a:z]))):
        if t not in kept_ids:
            print(f"warning share: link #{t} goes nowhere in the share copy")
    if problems:
        shutil.rmtree(out)
        for p in problems:
            print(f"error   share: {p}")
        print("share: post-check failed; the share copy was removed.")
        return 1
    n = len(kept_ids & {s.id for s in b.sections})
    print(f"wrote {out} (build {stamp}): {len(b.maps)} map(s), {len(b.parts)} part(s), {n} shared section(s)")
    print("post-check passed: no guard, pv, story, drill, ask or private text in the share copy")
    return 0


# ----------------------------------------------------------------------------- new


def cmd_new(root: Path, args: argparse.Namespace) -> int:
    slug = args.slug
    if not KEY_RE.match(slug):
        print("new: slug must be 3 to 40 characters of a-z, 0-9 and -")
        return 1
    bdir = root / "books" / slug
    if bdir.exists() or (root / "decks" / slug).exists():
        print(f"new: {slug} already exists under books/ or decks/")
        return 1
    keys = set()
    for p in (root / "books").glob("*/book.toml"):
        try:
            keys.add(tomllib.loads(p.read_text(encoding="utf-8")).get("key"))
        except (OSError, tomllib.TOMLDecodeError):
            pass
    key, n = slug, 2
    while key in keys:
        key, n = f"{slug[:36]}-{n}", n + 1
    for rel, text in scaffold(slug, key, dt.datetime.now().astimezone().date()).items():
        write_bytes(bdir / rel, text.encode("utf-8"))
    print(f"created {bdir} (storage key `{key}`)")
    print(f"next: prepdeck check {slug}  ·  build {slug}  ·  serve {slug}")
    return 0


def scaffold(slug: str, key: str, today: dt.date) -> dict[str, str]:
    brand = slug.replace("-", " ").title()
    files = {
        "book.toml": f'''# Prep book settings. Build with: prepdeck build {slug}
slug = "{slug}"                # folder name under books/ and dist/
key = "{key}"                  # browser storage prefix; unique among your books (BLD-C02)
brand = "{brand}"              # short name: sidebar, present mode, "<brand> prep book"
title = "{brand} · prep book"  # home heading
default_theme = "dark"         # "dark" | "light"
fun = "koi"                    # fun page: "koi" | "none"
# deliver_to = "~/prepbooks"   # optional: where `pack` copies the zip (or pass --to DIR)
# ask_title = "Questions to ask them"
# export_title = "{brand} notes"

[event]
date = {today.isoformat()}
start = "13:00"                # 24-hour local time
end = "14:00"
tz = "America/New_York"        # IANA zone; US zones show as ET, CT, MT, PT
medium = "Video call"
attendees = ["Alex Example", "Sam Sample"]   # also the default Who chips, plus Me and Other
line = "Everything for the meeting in one place: the map to present, the notes behind it, practice, and a notepad."
# share_line = "…"             # event line for `share` copies; default: date, time, medium, attendees

# Home board columns, left to right (2 to 5). Sections name one of these ids, or "ref".
[[columns]]
id = "today"
title = "Today"
subtitle = "The hour itself"

[[columns]]
id = "say"
title = "What I say"
subtitle = "Lines and points to make"

[[columns]]
id = "guard"
title = "What I guard"
subtitle = "Private: never on screen"

[reference]
title = "Reference"
subtitle = "Definitions and background"

# [notes]                      # defaults shown
# types = [["question","Question"],["answer","Answer heard"],["action","Action"],["decision","Decision"],["risk","Risk"]]
# speakers = [["alex","Alex"],["sam","Sam"],["me","Me"],["other","Other"]]

# [lint]                       # phrases flagged (warning) in maps, parts, ::: say and ::: q blocks
# forbidden = ["first", "only", "novel"]
# glossary_ignore = ["CEO"]    # capitalised words that need no glossary entry (AM, PM, ET, CT, MT, PT, OK, US, USA, ID always)

# Optional sidebar links (https only):
# [[links]]
# label = "Company site"
# href = "https://example.com"

# Optional story bank: content/stories/*.md with front matter id ("st-…"), label, title, summary, order.
''',
        "content/sections/01-agenda.md": """+++
id = "s-agenda"
column = "today"
title = "Agenda"
summary = "What happens when, and what I want out of it"
order = 10
+++

| Time | What |
|---|---|
| 0:00 | Introductions |
| 0:10 | Walk the [plan map](#map-plan) |
| 0:45 | Questions and next steps |

::: big
One outcome: agree the next step and who owns it.
:::
""",
        "content/sections/02-pitch.md": """+++
id = "s-pitch"
column = "say"
title = "The opening"
summary = "Two sentences to start with"
order = 10
+++

::: say
“Thanks for the time. I'd like to walk you through the plan in three parts and leave half the hour for your questions.”
:::

::: q
**For discussion:** what would make this worth a second meeting for you?
:::
""",
        "content/sections/03-hold.md": """+++
id = "s-hold"
column = "guard"
title = "What I hold back"
summary = "Pricing and internal details stay off screen"
private = true
order = 10
+++

::: guard
**Hold:** pricing, names of other customers, and internal timelines.
:::

If asked, offer to follow up in writing.
""",
        "content/sections/04-background.md": """+++
id = "s-background"
column = "ref"
title = "Background"
summary = "Facts worth having to hand"
order = 10
+++

<table class="kv">
<tr><td>Meeting</td><td>The first call; no decisions expected</td></tr>
<tr><td>Owner</td><td>The person who decides and answers for each step</td></tr>
</table>
""",
        "content/maps/plan.toml": """# A map is a page meant for screen sharing. layout = "sequence" or "columns".
id = "plan"                    # lowercase letters only
label = "Plan"                 # map tab and sidebar link
order = 1
title = "The plan in three steps"
subtitle = "Select any part to open it."
summary = "Why, what and how, in three parts"   # one line on the home quick card
layout = "sequence"
sources = "Source: our own notes, prepared for this meeting."

[[cascade]]                    # 0 to 3 labelled statements across the top
label = "GOAL"
text = "Agree a first step both sides can deliver."

[sequence]
heading = "The steps"
description = "Three parts, each answering one question"
parts = [                      # 1 to 8 numbered cards
  { part = "plan-why", label = "1 · Why", title = "Why now", text = "What problem are we solving?" },
  { part = "plan-what", label = "2 · What", title = "What we propose", text = "What would we do first?" },
  { part = "plan-how", label = "3 · How", title = "How it runs", text = "Who does what, and when?" },
]
supporting = [                 # 0 to 4 supporting cards
  { part = "plan-scope", label = "Boundaries", title = "What is out of scope", text = "What we will not do" },
]

# columns layout instead (total width 5, 1 to 4 columns):
# [[columns]]
# heading = "Our platform"
# description = "…"
# width = 2                    # 1 or 2
# grid = 2                     # cards per row: 1 or 2
# parts = [ { part = "plan-x", label = "On site", title = "…", text = "…" } ]
""",
        "content/parts/plan-why.md": """+++
id = "plan-why"
map = "plan"
eyebrow = "Part 1 of 3 · Why"
title = "Why now"
+++

The problem in one paragraph, written so it can be shown on screen.

::: q
**For discussion:** is this the problem you see too?
:::
""",
        "content/parts/plan-what.md": """+++
id = "plan-what"
map = "plan"
eyebrow = "Part 2 of 3 · What"
title = "What we propose"
+++

- A small first step with a clear owner
- A measure (KPI) we agree on before we start
""",
        "content/parts/plan-how.md": """+++
id = "plan-how"
map = "plan"
eyebrow = "Part 3 of 3 · How"
title = "How it runs"
+++

<div class="tree"><div class="tr"><div class="nd dark">Kick-off</div><div class="nd">Weekly check-in</div><div class="nd md">Review</div></div></div>
""",
        "content/parts/plan-scope.md": """+++
id = "plan-scope"
map = "plan"
eyebrow = "Boundaries"
title = "What is out of scope"
+++

Anything beyond the first step waits until the review.
""",
        "content/parts/sources.md": """+++
id = "sources"
title = "Sources"
eyebrow = "All sources"
+++

- Our own notes, prepared for this meeting.
""",
        "content/drill.toml": """# Questions they may ask. answer is Markdown; ::: guard blocks are private notes.
[[card]]
category = "Plan"
question = "Why should we start now rather than next quarter?"
answer = \"\"\"
::: say
“Because the first step is small and tells us within a month whether the rest is worth doing.”
:::
\"\"\"

[[card]]
category = "Objection"
question = "What does it cost?"
answer = \"\"\"
Offer to follow up in writing.

::: guard
**Hold:** no numbers on the call.
:::
\"\"\"
""",
        "content/glossary.toml": """# Glossary: acronyms and terms used in the book (optional file).
# An acronym needs `full` (shown when you hover it anywhere in the book); a plain term needs a `definition`.
# `check` warns about acronym-looking words in maps, parts and sections that are not listed here.
[[term]]
term = "KPI"
full = "Key performance indicator"
definition = "A number agreed in advance that says whether a step worked."

[[term]]
term = "Pilot"
definition = "A short, bounded trial with agreed success measures."
""",
        "content/ask.toml": """# Questions to ask them, in groups.
[[group]]
title = "Goals"
questions = [
  "What would a good outcome of this meeting be for you?",
  "Who else needs to be part of the decision?",
]
""",
    }
    return files


# ----------------------------------------------------------------------------- servers and tests


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def port_listening(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


class Server:
    """The package's own serve.py, started with --no-browser; the URL is read from its output (IMP-09)."""

    def __init__(self, pkg: Path, port: int) -> None:
        self.proc = subprocess.Popen(
            [sys.executable, "-u", str(pkg / "serve.py"), "--no-browser", "--port", str(port)],
            cwd=pkg,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            start_new_session=True,  # a Ctrl+C in the terminal reaches the builder, which stops this server
        )
        self.lines: queue.Queue[str] = queue.Queue()
        threading.Thread(target=self._pump, daemon=True).start()
        self.url = ""
        seen: list[str] = []
        started = time.monotonic()
        deadline = 10.0
        while deadline > 0:
            try:
                ln = self.lines.get(timeout=0.2)
            except queue.Empty:
                deadline -= 0.2
                if self.proc.poll() is not None:
                    break
                continue
            seen.append(ln.rstrip())
            m = re.search(r"(http://127\.0\.0\.1:(\d+)/index\.html)", ln)
            if m:
                self.url, self.port = m.group(1), int(m.group(2))
                break
        self.startup = time.monotonic() - started
        if not self.url:
            waited = time.monotonic() - started
            code = self.proc.poll()
            self.stop()
            while not self.lines.empty():
                seen.append(self.lines.get().rstrip())
            state = "still running" if code is None else f"exited with code {code}"
            out = " | ".join(x for x in seen if x) or "(no output)"
            raise RuntimeError(
                f"serve.py did not print its URL within {waited:.1f} s on port {port} ({state}); output: {out}"
            )
        for _ in range(50):
            if port_listening(self.port):
                break
            threading.Event().wait(0.1)

    def _pump(self) -> None:
        assert self.proc.stdout
        for ln in self.proc.stdout:
            self.lines.put(ln)

    def stop(self) -> None:
        if self.proc.poll() is None:
            self.proc.send_signal(signal.SIGINT)
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(5)


def http(
    port: int, method: str, path: str, body: bytes | None = None, host: str | None = None, length: int | None = None
) -> tuple[int, bytes, dict]:
    import http.client

    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        c.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        c.putheader("Host", host or f"127.0.0.1:{port}")
        if body is not None or length is not None:
            c.putheader("Content-Type", "text/markdown; charset=utf-8")
            c.putheader("Content-Length", str(length if length is not None else len(body or b"")))
        c.endheaders()
        if body:
            c.send(body)
        r = c.getresponse()
        return r.status, r.read(), {k.lower(): v for k, v in r.getheaders()}
    finally:
        c.close()


NOTE_SAMPLE = """---
id: n-test{n}-abcde
title: "server test"
created: 2026-12-04T11:15:41-05:00
updated: 2026-12-04T11:15:47-05:00
tz: America/New_York
where: "Home"
link: home
anchor: ""
quote: ""
presenting: false
type: ""
speaker: ""
book: test
---

Server test note.
"""


class Results:
    def __init__(self) -> None:
        self.rows: list[tuple[str, bool, str]] = []

    def add(self, name: str, ok: bool, detail: str = "") -> bool:
        self.rows.append((name, ok, detail))
        print(f"{'PASS' if ok else 'FAIL'} {name}" + (f": {detail}" if detail else ""))
        return ok

    @property
    def failed(self) -> int:
        return sum(1 for _, ok, _ in self.rows if not ok)


def server_tests(pkg: Path, res: Results, ports: set[int], servers: list[Server]) -> None:
    srv = Server(pkg, free_port())
    servers.append(srv)
    ports.add(srv.port)
    p = srv.port
    name = "2026-12-04_1115_n-test1-abcde.md"
    note = NOTE_SAMPLE.format(n=1).encode()
    try:
        st, _, hd = http(p, "GET", "/index.html")
        res.add(
            "T-33 static page served with Cache-Control: no-store",
            st == 200 and hd.get("cache-control") == "no-store",
            f"{st}",
        )
        st, _, _ = http(p, "GET", "/api/notes", host="evil.example")
        res.add("T-33 wrong Host → 403", st == 403, f"{st}")
        st, _, _ = http(p, "PUT", "/api/notes/../../evil.md", body=b"x")
        st2, _, _ = http(p, "PUT", "/api/notes/bad-name.md", body=b"x")
        res.add("T-33 bad note name → 400", st2 == 400 and st in (400, 404), f"{st2}, traversal {st}")
        st, _, _ = http(p, "PUT", f"/api/notes/{name}", body=b"")
        res.add("T-33 empty body → 413", st == 413, f"{st}")
        st, _, _ = http(p, "PUT", f"/api/notes/{name}", length=1_000_001)
        res.add("T-33 oversize body → 413", st == 413, f"{st}")
        st, _, _ = http(p, "PUT", f"/api/notes/{name}", body=note)
        ok = st == 200 and (pkg / "notes" / name).read_bytes() == note
        st, data, _ = http(p, "GET", "/api/notes")
        listed = st == 200 and any(n["name"] == name for n in json.loads(data)["notes"])
        st_d, _, _ = http(p, "DELETE", f"/api/notes/{name}")
        st_d2, _, _ = http(p, "DELETE", f"/api/notes/{name}")
        res.add(
            "T-33 PUT, GET and DELETE round trip",
            ok and listed and st_d == 200 and st_d2 == 404 and not (pkg / "notes" / name).exists(),
            f"put ok={ok} listed={listed} delete {st_d} again {st_d2}",
        )
        (pkg / "notes" / name).write_bytes(note)
        st, _, _ = http(p, "DELETE", "/xxxxxxxxxx" + name)
        survived = (pkg / "notes" / name).exists()
        res.add(
            "T-34 DELETE outside /api/notes/ → 404, note kept", st == 404 and survived, f"{st}, note kept={survived}"
        )
        (pkg / "notes" / name).unlink(missing_ok=True)
        st, data, _ = http(p, "GET", "/notes/")
        listing = b"README.md" in data and st == 200
        res.add("T-35 /notes/ directory listing refused", st in (403, 404) and not listing, f"{st}")
    finally:
        srv.stop()
    srv2 = Server(pkg, p)
    servers.append(srv2)
    ports.add(srv2.port)
    res.add(
        "T-37 restart binds the same port at once",
        srv2.port == p,
        f"{p} → {srv2.port}, started in {srv.startup:.1f} s then {srv2.startup:.1f} s",
    )
    srv2.stop()


def find_node_modules(arg: str | None) -> Path | None:
    for cand in (arg, os.environ.get("PREPDECK_NODE_MODULES")):
        if cand:
            p = Path(cand).expanduser().resolve()
            return p if (p / "jsdom").is_dir() else None
    return None


def run_smoke(root: Path, nm: Path, index: Path, url: str | None, res: Results, label: str) -> None:
    smoke = tpl_dir(root) / "smoke.mjs"
    cmd = ["node", str(smoke), str(index)] + ([url] if url else [])
    env = dict(os.environ, NODE_PATH=str(nm))
    try:
        r = subprocess.run(cmd, cwd=nm.parent, env=env, capture_output=True, text=True, timeout=600, check=False)
    except subprocess.TimeoutExpired:
        res.add(f"smoke {label}", False, "timed out after 600 s")
        return
    lines = (r.stdout + r.stderr).splitlines()
    passed = sum(1 for ln in lines if ln.startswith("PASS"))
    fails = [ln for ln in lines if ln.startswith("FAIL")]
    for ln in fails:
        print(f"  {label}: {ln}")
    if r.returncode and not fails:
        for ln in lines[-15:]:
            print(f"  {label}| {ln}")
    res.add(f"smoke {label}", r.returncode == 0, f"{passed} passed, {len(fails)} failed, exit {r.returncode}")


def run_browser(root: Path, pkg: Path, res: Results, ports: set[int], servers: list[Server]) -> None:
    try:
        from playwright.sync_api import sync_playwright  # type: ignore[import-not-found]
    except ImportError:
        print(
            "SKIP --browser: playwright is not importable (uv run --with playwright … and `playwright install chromium`)"
        )
        return
    checks = (tpl_dir(root) / "checks.js").read_text(encoding="utf-8")
    srv = Server(pkg, free_port())
    servers.append(srv)
    ports.add(srv.port)
    try:
        with sync_playwright() as pw:
            try:
                br = pw.chromium.launch()
            except Exception as e:  # noqa: BLE001 - report and skip
                print(f"SKIP --browser: Chromium did not start ({str(e).splitlines()[0]})")
                return
            for label, url, served in (("served", srv.url, True), ("file://", (pkg / "index.html").as_uri(), False)):
                page = br.new_context().new_page()
                errs: list[str] = []
                page.on("pageerror", lambda e, errs=errs: errs.append(str(e)))
                page.on("console", lambda m, errs=errs: errs.append(m.text) if m.type == "error" else None)
                page.goto(url)
                page.add_script_tag(content=checks)
                rows = page.evaluate("o => runChecks(window, o)", {"served": served})
                bad = [r for r in rows if not r.get("ok")]
                for r in bad:
                    print(f"  browser {label}: FAIL {r.get('name')}: {r.get('detail', '')}")
                res.add(
                    f"browser {label}",
                    not bad and not errs,
                    f"{len(rows) - len(bad)} passed, {len(bad)} failed, {len(errs)} page error(s)",
                )
                page.context.close()
            br.close()
    finally:
        srv.stop()


def test_package(root: Path, pkg: Path, node_modules: str | None, browser: bool) -> int:
    res = Results()
    ports: set[int] = set()
    servers: list[Server] = []
    with tempfile.TemporaryDirectory(prefix="prepdeck-test-") as tmp:
        copy = Path(tmp) / pkg.name
        shutil.copytree(pkg, copy)
        try:
            print(f"== server tests ({copy / 'serve.py'})")
            try:
                server_tests(copy, res, ports, servers)
            except Exception as e:  # noqa: BLE001 - a crash is a failed test, not a traceback
                res.add("server tests", False, f"{type(e).__name__}: {e}")
            nm = find_node_modules(node_modules)
            if not shutil.which("node"):
                res.add("smoke", False, "node is not installed; install Node.js 18 or newer")
            elif nm is None:
                res.add(
                    "smoke",
                    False,
                    "jsdom not found: run `npm install jsdom@26` in a folder of your choosing, then pass "
                    "--node-modules <that folder>/node_modules or set PREPDECK_NODE_MODULES",
                )
            elif not (tpl_dir(root) / "smoke.mjs").is_file():
                res.add("smoke", False, "template/smoke.mjs is missing")
            else:
                print("== smoke (jsdom, no server)")
                run_smoke(root, nm, copy / "index.html", None, res, "without server")
                print("== smoke (jsdom, served)")
                srv = Server(copy, free_port())
                servers.append(srv)
                ports.add(srv.port)
                try:
                    run_smoke(root, nm, copy / "index.html", srv.url, res, "served")
                finally:
                    srv.stop()
            if browser:
                run_browser(root, copy, res, ports, servers)
            leftovers = (
                sorted(n.name for n in (copy / "notes").iterdir() if n.name != "README.md")
                if (copy / "notes").is_dir()
                else []
            )
            res.add("cleanup: notes/ holds only README.md", not leftovers, ", ".join(leftovers[:5]))
        finally:
            for s in servers:
                s.stop()
            alive = [s.proc.pid for s in servers if s.proc.poll() is None]
            listening = sorted(p for p in ports if port_listening(p))
            res.add(
                "T-36 no server left running, no port left listening",
                not alive and not listening,
                f"ports used {sorted(ports)}; alive {alive}; listening {listening}",
            )
    print(f"{len(res.rows) - res.failed} passed, {res.failed} failed")
    return 1 if res.failed else 0


def cmd_test(root: Path, args: argparse.Namespace) -> int:
    if args.dir:
        pkg = Path(args.dir).resolve()
    else:
        code, _, _ = do_build(root, args.slug, args.stamp)
        if code:
            return code
        pkg = root / "dist" / args.slug
    return test_package(root, pkg, args.node_modules, args.browser)


# ----------------------------------------------------------------------------- pack


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write_zip(pkg: Path, slug: str, zpath: Path, when: dt.date) -> None:
    stamp = (when.year, when.month, when.day, 0, 0, 0)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for d in ("", "assets/", "assets/fonts/", "notes/"):
            zi = zipfile.ZipInfo(f"{slug}/{d}", stamp)
            zi.external_attr = (0o40755 << 16) | 0x10
            z.writestr(zi, b"")
        for rel in PACKAGE_FILES:
            zi = zipfile.ZipInfo(f"{slug}/{rel}", stamp)
            zi.external_attr = (0o100755 if rel == "serve.py" else 0o100644) << 16
            zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, (pkg / rel).read_bytes())


def cmd_pack(root: Path, args: argparse.Namespace) -> int:
    code, b, stamp = do_build(root, args.slug, args.stamp)
    if code or b is None:
        return 1
    pkg = root / "dist" / args.slug
    if args.no_test:
        print("pack: tests skipped (--no-test)")
    elif test_package(root, pkg, args.node_modules, args.browser):
        print("pack: tests failed; no zip written (use --no-test to pack anyway).")
        return 1
    day = dt.date.fromisoformat(stamp.split(".")[0])
    zpath = root / "dist" / f"{args.slug}_{day.isoformat()}.zip"
    write_zip(pkg, args.slug, zpath, day)
    digest = sha256(zpath)
    size = zpath.stat().st_size
    print(f"packed {zpath} ({size // 1024} KB)")
    print(f"SHA-256 {digest}  {zpath.name}")
    if size > ZIP_WARN_BYTES:
        print(f"warning BLD-C10 the zip is {size // 1024} KB (over 1 MB)")
    dest = args.to or b.deliver_to
    if dest:
        ddir = Path(dest).expanduser().resolve()
        ddir.mkdir(parents=True, exist_ok=True)
        target = ddir / zpath.name
        shutil.copyfile(zpath, target)
        got = sha256(target)
        if got != digest:
            print(f"pack: copy to {target} has SHA-256 {got}, not {digest}")
            return 1
        unz = ddir / args.slug
        with zipfile.ZipFile(target) as z:
            for rel in PACKAGE_FILES:
                write_bytes(unz / rel, z.read(f"{args.slug}/{rel}"))
        (unz / "serve.py").chmod(0o755)
        print(f"delivered {target} (SHA-256 matches) and refreshed {unz} (notes there were kept)")
    return 0


# ----------------------------------------------------------------------------- serve, check, build


def cmd_check(root: Path, args: argparse.Namespace) -> int:
    rep, b = run_checks(root, args.slug)
    rep.print()
    if b and not rep.errors:
        nq = sum(len(g.questions) for g in b.ask)
        print(
            f"{args.slug}: {len(b.sections)} sections ({sum(s.private for s in b.sections)} private), "
            f"{len(b.stories)} stories, {len(b.maps)} maps, {len(b.parts)} parts, "
            f"{len(b.drill)} drill cards, {len(b.ask)} ask groups ({nq} questions)"
        )
    return 1 if rep.errors else 0


def cmd_build(root: Path, args: argparse.Namespace) -> int:
    return do_build(root, args.slug, args.stamp)[0]


def cmd_serve(root: Path, args: argparse.Namespace) -> int:
    code, _, _ = do_build(root, args.slug, args.stamp)
    if code:
        return code
    pkg = root / "dist" / args.slug
    cmd = [sys.executable, str(pkg / "serve.py"), "--port", str(args.port)]
    if args.no_browser:
        cmd.append("--no-browser")
    proc = subprocess.Popen(cmd, cwd=pkg)

    def stop(*_: object) -> None:
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    try:
        return proc.wait()
    except KeyboardInterrupt:
        if proc.poll() is None:
            proc.send_signal(signal.SIGINT)
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(5)
        print("serve: stopped.")
        return 0


# ----------------------------------------------------------------------------- selftest


def make_fixture_root(root: Path, tmp: Path) -> Path:
    r = tmp / "root"
    shutil.copytree(tpl_dir(root), r / "template")
    (r / "books").mkdir(parents=True)
    return r


def apply_fixture(r: Path, fx: Path) -> dict:
    spec = tomllib.loads((fx / "fixture.toml").read_text(encoding="utf-8"))
    bdir = r / "books" / "fixture"
    for rel, text in scaffold("fixture", "fixture", dt.date(2026, 12, 4)).items():
        write_bytes(bdir / rel, text.encode("utf-8"))
    over = fx / "book"
    if over.is_dir():
        for p in sorted(over.rglob("*")):
            if p.is_file():
                write_bytes(bdir / p.relative_to(over), p.read_bytes())
    for rel in spec.get("remove", []):
        (bdir / rel).unlink()
    for rel, text in spec.get("append", {}).items():
        with (bdir / rel).open("a", encoding="utf-8") as fh:
            fh.write("\n" + text)
    if spec.get("pad_kb"):
        pad = "\n".join(
            f"Padding paragraph {i}: " + "lorem ipsum dolor sit amet " * 3 for i in range(spec["pad_kb"] * 1024 // 100)
        )
        write_bytes(
            bdir / "content/sections/99-pad.md",
            f'+++\nid = "s-pad"\ncolumn = "ref"\ntitle = "Padding"\n+++\n\n{pad}\n'.encode(),
        )
    if spec.get("twin_key"):
        for rel, text in scaffold("twin", "fixture", dt.date(2026, 12, 4)).items():
            write_bytes(r / "books" / "twin" / rel, text.encode("utf-8"))
    return spec


def build_bytes(pkg: Path) -> dict[str, bytes]:
    return {
        str(p.relative_to(pkg)): p.read_bytes() for p in sorted(pkg.rglob("*")) if p.is_file() and p.name != ".build"
    }


def cmd_selftest(root: Path, args: argparse.Namespace) -> int:
    res = Results()
    fixtures = sorted((PKG / "fixtures").glob("*/fixture.toml"))
    print(f"== T-40 checks against {len(fixtures)} fixture(s)")
    with tempfile.TemporaryDirectory(prefix="prepdeck-self-") as tmp:
        r = make_fixture_root(root, Path(tmp))
        for rel, text in scaffold("fixture", "fixture", dt.date(2026, 12, 4)).items():
            write_bytes(r / "books" / "fixture" / rel, text.encode("utf-8"))
        rep, _ = run_checks(r, "fixture")
        own = [f for f in rep.items if f.check != "TPL"]  # template findings belong to the template, not the book
        res.add(
            "scaffold passes every check with no findings", not own, "; ".join(f"{f.check} {f.msg}" for f in own[:3])
        )
    for fxt in fixtures:
        fx = fxt.parent
        with tempfile.TemporaryDirectory(prefix="prepdeck-fx-") as tmp:
            r = make_fixture_root(root, Path(tmp))
            spec = apply_fixture(r, fx)
            rep, _ = run_checks(r, "fixture")
            want, sev = spec["expect"], spec.get("severity", "error")
            hits = [f for f in rep.items if f.check == want and f.severity == sev]
            sample = (
                f"{rep.where(hits[0])}: {hits[0].msg}"
                if hits
                else "; ".join(f"{f.check} {f.msg}" for f in rep.items[:3])
            )
            res.add(f"T-40 {fx.name} → {want} {sev}", bool(hits), sample)
    print("== T-41 determinism")
    for slug in args.books or [p.parent.name for p in sorted((root / "books").glob("*/book.toml"))]:
        with tempfile.TemporaryDirectory(prefix="prepdeck-det-") as tmp:
            r = Path(tmp) / "root"
            shutil.copytree(tpl_dir(root), r / "template")
            shutil.copytree(root / "books", r / "books")
            outs = []
            for stamp in ("2026-12-04.1", "2026-12-04.1", "2027-01-02.7"):
                code, _, _ = do_build(r, slug, stamp, quiet=True)
                if code:
                    res.add(f"T-41 {slug} builds", False)
                    break
                outs.append(build_bytes(r / "dist" / slug))
            else:
                same = outs[0] == outs[1]
                norm = {k: v.replace(b"2027-01-02.7", b"2026-12-04.1") for k, v in outs[2].items()}
                res.add(f"T-41 {slug}: same stamp gives identical bytes", same)
                res.add(f"T-41 {slug}: other stamp differs only in the stamp", norm == outs[0] and outs[2] != outs[0])
                z1, z2 = Path(tmp) / "a.zip", Path(tmp) / "b.zip"
                write_zip(r / "dist" / slug, slug, z1, dt.date(2026, 12, 4))
                write_zip(r / "dist" / slug, slug, z2, dt.date(2026, 12, 4))
                res.add(f"T-41 {slug}: zip bytes are reproducible", z1.read_bytes() == z2.read_bytes())
    if args.zip:
        print("== T-42 smoke against a fresh unzip")
        for zp in args.zip:
            with tempfile.TemporaryDirectory(prefix="prepdeck-unzip-") as tmp:
                with zipfile.ZipFile(zp) as z:
                    names = z.namelist()
                    tops = {n.split("/")[0] for n in names}
                    z.extractall(tmp)
                top = next(iter(tops))
                want = {f"{top}/{f}" for f in PACKAGE_FILES}
                res.add(
                    f"T-42 {Path(zp).name}: one top folder, package files only",
                    len(tops) == 1 and {n for n in names if not n.endswith("/")} == want,
                )
                code = test_package(root, Path(tmp) / top, args.node_modules, False)
                res.add(f"T-42 {Path(zp).name}: suite passes from the unzipped folder", code == 0)
    print(f"selftest: {len(res.rows) - res.failed} passed, {res.failed} failed")
    return 1 if res.failed else 0


# ----------------------------------------------------------------------------- main


def load_deck_module():
    """deck.py builds presentations from decks/<slug>/."""
    from prepdeck import deck

    return deck


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="prepdeck", description=__doc__.split("\n\n")[0])
    ap.add_argument("--version", action="version", version=f"prepdeck {__version__}")
    ap.add_argument(
        "--root",
        default=os.environ.get("PREPDECK_HOME") or os.getcwd(),
        help="workspace holding books/, decks/ and dist/ (default: $PREPDECK_HOME, else the current folder)",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name: str, fn, help_: str, slug: bool = True):
        p = sub.add_parser(name, help=help_)
        if slug:
            p.add_argument("slug")
        p.set_defaults(fn=fn)
        return p

    add("new", cmd_new, "scaffold books/<slug>/ (or decks/<slug>/ with --deck)").add_argument(
        "--deck", action="store_true", help="scaffold a presentation in decks/<slug>/ instead of a prep book"
    )
    add("check", cmd_check, "validate a book's or deck's sources")
    for name, fn, h in (
        ("build", cmd_build, "compile to dist/<slug>/"),
        ("share", cmd_share, "write dist/<slug>-share/"),
    ):
        add(name, fn, h).add_argument("--stamp", help="build stamp YYYY-MM-DD.N (default: next for today)")
    sp = add("serve", cmd_serve, "build, then run the built serve.py")
    sp.add_argument("--stamp")
    sp.add_argument("--port", type=int, default=4611)
    sp.add_argument("--no-browser", action="store_true")
    for name, fn, h in (
        ("test", cmd_test, "build, then run the server tests and the smoke suite"),
        ("pack", cmd_pack, "build, test and zip"),
    ):
        p = add(name, fn, h)
        p.add_argument("--stamp")
        p.add_argument(
            "--browser", action="store_true", help="also run checks.js in Chromium through Playwright, if importable"
        )
        p.add_argument("--node-modules", help="node_modules folder holding jsdom (or set PREPDECK_NODE_MODULES)")
        if name == "test":
            p.add_argument("--dir", help="test this built package folder instead of building")
        else:
            p.add_argument("--to", help="copy the zip here (default: deliver_to in book.toml)")
            p.add_argument("--no-test", action="store_true", help="pack without running the tests")
    st = add("selftest", cmd_selftest, "T-40 fixtures, T-41 determinism, T-42 (with --zip)", slug=False)
    st.add_argument("books", nargs="*", help="books for T-41 (default: all)")
    st.add_argument("--zip", action="append", help="a packed zip to unzip and test (T-42); repeatable")
    st.add_argument("--node-modules")
    args = ap.parse_args(argv)
    if signal.getsignal(signal.SIGINT) is signal.SIG_IGN:
        # started in the background: take SIGINT again, so the servers we start (which inherit it) can be stopped
        signal.signal(signal.SIGINT, signal.default_int_handler)
    root = Path(args.root).resolve()
    try:
        slug = getattr(args, "slug", None)
        if args.cmd == "new" and args.deck:
            return load_deck_module().cmd_new(root, args)
        if slug and args.cmd != "new":
            deck = load_deck_module()
            if deck.is_deck(root, slug):
                return deck.COMMANDS[args.cmd](root, args)
        return args.fn(root, args)
    except TemplateError as e:
        print(f"error   TPL      {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
