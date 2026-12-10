"""Presentation decks for prepdeck.

    decks/<slug>/deck.toml          title, presenters, theme, fonts, lint
    decks/<slug>/glossary.toml      [[term]] term, full, definition (optional)
    decks/<slug>/slides/NN-id.md    TOML front matter (layout and its fields) + speaker notes
    decks/<slug>/charts/*.svg       SVGs for `chart` slides
    decks/<slug>/html/*.html        bodies for `html` slides; hooks/*.js their behaviour; deck.css extra styles

prepdeck hands every command for a slug under decks/ to this module. Output: dist/<slug>/index.html,
assets/fonts.css, assets/fonts/LICENSE.txt and README.md; it opens by double-click, offline.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import subprocess
import tempfile
import webbrowser
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from prepdeck import cli as rb

LAYOUTS = ("cover", "statement", "stats", "compare", "cards", "bars", "rows", "chart", "text", "close", "html")
THEMES = ("light", "dark", "accent")
SLIDE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
RESERVED_IDS = {"glossary", "stage", "viewport", "progress", "blackout", "toast", "help", "navpanel"}
COLOR_RE = re.compile(r"^(#[0-9A-Fa-f]{3,8}|var\(--[a-z0-9-]+\)|[a-z]+)$")
CSS_VAR_KEYS = {
    "ink": "ink",
    "ink_2": "ink-2",
    "paper": "paper",
    "paper_2": "paper-2",
    "accent": "accent",
    "accent_text": "accent-text",
    "eyebrow_dark": "eyebrow-d",
    "second": "second",
    "second_text": "second-text",
    "third": "third",
    "accent_bg": "accent-bg",
    "accent_bg_text": "accent-bg-text",
    "text_light": "txt-l",
    "body_light": "body-l",
    "muted_light": "muted-l",
    "text_dark": "txt-d",
    "body_dark": "body-d",
    "muted_dark": "muted-d",
    "serif": "serif",
    "sans": "sans",
}
PRESETS: dict[str, dict[str, str]] = {
    # oak: charred oak, parchment, amber and signal blue
    "oak": {},
    "slate": {
        "ink": "#0F1720",
        "ink_2": "#17212C",
        "paper": "#F3F5F7",
        "paper_2": "#FFFFFF",
        "accent": "#3DD6C6",
        "accent_text": "#0B6B63",
        "eyebrow_dark": "#7FE3D8",
        "second": "#8AB4FF",
        "second_text": "#1F4FA3",
        "accent_bg": "#3DD6C6",
        "accent_bg_text": "#08302C",
        "text_light": "#0F1720",
        "body_light": "#33414F",
        "muted_light": "#5B6875",
        "text_dark": "#F5F8FA",
        "body_dark": "#CBD5DF",
        "muted_dark": "#93A1AE",
    },
}
DECK_PACKAGE = ["index.html", "assets/fonts.css", "assets/fonts/LICENSE.txt", "README.md"]
CLICK_RE = re.compile(r"\bCLICK\b")
DASH_RE = re.compile(r"—|\s–\s")
REMOTE_RE = re.compile(
    r"""(?:src|href|xlink:href)\s*=\s*["']?\s*(?:https?:)?//|url\(\s*["']?\s*(?:https?:)?//""", re.IGNORECASE
)
SCRIPT_RE = re.compile(r"<script\b", re.IGNORECASE)
HANDLER_RE = re.compile(r"\son[a-z]+\s*=", re.IGNORECASE)
CHECK_NAMES = {
    "DCK-C01": "slide ids",
    "DCK-C02": "layout fields",
    "DCK-C03": "click builds",
    "DCK-C04": "speaker notes",
    "DCK-C05": "remote resources and scripts",
    "DCK-C06": "files",
    "DCK-C07": "fit on the slide",
    "DCK-C08": "dashes and forbidden phrases",
    "DCK-C09": "glossary",
    "DCK-C10": "glossary coverage",
    "DCK-C11": "output size",
}

# Allowed front matter keys per layout, on top of COMMON.
COMMON = {"id", "layout", "theme", "title", "nav_title", "eyebrow", "source", "lead", "lead_build", "class", "order"}
LAYOUT_KEYS: dict[str, set[str]] = {
    "cover": {"subtitle", "byline"},
    "statement": {"quote", "attribution", "statement", "statement_build"},
    "stats": {"stat"},
    "compare": {"card", "pills", "pills_build"},
    "cards": {"card", "columns"},
    "bars": {"caption", "bar", "max"},
    "rows": {"row", "head"},
    "chart": {"svg", "width", "caption", "legend", "event"},
    "text": {"text"},
    "close": {"quote", "byline", "small"},
    "html": {"file", "script", "steps"},
}
ITEM_KEYS = {
    "stat": {"value", "low", "prefix", "suffix", "decimals", "from", "caption", "accent", "build"},
    "card": {"tag", "heading", "text", "value", "items", "accent", "build"},
    "bar": {"label", "note", "value", "prefix", "suffix", "decimals", "unit", "color", "build"},
    "row": {"when", "what", "means", "build"},
    "event": {"label", "text", "build"},
    "legend": {"label", "color"},
}
LIMITS = {"stat": 4, "card": 6, "bar": 6, "row": 6, "event": 4, "items": 6}


# ----------------------------------------------------------------------------- model


@dataclass
class Slide:
    path: Path
    src: str
    fm: dict
    notes: str
    notes_line: int
    order: float = 0.0
    id: str = ""
    layout: str = ""
    theme: str = ""
    title: str = ""
    builds: list[int] = field(default_factory=list)
    steps: int = 0
    html: str = ""
    visible: str = ""
    script: str = ""


@dataclass
class Deck:
    slug: str
    dir: Path
    toml_path: Path
    toml_src: str
    title: str = ""
    subtitle: str = ""
    presenters: list[str] = field(default_factory=list)
    date: str = ""
    default_theme: str = "dark"
    page_numbers: bool = True
    deliver_to: str = ""
    theme_vars: dict[str, str] = field(default_factory=dict)
    fonts_css: Path | None = None
    fonts_license: Path | None = None
    css_files: list[Path] = field(default_factory=list)
    dashes: str = "warn"
    forbidden: list[str] = field(default_factory=list)
    glossary_ignore: list[str] = field(default_factory=list)
    glossary: list[rb.GlossTerm] = field(default_factory=list)
    glossary_path: Path | None = None
    glossary_src: str = ""
    slides: list[Slide] = field(default_factory=list)


def deck_dir(root: Path, slug: str) -> Path:
    return root / "decks" / slug


def is_deck(root: Path, slug: str) -> bool:
    return (deck_dir(root, slug) / "deck.toml").is_file()


def tpl_dir(root: Path) -> Path:
    return rb.tpl_dir(root) / "deck"


def inside(base: Path, rel: str) -> Path | None:
    p = (base / rel).resolve()
    try:
        p.relative_to(base.resolve())
    except ValueError:
        return None
    return p


