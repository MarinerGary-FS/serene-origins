"""Encode the reveal sequence for the web: PNG frames -> WebP (alpha) + track.json.

  python3 web_reveal.py build/reveal ../../public/ingredient-preview/preview/product-experience/reveal
"""
import json
import shutil
import sys
from pathlib import Path

from PIL import Image

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
for fmt in ("desktop", "mobile"):
    s, d = src / fmt, dst / fmt
    if not (s / "track.json").exists():
        continue
    d.mkdir(parents=True, exist_ok=True)
    total = 0
    for png in sorted(s.glob("*.png")):
        out = d / f"{int(png.stem):03d}.webp"
        Image.open(png).save(out, "WEBP", quality=80, alpha_quality=70, method=6)
        total += out.stat().st_size
    shutil.copy(s / "track.json", d / "track.json")
    print(fmt, len(list(d.glob('*.webp'))), "frames", round(total / 1e6, 2), "MB")
