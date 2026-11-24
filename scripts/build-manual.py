#!/usr/bin/env python3
"""Build the user manual as PDF and DOCX, in English and Persian.

    python3 scripts/build-manual.py            # all four files
    python3 scripts/build-manual.py fa         # Persian only

Sources: docs/user-manual/{en,fa}.md, images in docs/user-manual/images/<language>/
(made by scripts/capture-screenshots.mjs) and print styles in docs/user-manual/manual.css.
Output: docs/user-manual/build/user-manual-<language>.{pdf,docx}.

Needs pandoc and Google Chrome (or Chromium; set CHROME=...). The Persian PDF uses the
Vazirmatn font from frontend/node_modules, so run `npm install` in frontend/ first.
Only the Python standard library is used.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANUAL = ROOT / "docs" / "user-manual"
BUILD = MANUAL / "build"
FONT = ROOT / "frontend" / "node_modules" / "vazirmatn" / "fonts" / "webfonts"
LANGUAGES = ("en", "fa")

# Page layout in twentieths of a point (twips), as Word stores it: A4 with 2 cm margins.
PAGE_WIDTH, PAGE_HEIGHT, MARGIN = 11906, 16838, 1134
TEXT_WIDTH = PAGE_WIDTH - 2 * MARGIN

# Word rejects or "repairs" files whose property elements are out of schema order, and
# pandoc 2.5 writes some of them in the wrong place. These are the schema orders of the
# elements pandoc produces (ECMA-376 CT_PPr and CT_RPr), used to sort them back.
PPR_ORDER = [
    "pStyle",
    "keepNext",
    "keepLines",
    "pageBreakBefore",
    "widowControl",
    "numPr",
    "pBdr",
    "shd",
    "tabs",
    "bidi",
    "spacing",
    "ind",
    "contextualSpacing",
    "jc",
    "outlineLvl",
    "cnfStyle",
    "rPr",
    "sectPr",
]
RPR_ORDER = [
    "rStyle",
    "rFonts",
    "b",
    "bCs",
    "i",
    "iCs",
    "caps",
    "smallCaps",
    "strike",
    "dstrike",
    "noProof",
    "vanish",
    "color",
    "spacing",
    "sz",
    "szCs",
    "highlight",
    "u",
    "shd",
    "vertAlign",
    "rtl",
    "cs",
    "lang",
]


def run(*command: str) -> None:
    subprocess.run(command, check=True, cwd=MANUAL)


def find_chrome() -> str:
    for name in (os.environ.get("CHROME"), "google-chrome", "chromium", "chromium-browser"):
        if name and shutil.which(name):
            return name
    sys.exit("Google Chrome or Chromium is needed for the PDF (set CHROME=/path/to/chrome).")


def build_pdf(language: str, chrome: str) -> Path:
    """Markdown -> standalone HTML (pandoc) -> PDF (headless Chrome)."""
    target = BUILD / f"user-manual-{language}.pdf"
    # The HTML lives next to the sources so the relative image, CSS and font paths work.
    html = MANUAL / f".print-{language}.html"
    try:
        run(
            "pandoc",
            f"{language}.md",
            "--standalone",
            "--toc",
            "--toc-depth=2",
            "--to=html5",
            "--css=manual.css",
            f"--output={html.name}",
        )
        with tempfile.TemporaryDirectory() as profile:
            subprocess.run(
                [
                    chrome,
                    "--headless=new",
                    "--disable-gpu",
                    f"--user-data-dir={profile}",
                    "--no-pdf-header-footer",
                    "--print-to-pdf-no-header",
                    "--virtual-time-budget=15000",
                    "--run-all-compositor-stages-before-draw",
                    f"--print-to-pdf={target}",
                    html.as_uri(),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
    finally:
        html.unlink(missing_ok=True)
    return target


def _children(content: str) -> list[str] | None:
    """Splits the inside of a property element into its child elements, or None if unsure."""
    pieces = [
        m.group(0)
        for m in re.finditer(r"<w:(\w+)\b[^>]*?/>|<w:(\w+)\b[^>]*>.*?</w:\2>", content, re.DOTALL)
    ]
    # Only reorder when the pieces are exactly the content (apart from whitespace).
    return pieces if "".join(pieces) == re.sub(r">\s+<", "><", content.strip()) else None


def _sorted_properties(xml: str, tag: str, order: list[str]) -> str:
    """Puts the children of every <w:tag> (pPr or rPr) into schema order."""

    def rank(piece: str) -> int:
        name = re.match(r"<w:(\w+)", piece).group(1)
        return order.index(name) if name in order else len(order)

    def fix(match: re.Match) -> str:
        pieces = _children(match.group(1))
        if pieces is None:
            return match.group(0)
        return f"<w:{tag}>" + "".join(sorted(pieces, key=rank)) + f"</w:{tag}>"

    return re.sub(rf"<w:{tag}>(.*?)</w:{tag}>", fix, xml, flags=re.DOTALL)


def _fix_table(match: re.Match) -> str:
    """Full text width and a real column grid. Pandoc 2.5 writes width 0 and an empty grid
    for tables whose source lines are short, which some programs draw as an empty line."""
    table = match.group(0)
    first_row = re.search(r"<w:tr>.*?</w:tr>", table, re.DOTALL).group(0)
    columns = len(re.findall(r"<w:tc>", first_row))
    widths = [int(float(w)) for w in re.findall(r'<w:gridCol w:w="([\d.]+)"', table)]
    if len(widths) != columns or sum(widths) == 0:
        widths = [1] * columns
    total = sum(widths)
    grid = "".join(f'<w:gridCol w:w="{TEXT_WIDTH * w // total}" />' for w in widths)
    table = re.sub(
        r"<w:tblGrid />|<w:tblGrid>.*?</w:tblGrid>",
        f"<w:tblGrid>{grid}</w:tblGrid>",
        table,
        count=1,
        flags=re.DOTALL,
    )
    return re.sub(r"<w:tblW [^>]*/>", '<w:tblW w:type="pct" w:w="5000" />', table, count=1)


def fix_docx(path: Path, language: str) -> None:
    """Adjust what pandoc 2.5 gets wrong or leaves out: element order, table grids, A4 pages,
    and for Persian a right-to-left layout and font."""
    with zipfile.ZipFile(path) as source:
        parts = {name: source.read(name) for name in source.namelist()}
    rtl = language == "fa"

    document = parts["word/document.xml"].decode("utf-8")
    document = re.sub(r"<w:tbl>.*?</w:tbl>", _fix_table, document, flags=re.DOTALL)
    document = _sorted_properties(document, "pPr", PPR_ORDER)
    document = _sorted_properties(document, "rPr", RPR_ORDER)
    if rtl:
        # Table columns run right to left. In <w:tblPr>, bidiVisual must follow tblStyle.
        document = re.sub(r"(<w:tblPr>(?:<w:tblStyle [^>]*/>)?)", r"\1<w:bidiVisual />", document)
    # Page size and margins; pandoc's default template has no section properties at all.
    section = (
        f'<w:sectPr><w:pgSz w:w="{PAGE_WIDTH}" w:h="{PAGE_HEIGHT}" />'
        f'<w:pgMar w:top="{MARGIN}" w:right="{MARGIN}" w:bottom="{MARGIN}" '
        f'w:left="{MARGIN}" w:header="709" w:footer="709" w:gutter="0" />'
        + ("<w:bidi />" if rtl else "")
        + "</w:sectPr>"
    )
    document = re.sub(r"<w:sectPr>.*?</w:sectPr>", "", document, flags=re.DOTALL)
    document = document.replace("</w:body>", section + "</w:body>")

    styles = parts["word/styles.xml"].decode("utf-8")
    if rtl:
        # Persian text is a "complex script" in Word: its font comes from the cs attribute.
        # Vazirmatn is used when installed; otherwise Word falls back to another font.
        fonts = (
            '<w:rFonts w:ascii="Vazirmatn" w:hAnsi="Vazirmatn" w:eastAsia="Vazirmatn" '
            'w:cs="Vazirmatn" />'
        )
        styles = re.sub(
            r"(<w:rPrDefault>\s*<w:rPr>)(.*?)(</w:rPr>)",
            lambda m: (
                m.group(1) + fonts + re.sub(r"<w:rFonts [^>]*/>", "", m.group(2)) + m.group(3)
            ),
            styles,
            count=1,
            flags=re.DOTALL,
        )
        styles = re.sub(r'(<w:lang [^>]*?w:bidi=")[^"]*"', r'\1fa-IR"', styles, count=1)
    styles = _sorted_properties(styles, "rPr", RPR_ORDER)

    parts["word/document.xml"] = document.encode("utf-8")
    parts["word/styles.xml"] = styles.encode("utf-8")
    temporary = path.with_suffix(".tmp")
    with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as target:
        for name, data in parts.items():
            target.writestr(name, data)
    temporary.replace(path)


def build_docx(language: str) -> Path:
    target = BUILD / f"user-manual-{language}.docx"
    run(
        "pandoc",
        f"{language}.md",
        "--toc",
        "--toc-depth=2",
        "--resource-path=.",
        f"--output={target}",
    )
    fix_docx(target, language)
    return target


def main() -> None:
    languages = sys.argv[1:] or list(LANGUAGES)
    unknown = set(languages) - set(LANGUAGES)
    if unknown:
        sys.exit(f"Unknown language(s): {', '.join(sorted(unknown))}. Use: {' '.join(LANGUAGES)}")
    if not shutil.which("pandoc"):
        sys.exit("pandoc is needed: sudo apt install pandoc")
    if not (FONT / "Vazirmatn-Regular.woff2").exists():
        sys.exit("The Vazirmatn font is missing: run `npm install` in frontend/.")
    chrome = find_chrome()

    BUILD.mkdir(exist_ok=True)
    for language in languages:
        for path in (build_pdf(language, chrome), build_docx(language)):
            print(f"{path.relative_to(ROOT)}  {path.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