def load_deck(root: Path, slug: str, rep: rb.Report) -> Deck | None:
    ddir = deck_dir(root, slug)
    tpath = ddir / "deck.toml"
    got = rb.read_toml(tpath, rep)
    if got is None:
        return None
    raw, src = got
    allowed = {
        "slug",
        "title",
        "subtitle",
        "presenters",
        "date",
        "default_theme",
        "page_numbers",
        "deliver_to",
        "theme",
        "fonts",
        "css",
        "lint",
    }
    f = rb.Fields(raw, rep, tpath, 1, "deck.toml", allowed)
    d = Deck(slug=slug, dir=ddir, toml_path=tpath, toml_src=src)
    if f.text("slug", slug) != slug:
        rep.err("SRC", tpath, rb.line_of(src, "slug"), f"slug must match the folder name `{slug}`")
    d.title = f.text("title", required=True)
    d.subtitle = f.text("subtitle")
    pres = f.get("presenters", list, [])
    d.presenters = [p.strip() for p in pres if isinstance(p, str) and p.strip()]
    d.date = f.text("date")
    d.default_theme = f.text("default_theme", "dark")
    if d.default_theme not in THEMES:
        rep.err("SRC", tpath, rb.line_of(src, "default_theme"), f"default_theme must be one of {', '.join(THEMES)}")
        d.default_theme = "dark"
    d.page_numbers = bool(f.get("page_numbers", bool, True))
    d.deliver_to = f.text("deliver_to")
    th = rb.Fields(
        raw.get("theme", {}), rep, tpath, rb.line_of(src, "[theme]"), "[theme]", {"preset"} | set(CSS_VAR_KEYS)
    )
    preset = th.text("preset", "oak")
    if preset not in PRESETS:
        rep.err("SRC", tpath, rb.line_of(src, "preset"), f"[theme] preset must be one of {', '.join(PRESETS)}")
        preset = "oak"
    d.theme_vars = dict(PRESETS[preset])
    for k in CSS_VAR_KEYS:
        v = th.text(k)
        if v:
            if re.search(r"[;{}<>]", v):
                rep.err("SRC", tpath, rb.line_of(src, k), f"[theme] {k}: not a plain CSS value")
            else:
                d.theme_vars[k] = v
    fo = rb.Fields(raw.get("fonts", {}), rep, tpath, rb.line_of(src, "[fonts]"), "[fonts]", {"css", "license"})
    for key in ("css", "license"):
        v = fo.text(key)
        if v:
            p = Path(v).expanduser()
            p = p if p.is_absolute() else (ddir / p)
            if not p.is_file():
                rep.err("DCK-C06", tpath, rb.line_of(src, key), f"[fonts] {key}: no file at {p}")
            elif key == "css":
                d.fonts_css = p
            else:
                d.fonts_license = p
    if d.fonts_css and not d.fonts_license:
        rep.warn(
            "DCK-C06",
            tpath,
            rb.line_of(src, "[fonts]"),
            "[fonts] css is set without `license`; add the fonts' licence file",
        )
    for v in f.get("css", list, []):
        p = inside(ddir, v) if isinstance(v, str) else None
        if p is None or not p.is_file():
            rep.err("DCK-C06", tpath, rb.line_of(src, "css"), f"css: no file `{v}` inside the deck folder")
        else:
            d.css_files.append(p)
    lf = rb.Fields(
        raw.get("lint", {}), rep, tpath, rb.line_of(src, "[lint]"), "[lint]", {"forbidden", "glossary_ignore", "dashes"}
    )
    d.forbidden = [w for w in lf.get("forbidden", list, []) if isinstance(w, str) and w.strip()]
    d.glossary_ignore = [w for w in lf.get("glossary_ignore", list, []) if isinstance(w, str)]
    d.dashes = lf.text("dashes", "warn")
    if d.dashes not in ("warn", "error", "off"):
        rep.err("SRC", tpath, rb.line_of(src, "dashes"), "[lint] dashes must be warn, error or off")
        d.dashes = "warn"
    gp = ddir / "glossary.toml"
    if gp.is_file():
        g = rb.read_toml(gp, rep)
        if g:
            graw, gsrc = g
            d.glossary_path, d.glossary_src = gp, gsrc
            line = 1
            for t in graw.get("term", []) if isinstance(graw.get("term", []), list) else []:
                line = rb.line_of(gsrc, "[[term]]", line + 1 if line > 1 else 1)
                tf = rb.Fields(t, rep, gp, line, "[[term]]", {"term", "full", "definition"})
                d.glossary.append(rb.GlossTerm(tf.text("term"), tf.text("full"), tf.text("definition"), line))
    sdir = ddir / "slides"
    files = sorted(sdir.glob("*.md")) if sdir.is_dir() else []
    if not files:
        rep.err("SRC", sdir, 0, "no slides: add slides/NN-name.md files")
    for p in files:
        s = load_slide(p, d, rep)
        if s:
            d.slides.append(s)
    d.slides.sort(key=lambda s: (s.order, s.path.name))
    return d


def load_slide(p: Path, d: Deck, rep: rb.Report) -> Slide | None:
    got = rb.read_front(p, rep)
    if got is None:
        return None
    fm, body, src, line0 = got
    s = Slide(path=p, src=src, fm=fm, notes=body.strip(), notes_line=line0)
    lay = fm.get("layout")
    if lay not in LAYOUTS:
        rep.err("DCK-C02", p, 2, f"layout must be one of {', '.join(LAYOUTS)} (got {lay!r})")
        return None
    s.layout = lay
    f = rb.Fields(fm, rep, p, 2, "front matter", COMMON | LAYOUT_KEYS[lay])
    m = re.match(r"^(\d+)", p.stem)
    s.order = float(f.get("order", (int, float), int(m.group(1)) if m else 0))
    s.id = f.text("id", re.sub(r"^\d+-", "", p.stem))
    s.theme = f.text("theme", "light" if lay == "text" and d.default_theme == "accent" else d.default_theme)
    if s.theme not in THEMES:
        rep.err("DCK-C02", p, rb.line_of(src, "theme"), f"theme must be one of {', '.join(THEMES)}")
        s.theme = d.default_theme
    s.title = f.text("title")
    return s


# ----------------------------------------------------------------------------- rendering helpers


def inline(s: str) -> str:
    """Inline Markdown: **bold**, *highlight* (accent colour), `code`, and line breaks from newlines."""
    out = rb._MD.renderInline(s.strip())
    out = out.replace("<em>", '<span class="hl">').replace("</em>", "</span>")
    return out.replace("\n", "<br>")


class Seq:
    """Entrance delays in ms, staggered in reading order."""

    def __init__(self, start: int = 400, step: int = 180) -> None:
        self.t, self.step = start, step

    def next(self) -> int:
        t = self.t
        self.t += self.step
        return t


def anim(cls: str, build: int, d: int, extra: str = "") -> str:
    """class/style attributes: a click build (frag) or an entrance animation (a, with delay)."""
    if build:
        return f'class="{cls} frag" data-step="{build}"'.replace('class=" ', 'class="')
    return f'class="{cls} a{extra}" style="--d:{d}"'.replace('class=" ', 'class="')


def places(v: float) -> int:
    """Decimal places a number is written with (1.50 -> 1, 3 -> 0)."""
    return len(repr(float(v)).split(".")[1].rstrip("0")) if isinstance(v, float) else 0


