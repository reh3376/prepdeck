#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Write assets/fonts.css with IBM Plex Sans and Mono embedded as data URIs.

    uv run make_fonts.py <folder with the fontsource woff2 files> <book>/assets/fonts.css

Get the files (SIL Open Font License) with:
    npm pack @fontsource/ibm-plex-sans@5 @fontsource/ibm-plex-mono@5
    tar xzf fontsource-ibm-plex-sans-*.tgz && tar xzf fontsource-ibm-plex-mono-*.tgz
and pass the folder that holds both package/files folders (searched recursively).
"""

from __future__ import annotations

import base64
import sys
from pathlib import Path

WANT = [("IBM Plex Sans", "ibm-plex-sans", w) for w in (400, 500, 600)] + [
    ("IBM Plex Mono", "ibm-plex-mono", w) for w in (400, 500)
]


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    rules = [
        "/* IBM Plex Sans and IBM Plex Mono (latin subset), SIL Open Font License 1.1.\n   Embedded as data URIs so the book renders offline from file:// in any browser. */"
    ]
    for family, stem, weight in WANT:
        hits = sorted(src.rglob(f"{stem}-latin-{weight}-normal.woff2"))
        if not hits:
            raise SystemExit(f"missing {stem}-latin-{weight}-normal.woff2 under {src}")
        b64 = base64.b64encode(hits[0].read_bytes()).decode("ascii")
        rules.append(
            f"@font-face{{font-family:'{family}';font-style:normal;font-weight:{weight};font-display:swap;src:url(data:font/woff2;base64,{b64}) format('woff2')}}"
        )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(rules) + "\n", encoding="utf-8")
    print(f"Wrote {out} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
