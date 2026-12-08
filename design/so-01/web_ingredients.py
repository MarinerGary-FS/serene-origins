"""Crop the transparent ingredient renders into 400 px WebP tiles for the scroll preview."""
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "public/ingredient-preview/preview/product-experience/ingredients"
OUT.mkdir(parents=True, exist_ok=True)
for s in ["lysine", "olive-leaf", "reishi", "astragalus", "zinc", "vitamin-d3", "selenium"]:
    im = Image.open(HERE / f"renders/ingredients/{s}-transparent.png")
    a = im.getchannel("A").point(lambda v: 255 if v > 40 else 0)  # ignore faint contact shadow when cropping
    im = im.crop(a.getbbox())
    k = min(360 / im.width, 360 / im.height)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    c = Image.new("RGBA", (400, 400))
    c.paste(im, ((400 - im.width) // 2, (400 - im.height) // 2), im)
    c.save(OUT / f"{s}.webp", quality=84, method=6)
    print(s, (OUT / f"{s}.webp").stat().st_size)