def num_attrs(v: Any, prefix: str, suffix: str, decimals: int | None, frm: Any, delay: int) -> tuple[str, str]:
    """data-count attributes and the final text for a number; plain text for a string."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return "", rb.txt(str(v))
    dec = decimals if decimals is not None else places(v)
    final = f"{abs(v):,.{dec}f}"
    attrs = f' data-count="{abs(v)}" data-dec="{dec}" data-delay="{delay + 100}"'
    if prefix:
        attrs += f' data-prefix="{rb.attr(prefix)}"'
    if suffix:
        attrs += f' data-suffix="{rb.attr(suffix)}"'
    if isinstance(frm, (int, float)) and not isinstance(frm, bool):
        attrs += f' data-from="{frm}"'
    return attrs, rb.txt(prefix) + final + rb.txt(suffix)


def notes_text(md: str) -> str:
    paras = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", md.strip())]
    out = []
    for p in paras:
        if p:
            out.append(rb.plain(rb._MD.renderInline(p)).strip())
    return "\n".join(out)


def items_list(v: Any) -> list[str]:
    return [x for x in v if isinstance(x, str)] if isinstance(v, list) else []


# ----------------------------------------------------------------------------- slide renderers


class R:
    """Render one slide, collecting findings."""

    def __init__(self, d: Deck, s: Slide, rep: rb.Report) -> None:
        self.d, self.s, self.rep, self.fm = d, s, rep, s.fm
        self.seq = Seq()

    def line(self, needle: str) -> int:
        return rb.line_of(self.s.src, needle, 1, 2)

    def need(self, key: str, typ: type = str) -> Any:
        v = self.fm.get(key)
        if v is None or (isinstance(v, str) and not v.strip()):
            self.rep.err("DCK-C02", self.s.path, 2, f"layout `{self.s.layout}` needs `{key}`")
            return "" if typ is str else []
        if not isinstance(v, typ):
            self.rep.err("DCK-C02", self.s.path, self.line(key), f"`{key}` must be {typ.__name__}")
            return "" if typ is str else []
        return v

    def opt(self, key: str, default: str = "") -> str:
        v = self.fm.get(key, default)
        if not isinstance(v, str):
            self.rep.err("DCK-C02", self.s.path, self.line(key), f"`{key}` must be text")
            return default
        return v.strip()

    def build(self, v: Any, where: str) -> int:
        if v is None or v is False:
            return 0
        if isinstance(v, bool) or not isinstance(v, int) or v < 0:
            self.rep.err(
                "DCK-C03", self.s.path, self.line("build"), f"{where}: `build` must be a whole number 1 or more"
            )
            return 0
        if v:
            self.s.builds.append(v)
        return v

    def items(self, key: str, required: bool = True) -> list[dict]:
        v = self.fm.get(key)
        if v is None:
            if required:
                self.rep.err("DCK-C02", self.s.path, 2, f"layout `{self.s.layout}` needs one or more [[{key}]] tables")
            return []
        if not isinstance(v, list) or not all(isinstance(x, dict) for x in v):
            self.rep.err("DCK-C02", self.s.path, self.line(key), f"`{key}` must be [[{key}]] tables")
            return []
        line = 1
        for x in v:
            line = rb.line_of(self.s.src, f"[[{key}]]", line + 1 if line > 1 else 1)
            for k in x:
                if k not in ITEM_KEYS[key]:
                    self.rep.warn("DCK-C02", self.s.path, line, f"[[{key}]]: unknown key `{k}` (ignored)")
        lim = LIMITS.get(key)
        if lim and len(v) > lim:
            self.rep.warn(
                "DCK-C07",
                self.s.path,
                self.line(f"[[{key}]]"),
                f"{len(v)} [[{key}]] items; more than {lim} will crowd the slide",
            )
        return v

    def header(self, title_required: bool = True) -> str:
        out = []
        eb = self.opt("eyebrow")
        if eb:
            out.append(f'<p class="eyebrow a" style="--d:100">{inline(eb)}</p>')
        t = self.s.title
        if t:
            if len(t) > 90:
                self.rep.warn(
                    "DCK-C07",
                    self.s.path,
                    self.line("title"),
                    f"title is {len(t)} characters; over 90 may wrap to three lines",
                )
            out.append(f'<h2 class="title a" style="--d:200">{inline(t)}</h2>')
        elif title_required:
            self.rep.err("DCK-C02", self.s.path, 2, f"layout `{self.s.layout}` needs `title`")
        return "\n".join(out)

    def lead(self) -> str:
        t = self.opt("lead")
        if not t:
            return ""
        b = self.build(self.fm.get("lead_build"), "lead_build")
        return f'<div class="lead-wrap"><p {anim("lead", b, self.seq.next())}>{inline(t)}</p></div>'

    def foot(self) -> str:
        src = self.opt("source")
        if len(src) > 160:
            self.rep.warn("DCK-C07", self.s.path, self.line("source"), "source line is over 160 characters")
        if not src and not self.d.page_numbers:
            return ""
        pg = '<span class="pg"></span>' if self.d.page_numbers else ""
        return f'<div class="foot"><span>{inline(src) if src else ""}</span>{pg}</div>'

    # -- layouts

    def cover(self) -> str:
        t = self.s.title or self.d.title
        if not t:
            self.rep.err("DCK-C02", self.s.path, 2, "cover needs `title` (or a deck title)")
        if len(t) > 40:
            self.rep.warn(
                "DCK-C07", self.s.path, self.line("title"), "cover title over 40 characters will not fit at 168 px"
            )
        eb = self.opt("eyebrow")
        sub = self.opt("subtitle", self.d.subtitle)
        by = self.opt("byline", "Presenters: " + " & ".join(self.d.presenters) if self.d.presenters else "")
        parts = ['<div class="glow"></div>', '<div class="inner">']
        if eb:
            parts.append(f'<p class="eyebrow a" style="--d:200">{inline(eb)}</p>')
        parts.append(f'<h1 class="a" style="--d:400">{inline(t)}</h1>')
        parts.append('<div class="rule grow-x" style="--d:900"></div>')
        if sub:
            parts.append(f'<p class="sub a" style="--d:1100">{inline(sub)}</p>')
        parts.append("</div>")
        if by:
            parts.append(f'<p class="by a f" style="--d:1500">{inline(by)}</p>')
        return "\n".join(parts)

    def statement(self) -> str:
        q = self.need("quote")
        long_ = len(q) > 40
        if len(q) > 110:
            self.rep.warn(
                "DCK-C07", self.s.path, self.line("quote"), "quote over 110 characters; use the text or close layout"
            )
        out = [self.header(title_required=False), '<div class="quote-wrap">']
        out.append(f'<p class="bigquote{" long" if long_ else ""} a" style="--d:300">{inline(q)}</p>')
        at = self.opt("attribution")
        if at:
            out.append(f'<p class="attrib a f" style="--d:700">{inline(at)}</p>')
        st = self.opt("statement")
        if st:
            b = self.build(self.fm.get("statement_build", 1), "statement_build")
            out.append(f"<p {anim('statement', b, 1000)}>{inline(st)}</p>")
        out.append("</div>")
        return "\n".join(out)

    def stats(self) -> str:
        stats = self.items("stat")
        n = len(stats)
        out = [self.header(), f'<div class="body row stats-row stats-{n}">']
        for i, st in enumerate(stats):
            dl = self.seq.next()
            b = self.build(st.get("build"), f"stat {i + 1}")
            if i:
                out.append(f"<div {anim('divider', b, dl - 100, ' f')}></div>")
            dec = st.get("decimals")
            dec = dec if isinstance(dec, int) else None
            pre, suf = str(st.get("prefix", "")), str(st.get("suffix", ""))
            v, low = st.get("value", ""), st.get("low")
            attrs, final = num_attrs(v, pre, suf, dec, st.get("from"), dl)
            if v in (None, ""):
                self.rep.err("DCK-C02", self.s.path, self.line("[[stat]]"), f"stat {i + 1} needs `value`")
            num = f'<div class="num{" amb" if st.get("accent") else ""}"{attrs}>{final}</div>'
            if low is not None:
                # a range such as "2M to 4M": both ends count up, each with the prefix and suffix
                ok = all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (low, v))
                if not ok or low >= v:
                    self.rep.err(
                        "DCK-C02",
                        self.s.path,
                        self.line("low"),
                        f"stat {i + 1}: `low` and `value` must be numbers with `low` below `value`",
                    )
                else:
                    if dec is None:  # both ends show the same number of decimals
                        dec = max(places(x) for x in (low, v))
                    la, lf = num_attrs(low, pre, suf, dec, None, dl)
                    ha, hf = num_attrs(v, pre, suf, dec, st.get("from"), dl)
                    num = (
                        f'<div class="num{" amb" if st.get("accent") else ""}">'
                        f"<span{la}>{lf}</span> to <span{ha}>{hf}</span></div>"
                    )
            cap = st.get("caption", "")
            uline = '<div class="uline"></div>' if b else f'<div class="uline grow-x" style="--d:{dl + 400}"></div>'
            out.append(
                f'<div {anim("bigstat col grow", b, dl)}>{num}{uline}<p class="cap">{inline(str(cap))}</p></div>'
            )
        out.append("</div>")
        return "\n".join(out)

    def card_html(self, c: dict, i: int, extra_cls: str = "") -> str:
        b = self.build(c.get("build"), f"card {i + 1}")
        cls = "card" + extra_cls + (" hi" if c.get("accent") else "")
        inner = []
        if c.get("tag"):
            inner.append(f'<p class="tag">{inline(str(c["tag"]))}</p>')
        if c.get("heading"):
            inner.append(f"<h3>{inline(str(c['heading']))}</h3>")
        if c.get("value") not in (None, ""):
            attrs, final = num_attrs(c["value"], "", "", None, None, self.seq.t)
            inner.append(f'<div class="num xl"{attrs}>{final}</div>')
        text = str(c.get("text", ""))
        if len(text) > 220:
            self.rep.warn(
                "DCK-C07",
                self.s.path,
                self.line(text[:30]),
                f"card {i + 1} text is {len(text)} characters; over 220 crowds the card",
            )
        if text:
            inner.append(f'<p class="cardp">{inline(text)}</p>')
        its = items_list(c.get("items"))
        if len(its) > LIMITS["items"]:
            self.rep.warn(
                "DCK-C07",
                self.s.path,
                self.line("items"),
                f"card {i + 1} has {len(its)} items; keep to {LIMITS['items']}",
            )
        if its:
            inner.append('<ul class="ticks">' + "".join(f"<li>{inline(x)}</li>" for x in its) + "</ul>")
        if not inner:
            self.rep.err("DCK-C02", self.s.path, self.line("[[card]]"), f"card {i + 1} is empty")
        return f"<div {anim(cls, b, self.seq.next())}>{''.join(inner)}</div>"

    def compare(self) -> str:
        cards = self.items("card")
        if len(cards) not in (2, 3):
            self.rep.warn("DCK-C07", self.s.path, self.line("[[card]]"), "compare works best with 2 or 3 cards")
        out = [self.header(), '<div class="body row">']
        out += [self.card_html(c, i, " col grow") for i, c in enumerate(cards)]
        out.append("</div>")
        pills = items_list(self.fm.get("pills"))
        if pills:
            b = self.build(self.fm.get("pills_build"), "pills_build")
            out.append('<div class="row pills">')
            for i, p in enumerate(pills):
                out.append(f'<p {anim("pill", b, self.seq.next())}><span class="tn">{i + 1}</span>{inline(p)}</p>')
            out.append("</div>")
        return "\n".join(out)

    def cards(self) -> str:
        cards = self.items("card")
        n = len(cards)
        cols = self.fm.get("columns")
        if cols not in (None, 2, 3, 4):
            self.rep.err("DCK-C02", self.s.path, self.line("columns"), "columns must be 2, 3 or 4")
            cols = None
        cols = cols or {1: 2, 2: 2, 3: 3, 4: 2}.get(n, 3)
        out = [self.header(), f'<div class="body"><div class="grid{cols} grow">']
        out += [self.card_html(c, i) for i, c in enumerate(cards)]
        out.append("</div></div>")
        return "\n".join(out)

    def bars(self) -> str:
        bars = self.items("bar")
        vals = [b.get("value") for b in bars]
        nums = [v for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool)]
        if len(nums) != len(vals):
            self.rep.err("DCK-C02", self.s.path, self.line("[[bar]]"), "every bar needs a numeric `value`")
        mx = self.fm.get("max")
        if not isinstance(mx, (int, float)) or isinstance(mx, bool) or mx <= 0:
            mx = max([abs(v) for v in nums] or [1]) / 0.9
        out = [self.header(), '<div class="body col">']
        cap = self.opt("caption")
        if cap:
            out.append(f'<p class="small a f" style="--d:300">{inline(cap)}</p>')
        out.append('<div class="hbars">')
        for i, bar in enumerate(bars):
            dl = self.seq.next()
            b = self.build(bar.get("build"), f"bar {i + 1}")
            v = bar.get("value", 0)
            v = v if isinstance(v, (int, float)) and not isinstance(v, bool) else 0
            pct = max(2.0, min(100.0, abs(v) / mx * 100))
            color = bar.get("color", "accent")
            if color not in ("accent", "second", "hatch", "muted"):
                self.rep.err(
                    "DCK-C02", self.s.path, self.line("color"), "bar color must be accent, second, hatch or muted"
                )
                color = "accent"
            ccls = "" if color == "accent" else " " + color
            dec = bar.get("decimals")
            attrs, final = num_attrs(
                v,
                str(bar.get("prefix", "")),
                str(bar.get("suffix", "")),
                dec if isinstance(dec, int) else None,
                None,
                dl,
            )
            note = f"<small>{inline(str(bar['note']))}</small>" if bar.get("note") else ""
            unit = f"<small>{inline(str(bar['unit']))}</small>" if bar.get("unit") else ""
            fill = (
                f'<div class="fill{ccls}" style="width:{pct:.1f}%"></div>'
                if b
                else (f'<div class="fill grow-x{ccls}" style="--d:{dl + 200};width:{pct:.1f}%"></div>')
            )
            out.append(
                f'<div {anim("hbar", b, dl)}><div class="lab">{inline(str(bar.get("label", "")))}{note}</div>'
                f'<div class="track">{fill}</div><div class="val"><span{attrs}>{final}</span>{unit}</div></div>'
            )
        out.append("</div></div>")
        return "\n".join(out)

    def rows(self) -> str:
        rows = self.items("row")
        out = [self.header(), '<div class="body col rows">']
        head = items_list(self.fm.get("head"))
        if head:
            cells = (head + ["", "", ""])[:3]
            out.append(
                '<div class="wrow head a f" style="--d:300">'
                + "".join(f"<span>{inline(c)}</span>" for c in cells)
                + "</div>"
            )
        for i, r in enumerate(rows):
            b = self.build(r.get("build"), f"row {i + 1}")
            if not r.get("what"):
                self.rep.err("DCK-C02", self.s.path, self.line("[[row]]"), f"row {i + 1} needs `what`")
            when = f'<span class="when">{inline(str(r["when"]))}</span>' if r.get("when") else "<span></span>"
            out.append(
                f'<div {anim("wrow", b, self.seq.next())}>{when}<span class="what">{inline(str(r.get("what", "")))}</span>'
                f'<span class="means">{inline(str(r.get("means", "")))}</span></div>'
            )
        out.append("</div>")
        return "\n".join(out)

    def chart(self) -> str:
        rel = self.need("svg")
        svg = ""
        p = inside(self.d.dir, rel) if rel else None
        if rel and (p is None or not p.is_file()):
            self.rep.err("DCK-C06", self.s.path, self.line("svg"), f"svg: no file `{rel}` inside the deck folder")
        elif p:
            svg = p.read_text(encoding="utf-8")
            svg = re.sub(r"<\?xml[^>]*\?>|<!DOCTYPE[^>]*>", "", svg).strip()
            if not svg.startswith("<svg"):
                self.rep.err("DCK-C06", p, 1, "the file must hold one <svg> element")
            scan_active(svg, p, self.rep)
        width = self.fm.get("width", 1080)
        if not isinstance(width, int) or not 200 <= width <= 1664:
            self.rep.err(
                "DCK-C02", self.s.path, self.line("width"), "width must be a whole number of pixels, 200 to 1664"
            )
            width = 1080
        out = [self.header(), '<div class="body row">', f'<div class="chart-wrap" style="width:{width}px">']
        cap = self.opt("caption")
        if cap:
            out.append(f'<p class="small a f" style="--d:300;margin-bottom:6px">{inline(cap)}</p>')
        leg = self.items("legend", required=False)
        if leg:
            spans = []
            for lg in leg:
                col = str(lg.get("color", "var(--accent)"))
                if not COLOR_RE.match(col):
                    self.rep.err(
                        "DCK-C02",
                        self.s.path,
                        self.line("color"),
                        f"legend color `{col}` must be #hex, a name or var(--x)",
                    )
                    col = "var(--accent)"
                spans.append(f'<span><i style="background:{col}"></i>{inline(str(lg.get("label", "")))}</span>')
            out.append('<div class="legend a f" style="--d:300">' + "".join(spans) + "</div>")
        out.append(svg)
        out.append("</div>")
        evs = self.items("event", required=False)
        if evs:
            self.seq = Seq(2000, 200)
            out.append('<div class="col grow events">')
            for i, e in enumerate(evs):
                b = self.build(e.get("build"), f"event {i + 1}")
                out.append(
                    f'<div {anim("ev", b, self.seq.next())}><p class="yr">{inline(str(e.get("label", "")))}</p>'
                    f"<p>{inline(str(e.get('text', '')))}</p></div>"
                )
            out.append("</div>")
        out.append("</div>")
        return "\n".join(out)

    def text(self) -> str:
        t = self.need("text")
        r = rb.render_md(t, self.rep, self.s.path, self.line("text")) if t else rb.Rendered("", [])
        h = r.html.replace("<em>", '<span class="hl">').replace("</em>", "</span>")
        if len(rb.plain(h)) > 700:
            self.rep.warn("DCK-C07", self.s.path, self.line("text"), "text is over 700 characters; split the slide")
        return "\n".join(
            [self.header(), f'<div class="body col"><div class="textbox a" style="--d:400">{h}</div></div>']
        )

    def close(self) -> str:
        q = self.need("quote")
        by = self.opt("byline", "Presenters: " + " & ".join(self.d.presenters) if self.d.presenters else "")
        sm = self.opt("small")
        out = ['<div class="close-wrap">']
        eb = self.opt("eyebrow")
        if eb:
            out.append(f'<p class="eyebrow a" style="--d:100">{inline(eb)}</p>')
        out.append(f'<p class="closeq a" style="--d:300">{inline(q)}</p>')
        out.append('<div class="rule grow-x" style="--d:900"></div>')
        if by:
            out.append(f'<p class="lead a f" style="--d:1100">{inline(by)}</p>')
        if sm:
            out.append(f'<p class="small a f" style="--d:1250">{inline(sm)}</p>')
        out.append("</div>")
        return "\n".join(out)

    def html_layout(self) -> str:
        rel = self.need("file")
        body = ""
        p = inside(self.d.dir, rel) if rel else None
        if rel and (p is None or not p.is_file()):
            self.rep.err("DCK-C06", self.s.path, self.line("file"), f"file: no file `{rel}` inside the deck folder")
        elif p:
            body = p.read_text(encoding="utf-8")
            scan_active(body, p, self.rep)
        js = self.fm.get("script")
        if js:
            q = inside(self.d.dir, js) if isinstance(js, str) else None
            if q is None or not q.is_file():
                self.rep.err(
                    "DCK-C06", self.s.path, self.line("script"), f"script: no file `{js}` inside the deck folder"
                )
            else:
                code = q.read_text(encoding="utf-8")
                if REMOTE_RE.search(code):
                    self.rep.err("DCK-C05", q, 1, "hook scripts may not load anything from the network")
                elif re.search(r"\bfetch\s*\(|XMLHttpRequest|WebSocket|\bimport\s*\(", code):
                    self.rep.warn(
                        "DCK-C05",
                        q,
                        1,
                        "hook script can make network calls (fetch, XHR or import); check it stays offline",
                    )
                self.s.script = f"/* {q.name} for slide {self.s.id} */\n{code.strip()}\n"
        st = self.fm.get("steps", 0)
        if isinstance(st, bool) or not isinstance(st, int) or st < 0:
            self.rep.err("DCK-C03", self.s.path, self.line("steps"), "steps must be a whole number 0 or more")
            st = 0
        self.s.steps = max(self.s.steps, st)
        return "\n".join([self.header(title_required=False), f'<div class="body col">{body}</div>'])

    def render(self) -> str:
        fn = {
            "cover": self.cover,
            "statement": self.statement,
            "stats": self.stats,
            "compare": self.compare,
            "cards": self.cards,
            "bars": self.bars,
            "rows": self.rows,
            "chart": self.chart,
            "text": self.text,
            "close": self.close,
            "html": self.html_layout,
        }[self.s.layout]
        inner = fn()
        if self.s.layout not in ("cover", "statement", "close"):
            inner += "\n" + self.lead()
        if self.s.layout not in ("cover", "close"):
            inner += "\n" + self.foot()
        return inner


def scan_active(text: str, path: Path, rep: rb.Report) -> None:
    if SCRIPT_RE.search(text):
        rep.err(
            "DCK-C05", path, rb.line_of(text, "<script"), "no <script> in slide files; put behaviour in a hook script"
        )
    if HANDLER_RE.search(text):
        m = HANDLER_RE.search(text)
        rep.err(
            "DCK-C05",
            path,
            text.count("\n", 0, m.start()) + 1,
            "no inline event handlers (onclick=...); use a hook script",
        )
    m = REMOTE_RE.search(text)
    if m:
        rep.err("DCK-C05", path, text.count("\n", 0, m.start()) + 1, "remote resource: the deck must work offline")


# ----------------------------------------------------------------------------- glossary


def gloss_title(g: rb.GlossTerm) -> str:
    if g.full:
        return f"{g.term} = {g.full}"
    d = g.definition if len(g.definition) <= 200 else g.definition[:197] + "..."
    return f"{g.term}: {d}"


SKIP_TAGS = {"svg", "abbr", "code", "aside", "script", "style", "a"}


def wrap_terms(h: str, terms: list[rb.GlossTerm]) -> str:
    """Wrap the first use of each glossary term on a slide in <abbr class="gl" title="IP = Internet Protocol">."""
    if not terms:
        return h
    by = {g.term: g for g in terms}
    alts = "|".join(re.escape(t) for t in sorted(by, key=len, reverse=True))
    rx = re.compile(r"(?<![A-Za-z0-9-])(" + alts + r")(s?)(?![A-Za-z0-9-])")
    used: set[str] = set()
    out: list[str] = []
    skip: list[str] = []
    for tok in re.split(r"(<[^>]+>)", h):
        if tok.startswith("<"):
            m = re.match(r"<(/?)([a-zA-Z0-9]+)", tok)
            if m:
                name = m.group(2).lower()
                if name in SKIP_TAGS:
                    if m.group(1):
                        if skip and skip[-1] == name:
                            skip.pop()
                    elif not tok.endswith("/>"):
                        skip.append(name)
            out.append(tok)
            continue
        if skip or not tok:
            out.append(tok)
            continue

        def sub(mm: re.Match) -> str:
            t = mm.group(1)
            if t in used:
                return mm.group(0)
            used.add(t)
            return (
                f'<abbr class="gl" data-term="{rb.attr(t)}" title="{rb.attr(gloss_title(by[t]))}">{mm.group(0)}</abbr>'
            )

        out.append(rx.sub(sub, tok))
    return "".join(out)


def gloss_terms(d: Deck) -> list[rb.GlossTerm]:
    seen: set[str] = set()
    out = []
    for g in d.glossary:
        if g.term and (g.full or g.definition) and g.term not in seen:
            seen.add(g.term)
            out.append(g)
    return sorted(out, key=lambda g: (g.term.lower(), g.term))


# ----------------------------------------------------------------------------- checks


def render_all(d: Deck, rep: rb.Report) -> None:
    terms = gloss_terms(d)
    for s in d.slides:
        s.builds, s.steps, s.script = [], 0, ""
        body = R(d, s, rep).render()
        s.visible = rb.plain(body)
        body = wrap_terms(body, terms)
        cls = " ".join(
            x
            for x in (
                "slide",
                s.theme if s.theme != "light" else "",
                s.layout if s.layout == "cover" else "",
                str(s.fm.get("class", "")),
            )
            if x
        )
        nav = str(s.fm.get("nav_title") or s.title or s.fm.get("quote") or s.id)
        nav = rb.plain(inline(nav)).strip()
        if s.builds:
            s.steps = max(s.steps, max(s.builds))
        steps_attr = f' data-steps="{s.steps}"' if s.layout == "html" and s.steps else ""
        notes = notes_text(s.notes)
        s.html = (
            f'<section class="{rb.attr(cls)}" id="{rb.attr(s.id)}" data-title="{rb.attr(nav)}" data-layout="{s.layout}"{steps_attr}>\n'
            f'{body}\n<aside class="notes">\n{rb.txt(notes)}\n</aside>\n</section>'
        )


def check_deck(root: Path, d: Deck, rep: rb.Report) -> None:
    render_all(d, rep)
    # DCK-C01 ids
    seen: dict[str, Path] = {}
    for s in d.slides:
        if not SLIDE_ID_RE.match(s.id):
            rep.err(
                "DCK-C01",
                s.path,
                rb.line_of(s.src, "id", 1, 2),
                f"slide id `{s.id}` must be lower case letters, digits and hyphens",
            )
        if s.id in RESERVED_IDS:
            rep.err("DCK-C01", s.path, rb.line_of(s.src, "id", 1, 2), f"slide id `{s.id}` is reserved")
        if s.id in seen:
            rep.err(
                "DCK-C01", s.path, rb.line_of(s.src, "id", 1, 2), f"slide id `{s.id}` is also used by {seen[s.id].name}"
            )
        seen[s.id] = s.path
    if d.slides and d.slides[0].layout != "cover":
        rep.warn("DCK-C02", d.slides[0].path, 1, "the first slide is usually a cover")
    # DCK-C03 builds contiguous; DCK-C04 notes and CLICK markers
    for s in d.slides:
        bs = sorted(set(s.builds))
        if bs and bs != list(range(1, bs[-1] + 1)):
            missing = sorted(set(range(1, bs[-1] + 1)) - set(bs))
            rep.err(
                "DCK-C03",
                s.path,
                rb.line_of(s.src, "build", 1, 2),
                f"builds skip step(s) {', '.join(map(str, missing))}: number them 1, 2, 3 in order",
            )
        if not s.notes.strip():
            rep.warn("DCK-C04", s.path, s.notes_line, "no speaker notes: write them under the closing +++")
        clicks = len(CLICK_RE.findall(s.notes))
        if s.steps and s.layout != "html" and clicks != s.steps:
            rep.warn(
                "DCK-C04", s.path, s.notes_line, f"{s.steps} click build(s) but {clicks} CLICK marker(s) in the notes"
            )
        if not s.steps and clicks:
            rep.warn(
                "DCK-C04",
                s.path,
                s.notes_line,
                f"{clicks} CLICK marker(s) in the notes but the slide has no click builds",
            )
    # DCK-C05 remote resources in extra CSS and fonts
    for p in d.css_files + ([d.fonts_css] if d.fonts_css else []):
        t = p.read_text(encoding="utf-8", errors="replace")
        m = REMOTE_RE.search(t) or re.search(r"@import", t)
        if m:
            rep.err(
                "DCK-C05", p, t.count("\n", 0, m.start()) + 1, "remote resource or @import: the deck must work offline"
            )
    # DCK-C08 dashes and forbidden phrases
    for s in d.slides:
        for text, what, src_line in ((s.visible, "slide text", 2), (s.notes, "notes", s.notes_line)):
            if d.dashes != "off":
                m = DASH_RE.search(text)
                if m:
                    msg = f"dash in {what}: rewrite with a comma, colon or full stop"
                    (rep.err if d.dashes == "error" else rep.warn)(
                        "DCK-C08", s.path, rb.line_of(s.src, m.group(0).strip(), 1, src_line), msg
                    )
            if d.forbidden:
                rx = re.compile(
                    r"(?<![\w-])(" + "|".join(re.escape(w) for w in d.forbidden) + r")(?![\w-])", re.IGNORECASE
                )
                for mm in rx.finditer(text):
                    rep.warn(
                        "DCK-C08",
                        s.path,
                        rb.line_of(s.src, mm.group(0), 1, src_line),
                        f"forbidden phrase “{mm.group(0)}” in {what}",
                    )
    # DCK-C09 glossary entries
    gp = d.glossary_path
    first: dict[str, int] = {}
    for g in d.glossary:
        if not g.term:
            rep.err("DCK-C09", gp, g.line, "glossary entry has no `term`")
            continue
        if not g.full and not g.definition:
            rep.err("DCK-C09", gp, g.line, f"glossary term `{g.term}` needs `full` or `definition`")
        elif rb.is_acronym(g.term) and not g.full:
            rep.err("DCK-C09", gp, g.line, f"`{g.term}` is an acronym: give its spelled-out form as `full`")
        if g.term in first:
            rep.err("DCK-C09", gp, g.line, f"glossary term `{g.term}` is already defined at line {first[g.term]}")
        first.setdefault(g.term, g.line)
    # DCK-C10 coverage
    known = {g.term for g in d.glossary} | set(rb.DEFAULT_GLOSSARY_IGNORE) | set(d.glossary_ignore)
    for s in d.slides:
        flagged: set[str] = set()
        for mm in rb.ACRONYM_RE.finditer(s.visible):
            w = mm.group(0)
            if not rb.is_acronym(w) or w in known or (w.endswith("s") and w[:-1] in known) or w in flagged:
                continue
            flagged.add(w)
            rep.warn(
                "DCK-C10",
                s.path,
                rb.word_line(s.src, w),
                f"`{w}` looks like an acronym but is not in glossary.toml (add it, or list it in [lint].glossary_ignore)",
            )


def run_checks(root: Path, slug: str) -> tuple[rb.Report, Deck | None]:
    rep = rb.Report(root)
    tp = tpl_dir(root) / "index.html"
    if not tp.is_file():
        rep.err("TPL", tp, 0, "missing deck template")
        return rep, None
    d = load_deck(root, slug, rep)
    if d is None:
        return rep, None
    check_deck(root, d, rep)
    return rep, d


# ----------------------------------------------------------------------------- assemble and package


def theme_css(d: Deck) -> str:
    if not d.theme_vars:
        return ""
    body = " ".join(f"--{CSS_VAR_KEYS[k]}: {v};" for k, v in sorted(d.theme_vars.items()))
    return ":root { " + body + " }"


def config(d: Deck, stamp: str, share: bool) -> dict:
    terms = gloss_terms(d)
    ids = rb.glossary_slugs([g.term for g in terms])
    return {
        "app": "prepdeck-deck",
        "slug": d.slug,
        "title": d.title,
        "build": stamp,
        "share": share,
        "slides": [
            {
                "id": s.id,
                "layout": s.layout,
                "steps": s.steps,
                "notes": bool(s.notes.strip()) and not share,
                "terms": s.html.count('<abbr class="gl"'),
            }
            for s in d.slides
        ],
        "glossary": [
            {"id": i, "term": g.term, "full": g.full, "definition": g.definition}
            for i, g in zip(ids, terms, strict=True)
        ],
    }


def assemble(root: Path, d: Deck, stamp: str, share: bool = False) -> str:
    tpl = (tpl_dir(root) / "index.html").read_text(encoding="utf-8")
    for mark in (rb.MARK_START, rb.MARK_END, "/*DECK-THEME*/", "/*DECK-CSS*/", "/*DECK-HOOKS*/"):
        if tpl.count(mark) != 1:
            raise rb.TemplateError(f"template/deck/index.html must hold {mark} exactly once")
    slides = []
    for s in d.slides:
        h = s.html
        if share:
            h = re.sub(r'<aside class="notes">.*?</aside>', '<aside class="notes"></aside>', h, flags=re.DOTALL)
        slides.append(h)
    content = "\n\n".join(slides)
    a, rest = tpl.split(rb.MARK_START)
    _, b = rest.split(rb.MARK_END)
    page = a + rb.MARK_START + "\n" + content + "\n" + rb.MARK_END + b
    title = d.title + (f": {d.subtitle}" if d.subtitle else "")
    page = page.replace("<title>Presentation</title>", f"<title>{rb.txt(title)}</title>", 1)
    page = page.replace("/*DECK-THEME*/", theme_css(d), 1)
    extra_css = "\n".join(f"/* {p.name} */\n" + p.read_text(encoding="utf-8") for p in d.css_files)
    page = page.replace("/*DECK-CSS*/", extra_css.replace("</style", "<\\/style"), 1)
    hooks = "\n".join(s.script for s in d.slides if s.script)
    hooks = re.sub(r"</(script)", r"<\\/\1", hooks, flags=re.IGNORECASE)
    page = page.replace("/*DECK-HOOKS*/", hooks, 1)
    cfg = json.dumps(config(d, stamp, share), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    page = page.replace(
        '<script type="application/json" id="deck-config">{}</script>',
        f'<script type="application/json" id="deck-config">{cfg}</script>',
        1,
    )
    return page


def package_readme(d: Deck, stamp: str, share: bool) -> str:
    who = " & ".join(d.presenters)
    head = f"# {d.title}" + (f": {d.subtitle}" if d.subtitle else "")
    lines = [
        head,
        "",
        (f"Presenters: {who}. " if who else "")
        + f"Build {stamp}. {len(d.slides)} slides."
        + (" Audience copy: speaker notes removed." if share else ""),
        "",
        "## Open it",
        "",
        "1. Unzip the folder anywhere.",
        "2. Double-click `index.html`. It opens in your browser and works offline: fonts and data are inside the folder.",
        "",
        (
            "Made for Google Chrome; Edge, Firefox and Safari should also work. To serve it instead: "
            "`python3 -m http.server 8000` in this folder, then open http://localhost:8000."
        ),
        "",
        "## Presenting",
        "",
        "| Key | Does |",
        "|---|---|",
        "| Right arrow, Space, Page Down, click | next build or next slide |",
        "| Left arrow, Page Up, right-click | back |",
        "| P | presenter view: notes, timer, build count, next slide (allow pop-ups) |",
        "| F | full screen |",
        "| B | black screen (again to return) |",
        "| G | glossary; Esc, G or the Back button returns to the same slide |",
        "| N, or the left screen edge | navigation panel: Home, back 2, back 1, forward 1, forward 2, Last |",
        "| Home / End | first / last slide |",
        "| ? or H | keyboard help |",
        "",
        "Add `#12` to the address to open slide 12. Most presentation clickers send Page Down / Page Up, which work here.",
        'Hover over a dotted term to see its full spelling, for example "IP = Internet Protocol".',
        "",
        "## PDF",
        "",
        "In Chrome: Print, Destination Save as PDF, Margins None, Background graphics on. Each slide prints fully built on its own page.",
        "",
        "## Slides",
        "",
    ]
    for i, s in enumerate(d.slides, 1):
        nav = rb.plain(inline(str(s.fm.get("nav_title") or s.title or s.fm.get("quote") or s.id))).strip()
        extra = f" ({s.steps} click build{'s' if s.steps != 1 else ''})" if s.steps else ""
        lines.append(f"{i}. {nav}{extra}")
    lines += [
        "",
        "## Folder",
        "",
        "- `index.html` the presentation",
        "- `assets/fonts.css` embedded fonts",
        "- `assets/fonts/LICENSE.txt` font licence",
        "",
    ]
    return "\n".join(lines)


def write_package(root: Path, d: Deck, out: Path, stamp: str, share: bool) -> None:
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    rb.write_bytes(out / "index.html", assemble(root, d, stamp, share).encode("utf-8"))
    base = rb.tpl_dir(root)
    fonts = d.fonts_css or (base / "fonts.css")
    rb.write_bytes(out / "assets" / "fonts.css", fonts.read_bytes() if fonts.is_file() else rb.NO_FONTS)
    lic = d.fonts_license or (base / "OFL.txt")
    rb.write_bytes(out / "assets" / "fonts" / "LICENSE.txt", lic.read_bytes())
    rb.write_bytes(out / "README.md", package_readme(d, stamp, share).encode("utf-8"))


def do_build(
    root: Path, slug: str, stamp_override: str | None = None, share: bool = False
) -> tuple[int, Deck | None, str]:
    rep, d = run_checks(root, slug)
    if rep.items:
        rep.print()
    if rep.errors or d is None:
        print(f"build: {slug} has errors; nothing written.")
        return 1, d, ""
    out = root / "dist" / (slug + ("-share" if share else ""))
    stamp = rb.next_stamp(root / "dist" / slug, stamp_override)
    write_package(root, d, out, stamp, share)
    if not share:
        (out / ".build").write_text(stamp + "\n", encoding="utf-8")
    size = (out / "index.html").stat().st_size
    print(f"built {out} (build {stamp}, {len(d.slides)} slides, index.html {size // 1024} KB)")
    if size > rb.INDEX_WARN_BYTES:
        print(f"warning DCK-C11 index.html is {size // 1024} KB (over 400 KB)")
    return 0, d, stamp


# ----------------------------------------------------------------------------- tests


def run_smoke(root: Path, nm: Path, index: Path, res: rb.Results) -> None:
    smoke = tpl_dir(root) / "smoke.mjs"
    env = dict(__import__("os").environ, NODE_PATH=str(nm))
    try:
        r = subprocess.run(
            ["node", str(smoke), str(index)],
            cwd=nm.parent,
            env=env,
            capture_output=True,
            text=True,
            timeout=600,
            check=False,
        )
    except subprocess.TimeoutExpired:
        res.add("deck smoke", False, "timed out after 600 s")
        return
    lines = (r.stdout + r.stderr).splitlines()
    passed = sum(1 for ln in lines if ln.startswith("PASS"))
    fails = [ln for ln in lines if ln.startswith("FAIL")]
    for ln in fails:
        print(f"  {ln}")
    if r.returncode and not fails:
        for ln in lines[-15:]:
            print(f"  | {ln}")
    res.add("deck smoke (jsdom)", r.returncode == 0, f"{passed} passed, {len(fails)} failed, exit {r.returncode}")


def test_package(root: Path, pkg: Path, node_modules: str | None) -> int:
    res = rb.Results()
    with tempfile.TemporaryDirectory(prefix="prepdeck-deck-") as tmp:
        copy = Path(tmp) / pkg.name
        shutil.copytree(pkg, copy)
        for rel in DECK_PACKAGE:
            res.add(f"package holds {rel}", (copy / rel).is_file())
        page = (copy / "index.html").read_text(encoding="utf-8")
        res.add("no remote resources in index.html", not REMOTE_RE.search(page), "")
        res.add("no <script src>", not re.search(r"<script[^>]+src=", page, re.IGNORECASE), "")
        nm = rb.find_node_modules(node_modules)
        if not shutil.which("node"):
            res.add("deck smoke", False, "node is not installed; install Node.js 18 or newer")
        elif nm is None:
            res.add(
                "deck smoke",
                False,
                "jsdom not found: `npm install jsdom@26`, then --node-modules <dir>/node_modules or PREPDECK_NODE_MODULES",
            )
        else:
            print("== deck smoke (jsdom)")
            run_smoke(root, nm, copy / "index.html", res)
    print(f"{len(res.rows) - res.failed} passed, {res.failed} failed")
    return 1 if res.failed else 0


# ----------------------------------------------------------------------------- commands


def cmd_check(root: Path, args: argparse.Namespace) -> int:
    rep, d = run_checks(root, args.slug)
    rep.print()
    if d and not rep.errors:
        builds = sum(s.steps for s in d.slides)
        print(f"{args.slug}: {len(d.slides)} slides, {builds} click builds, {len(gloss_terms(d))} glossary terms")
    return 1 if rep.errors else 0


def cmd_build(root: Path, args: argparse.Namespace) -> int:
    return do_build(root, args.slug, args.stamp)[0]


def cmd_share(root: Path, args: argparse.Namespace) -> int:
    code, _, _ = do_build(root, args.slug, args.stamp, share=True)
    if not code:
        page = (root / "dist" / f"{args.slug}-share" / "index.html").read_text(encoding="utf-8")
        left = re.findall(r'<aside class="notes">\s*[^<\s]', page)
        if left:
            print("share: speaker notes survived; not safe to send")
            return 1
        print("share: audience copy written; speaker notes removed")
    return code


def cmd_serve(root: Path, args: argparse.Namespace) -> int:
    code, _, _ = do_build(root, args.slug, args.stamp)
    if code:
        return code
    index = root / "dist" / args.slug / "index.html"
    print(f"open {index.as_uri()}")
    if not args.no_browser:
        webbrowser.open(index.as_uri())
    return 0


def cmd_test(root: Path, args: argparse.Namespace) -> int:
    if args.dir:
        pkg = Path(args.dir).resolve()
    else:
        code, _, _ = do_build(root, args.slug, args.stamp)
        if code:
            return code
        pkg = root / "dist" / args.slug
    return test_package(root, pkg, args.node_modules)


def write_zip(pkg: Path, slug: str, zpath: Path, when: dt.date) -> None:
    stamp = (when.year, when.month, when.day, 0, 0, 0)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for dname in ("", "assets/", "assets/fonts/"):
            zi = zipfile.ZipInfo(f"{slug}/{dname}", stamp)
            zi.external_attr = (0o40755 << 16) | 0x10
            z.writestr(zi, b"")
        for rel in DECK_PACKAGE:
            zi = zipfile.ZipInfo(f"{slug}/{rel}", stamp)
            zi.external_attr = 0o100644 << 16
            zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, (pkg / rel).read_bytes())


def cmd_pack(root: Path, args: argparse.Namespace) -> int:
    code, d, stamp = do_build(root, args.slug, args.stamp)
    if code or d is None:
        return 1
    pkg = root / "dist" / args.slug
    if args.no_test:
        print("pack: tests skipped (--no-test)")
    elif test_package(root, pkg, args.node_modules):
        print("pack: tests failed; no zip written (use --no-test to pack anyway).")
        return 1
    day = dt.date.fromisoformat(stamp.split(".")[0])
    zpath = root / "dist" / f"{args.slug}_{day.isoformat()}.zip"
    write_zip(pkg, args.slug, zpath, day)
    digest = rb.sha256(zpath)
    print(f"packed {zpath} ({zpath.stat().st_size // 1024} KB)")
    print(f"SHA-256 {digest}  {zpath.name}")
    dest = args.to or d.deliver_to
    if dest:
        ddir = Path(dest).expanduser().resolve()
        ddir.mkdir(parents=True, exist_ok=True)
        target = ddir / zpath.name
        shutil.copyfile(zpath, target)
        if rb.sha256(target) != digest:
            print(f"pack: copy to {target} does not match")
            return 1
        print(f"delivered {target} (SHA-256 matches)")
    return 0


def cmd_new(root: Path, args: argparse.Namespace) -> int:
    slug = args.slug
    if not rb.KEY_RE.match(slug):
        print("new: the slug must be 3 to 40 lower case letters, digits and hyphens")
        return 1
    ddir = deck_dir(root, slug)
    if ddir.exists() or (root / "books" / slug).exists():
        print(f"new: {slug} already exists under decks/ or books/")
        return 1
    for rel, text in scaffold(slug, dt.datetime.now().astimezone().date()).items():
        p = ddir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    print(f"created {ddir} with a sample of every layout; edit it, then `prepdeck check {slug}`")
    return 0


COMMANDS = {
    "check": cmd_check,
    "build": cmd_build,
    "share": cmd_share,
    "serve": cmd_serve,
    "test": cmd_test,
    "pack": cmd_pack,
}


# ----------------------------------------------------------------------------- scaffold


def scaffold(slug: str, today: dt.date) -> dict[str, str]:
    """A small fictional deck that uses every layout and builds with no edits."""
    f: dict[str, str] = {}
    f["deck.toml"] = f'''slug = "{slug}"
title = "Line 4 Turnaround"
subtitle = "Quarterly operations review, Lakeshore plant"
presenters = ["Dana Ruiz", "Sam Okafor"]
date = "{today.strftime("%B %Y")}"
default_theme = "dark"      # light, dark or accent; each slide can set its own `theme`
page_numbers = true
# deliver_to = "~/Documents/decks"   # pack copies the zip here
# css = ["deck.css"]                 # extra styles, inside this folder

[theme]
preset = "oak"              # oak (amber on charred oak) or slate (teal on slate)
# accent = "#FFB020"        # override any colour: ink, paper, accent, accent_text, second, accent_bg, serif, sans ...

# [fonts]
# css = "~/fonts/eb-garamond-inter/fonts.css"   # an offline fonts.css with data: URIs
# license = "~/fonts/eb-garamond-inter/OFL.txt"

[lint]
forbidden = ["synergy", "game-changer"]
dashes = "warn"             # em and spaced en dashes: warn, error or off
glossary_ignore = []
'''
    f[
        "glossary.toml"
    ] = """# Every acronym on a slide needs an entry: hovering shows "OEE = Overall Equipment Effectiveness",
