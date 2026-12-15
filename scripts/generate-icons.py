#!/usr/bin/env python3
"""Erzeugt alle Logo-/Icon-Dateien in app/static/ aus einer Vektor-Definition.

Das Logo (blaue Wellen-Balken in Rautenform mit „0“ in der Mitte) wird hier
einmalig als SVG beschrieben; daraus werden logo.svg (transparent, für die
Web-UI), favicon.svg/.ico, PNG-Favicons, Apple-Touch-Icon und die
PWA-/Android-Icons (inkl. maskable) gerendert.

Voraussetzungen (nur für dieses Skript, nicht für den App-Betrieb):
  rsvg-convert (Paket librsvg2-bin) und Pillow (für die .ico-Datei).
Aufruf aus dem Repo-Root:  python3 scripts/generate-icons.py
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "app" / "static"

BLUE = "#4f8cff"   # entspricht --accent in app/static/style.css
BG = "#0f1115"     # entspricht --bg in app/static/style.css

SIZE = 512
BAR_H = 24                      # Balkenstärke (= Strichstärke der „0“)
# Zeilen-Mittelpunkte der 11 Balken-Zeilen (Pitch 41, symmetrisch zu 256)
ROWS = [51, 92, 133, 174, 215, 256, 297, 338, 379, 420, 461]
# Balken: (x, Breite, Zeile). Unten/oben gespiegelt, Mitte durch die „0“ geteilt:
# innere Kante der geteilten Balken fest bei x=202 (links) bzw. 310 (rechts).
BARS = [
    (220, 72, 0),    # Spitze oben
    (180, 152, 1),
    (144, 224, 2),
    (129, 73, 3), (310, 73, 3),
    (92, 110, 4), (310, 110, 4),
    (48, 154, 5), (310, 154, 5),   # breiteste Zeile (Mitte)
    (92, 110, 6), (310, 110, 6),
    (129, 73, 7), (310, 73, 7),
    (144, 224, 8),
    (180, 152, 9),
    (220, 72, 10),   # Spitze unten
]
# „0“ in der Mitte: Außenmaß 217–295 × 177–334, als gestrichenes Rechteck
OVAL = (229, 189, 54, 133, 27)  # x, y, Breite, Höhe, Radius (Stadium-Form)


def artwork() -> str:
    lines = []
    for x, w, row in BARS:
        y = ROWS[row] - BAR_H / 2
        lines.append(
            f'  <rect x="{x:g}" y="{y:g}" width="{w:g}" height="{BAR_H}" '
            f'rx="{BAR_H / 2:g}" fill="{BLUE}"/>'
        )
    ox, oy, ow, oh, or_ = OVAL
    lines.append(
        f'  <rect x="{ox:g}" y="{oy:g}" width="{ow:g}" height="{oh:g}" rx="{or_:g}" '
        f'fill="none" stroke="{BLUE}" stroke-width="{BAR_H}"/>'
    )
    return "\n".join(lines)


def svg(background: str | None = None, scale: float = 1.0) -> str:
    """SVG-String; background: None (transparent), 'rounded' oder 'full'."""
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"'
        ' role="img" aria-labelledby="title">',
        '  <title>Transcriber</title>',
    ]
    if background == "full":
        parts.append(f'  <rect width="512" height="512" fill="{BG}"/>')
    elif background == "rounded":
        parts.append(f'  <rect width="512" height="512" rx="112" fill="{BG}"/>')
    body = artwork()
    if scale != 1.0:  # z. B. maskable: Motiv kleiner in die Safe-Zone zentrieren
        body = "\n".join("  " + line.strip() for line in body.splitlines())
        parts.append(
            f'  <g transform="translate(256 256) scale({scale:g}) '
            f'translate(-256 -256)">\n{body}\n  </g>'
        )
    else:
        parts.append(body)
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def render(svg_text: str, out: Path, size: int, tmp: Path) -> None:
    src = tmp / f"src-{size}.svg"
    src.write_text(svg_text, encoding="utf-8")
    subprocess.run(
        ["rsvg-convert", "-w", str(size), "-h", str(size), "-o", str(out), str(src)],
        check=True,
    )
    print(f"  {out.name} ({size}x{size})")


def main() -> int:
    if not shutil.which("rsvg-convert"):
        print("rsvg-convert fehlt (Paket librsvg2-bin installieren).", file=sys.stderr)
        return 1
    try:
        from PIL import Image
    except ImportError:
        print("Pillow fehlt (pip install Pillow) – wird für favicon.ico gebraucht.",
              file=sys.stderr)
        return 1

    STATIC.mkdir(parents=True, exist_ok=True)
    (STATIC / "logo.svg").write_text(svg(), encoding="utf-8")
    print("  logo.svg (transparent)")
    favicon_svg = svg("rounded")
    (STATIC / "favicon.svg").write_text(favicon_svg, encoding="utf-8")
    print("  favicon.svg (abgerundeter dunkler Hintergrund)")

    full = svg("full")                    # deckendes Quadrat (iOS/Android/PWA)
    maskable = svg("full", scale=0.72)    # Motiv in der Maskable-Safe-Zone
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        render(favicon_svg, STATIC / "favicon-16x16.png", 16, tmp)
        render(favicon_svg, STATIC / "favicon-32x32.png", 32, tmp)
        render(full, STATIC / "apple-touch-icon.png", 180, tmp)
        render(full, STATIC / "android-chrome-192x192.png", 192, tmp)
        render(full, STATIC / "android-chrome-512x512.png", 512, tmp)
        render(maskable, STATIC / "maskable-icon-512x512.png", 512, tmp)
        render(favicon_svg, tmp / "favicon-48.png", 48, tmp)
        icon = Image.open(tmp / "favicon-48.png").convert("RGBA")
        icon.save(STATIC / "favicon.ico", format="ICO",
                  sizes=[(16, 16), (32, 32), (48, 48)])
        print("  favicon.ico (16/32/48)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
