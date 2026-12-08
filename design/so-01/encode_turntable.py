"""Encode a turntable frame folder onto the rig's backdrop as H.264.

  python3 encode_turntable.py exports/turntable/16x9 [--rig studio-soft] [--fps 24]
Writes <folder>.mp4 next to the folder. Needs Pillow and ffmpeg.
"""
import argparse, json, subprocess, tempfile
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
p = argparse.ArgumentParser()
p.add_argument("frames")
p.add_argument("--rig", default="studio-soft")
p.add_argument("--fps", type=int, default=24)
a = p.parse_args()
frames = Path(a.frames)
w, h = Image.open(sorted(frames.glob("*.png"))[0]).size
bd = json.loads((HERE / "lighting.json").read_text())[a.rig]["backdrop"]
bg = Image.new("RGB", (w, h))
for y in range(h):
    f = y / (h - 1)
    c = tuple(round(bd["top"][i] * (1 - f) + bd["bottom"][i] * f) for i in range(3))
    bg.paste(c, (0, y, w, y + 1))
with tempfile.NamedTemporaryFile(suffix=".png") as tmp:
    bg.save(tmp.name)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", tmp.name, "-framerate", str(a.fps),
                    "-i", str(frames / "%04d.png"), "-filter_complex", "[0][1]overlay=shortest=1,format=yuv420p",
                    "-c:v", "libx264", "-crf", "16", "-movflags", "+faststart", str(frames) + ".mp4"], check=True)
print(str(frames) + ".mp4")