# and G opens the full glossary during the talk.
[[term]]
term = "OEE"
full = "Overall Equipment Effectiveness"
definition = "Availability times performance times quality, as a share of planned production time."

[[term]]
term = "MTBF"
full = "Mean Time Between Failures"

[[term]]
term = "SMED"
full = "Single-Minute Exchange of Die"
definition = "A method for cutting changeover time by moving work outside the stop."
"""
    f["slides/01-cover.md"] = """+++
layout = "cover"
eyebrow = "Operations review"
title = "Line 4\\nTurnaround"
+++
Open with the result: Line 4 went from the worst line in the plant to the second best in two quarters.

Introduce Sam, who ran the changeover work.
"""
    f["slides/02-headline.md"] = """+++
layout = "stats"
theme = "light"
eyebrow = "Where we are"
title = "Line 4 OEE rose 19 points in two quarters"
source = "Source: plant historian, weekly OEE, January to June"

[[stat]]
value = 71
suffix = "%"
accent = true
caption = "OEE in June, up from 52% in January."

[[stat]]
value = 3.4
suffix = "h"
caption = "MTBF on the filler, up from 1.9 hours."
+++
Two numbers frame the review.

OEE is 71 percent, up from 52. Most of the gain came from availability.

The filler now runs 3.4 hours between failures.
"""
    f["slides/03-question.md"] = """+++
layout = "compare"
theme = "light"
eyebrow = "The question"
title = "Keep the gains, or push for 80%?"
source = "Line 4 team, June review"
pills = ["Keep the changeover standard", "Fund the second filler"]
pills_build = 1

[[card]]
tag = "Option A"
heading = "Hold at 71%"
items = ["No new spend", "Lock in the SMED routine", "Train the night crew"]

[[card]]
tag = "Option B"
heading = "Push to 80%"
accent = true
items = ["Second filler head", "Six weeks of install", "Pays back in 14 months"]
+++
There are two ways forward.

CLICK. Either way, two things happen first: keep the changeover standard and fund the second filler study.
"""
    f["slides/04-quote.md"] = """+++
layout = "statement"
theme = "accent"
eyebrow = "From the floor"
nav_title = "From the floor"
quote = "“We stopped waiting for the mechanic.”"
attribution = "Night shift lead, May"
statement = "The biggest change was who owns the first ten minutes of a stop."
+++
Read the quote, then pause.

CLICK. Ownership of the first ten minutes moved to the operators. That is the change worth protecting.
"""
    f["slides/05-losses.md"] = """+++
layout = "bars"
eyebrow = "Where the time went"
title = "Changeovers were the biggest loss"
caption = "Hours lost per week, January"
source = "Source: downtime log"

[[bar]]
label = "Changeovers"
note = "Before SMED"
value = 14.5
unit = "hours a week"

[[bar]]
label = "Filler jams"
value = 9.2
unit = "hours a week"
color = "second"

[[bar]]
label = "Waiting on parts"
value = 4.1
unit = "hours a week"
color = "muted"
build = 1
+++
Changeovers cost 14 and a half hours a week. Jams were second.

CLICK. Parts waits were smaller but the easiest to fix.
"""
    f["slides/06-trend.md"] = """+++
layout = "chart"
eyebrow = "Trend"
title = "OEE climbed every month"
svg = "charts/oee.svg"
width = 1080
caption = "Weekly OEE, monthly average"
source = "Source: plant historian"

[[legend]]
label = "Line 4"
color = "var(--accent)"

[[event]]
label = "Feb"
text = "SMED pilot on the night shift"

[[event]]
label = "Apr"
text = "Filler seals replaced"
+++
The line climbed every month. February is the changeover pilot; April is the filler seals.
"""
    f["slides/07-plan.md"] = """+++
layout = "cards"
theme = "light"
eyebrow = "What we ask"
title = "Four decisions for this quarter"
source = "Line 4 plan, section 3"

[[card]]
tag = "01"
heading = "Make SMED the standard"
text = "Write the routine into the line standard and audit it monthly."

[[card]]
tag = "02"
heading = "Fund the filler study"
text = "Six weeks, one engineer, a go or no-go in September."

[[card]]
tag = "03"
heading = "Stock the top ten parts"
text = "Move the ten most-waited parts to the line-side crib."

[[card]]
tag = "04"
heading = "Report OEE weekly"
text = "One number on the board every Monday."
+++
Four decisions. The first costs nothing; the second is the only real spend.
"""
    f["slides/08-watch.md"] = """+++
layout = "rows"
theme = "light"
eyebrow = "What to watch"
title = "Three signals over the next quarter"
source = "Line 4 plan, section 4"

[[row]]
when = "July"
what = "Night shift OEE"
means = "Within 3 points of days: the standard holds"

[[row]]
when = "August"
what = "Changeover time"
means = "Under 25 minutes on every product"

[[row]]
when = "September"
what = "Filler study"
means = "Go or no-go on the second head"
build = 1
+++
Three signals. July tells us whether the standard holds on nights.

CLICK. September is the filler decision.
"""
    f["slides/09-poll.md"] = """+++
layout = "html"
eyebrow = "Interactive"
title = "Which loss should we attack next?"
file = "html/poll.html"
script = "hooks/poll.js"
steps = 3
source = "Click or press 1 to 3 to pick"
+++
An interactive slide: each click selects the next option; keys 1 to 3 jump.

Use it to ask the room.
"""
    f["slides/10-next.md"] = '''+++
layout = "text"
eyebrow = "Next steps"
title = "This week"
text = """
- Sign off the changeover standard
- Name the filler study engineer
- Move the top ten parts to the crib

Questions to *Dana* or *Sam*.
"""
+++
Close the loop: three actions this week.
'''
    f["slides/11-close.md"] = """+++
layout = "close"
eyebrow = "The bottom line"
quote = "“Line 4 proved the plant can change in a quarter.”"
small = "Full review: Line 4 plan, June"
+++
Thank the team. Take questions.
"""
    f[
        "charts/oee.svg"
    ] = """<svg viewBox="0 0 1080 560" width="1080" height="560" role="img" aria-label="Line chart: OEE 52% in January rising to 71% in June">
  <g class="sf" style="--d:150" stroke="#5B4F43" stroke-width="2">
    <line x1="100" y1="480" x2="1040" y2="480"/><line x1="100" y1="330" x2="1040" y2="330"/><line x1="100" y1="180" x2="1040" y2="180"/>
  </g>
  <g class="sf" style="--d:150" font-size="28" fill="#DDD1BE" text-anchor="end">
    <text x="84" y="490">50%</text><text x="84" y="340">60%</text><text x="84" y="190">70%</text>
  </g>
  <g class="sf" style="--d:150" font-size="28" fill="#DDD1BE" text-anchor="middle">
    <text x="150" y="530">Jan</text><text x="330" y="530">Feb</text><text x="510" y="530">Mar</text>
    <text x="690" y="530">Apr</text><text x="870" y="530">May</text><text x="1010" y="530">Jun</text>
  </g>
  <path class="draw" style="--d:500" pathLength="1" d="M150 450 L330 405 L510 330 L690 255 L870 210 L1010 165" fill="none" stroke="#FFB020" stroke-width="9" stroke-linejoin="round" stroke-linecap="round"/>
  <g fill="#FFB020" stroke="#12100D" stroke-width="5">
    <circle class="pt" style="--d:550" cx="150" cy="450" r="13"/><circle class="pt" style="--d:2250" cx="1010" cy="165" r="13"/>
  </g>
  <g font-size="34" font-weight="700" fill="#FBF8F2" text-anchor="middle">
    <text class="sf" style="--d:650" x="150" y="415">52%</text><text class="sf" style="--d:2300" x="1010" y="130">71%</text>
  </g>
</svg>
"""
    f["html/poll.html"] = """<div class="seg poll" style="margin-top:20px">
  <button type="button" data-k="0">Changeovers</button>
  <button type="button" data-k="1">Filler jams</button>
  <button type="button" data-k="2">Parts waits</button>
</div>
<p class="lead poll-say" style="margin-top:48px">Pick one.</p>
"""
    f[
        "hooks/poll.js"
    ] = """// Hook for the `poll` slide: Deck.hooks[<slide id>] = { steps, enter, step, leave, key, init }.
(function () {
  const SAY = ['Changeovers: 14.5 hours a week', 'Filler jams: 9.2 hours a week', 'Parts waits: 4.1 hours a week'];
  function pick(slide, k) {
    slide.querySelectorAll('.poll button').forEach(b => b.classList.toggle('sel', Number(b.dataset.k) === k));
    slide.querySelector('.poll-say').textContent = k >= 0 ? SAY[k] : 'Pick one.';
  }
  Deck.hooks['poll'] = {
    steps: 3,
    init(slide) { slide.querySelectorAll('.poll button').forEach(b => b.addEventListener('click', () => pick(slide, Number(b.dataset.k)))); },
    enter(slide, built) { pick(slide, built ? 2 : -1); },
    step(k, slide) { pick(slide, k - 1); },
    key(key, slide) { if (/^[1-3]$/.test(key)) { pick(slide, Number(key) - 1); return true; } return false; },
  };
})();
"""
    return f
