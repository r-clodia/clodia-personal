"""The provisional icon of Clodia Personal: "CP" on an amber squircle.

It only has to tell the app apart from the old Clodia.app in the Dock until
the real artwork exists. Regenerate the icon set with:
    python3 app/src-tauri/icons/src/make-provisional-icon.py
    (cd app && npx tauri icon src-tauri/icons/src/provisional-1024.png)
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

N = 1024
OUT = Path(__file__).with_name("provisional-1024.png")

# macOS icon grid: the shape is 824 px inside a 1024 canvas.
pad, radius = 100, 185
top, bottom = (232, 150, 60), (176, 74, 38)
grad = Image.new("RGB", (N, N))
px = grad.load()
for y in range(N):
    t = y / (N - 1)
    c = tuple(round(a + (b - a) * t) for a, b in zip(top, bottom))
    for x in range(N):
        px[x, y] = c
mask = Image.new("L", (N, N), 0)
ImageDraw.Draw(mask).rounded_rectangle((pad, pad, N - pad, N - pad), radius, fill=255)
img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
img.paste(grad, (0, 0), mask)

d = ImageDraw.Draw(img)
font = None
for f in ("/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
          "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
          "DejaVuSerif-Bold.ttf"):
    try:
        font = ImageFont.truetype(f, 400)
        break
    except OSError:
        pass
font = font or ImageFont.load_default()
cream = (250, 240, 222, 255)
d.text((N / 2, N / 2 - 20), "CP", font=font, fill=cream, anchor="mm")
# A thin band reading PROVISIONAL, so nobody mistakes it for final artwork.
small = font.font_variant(size=70) if hasattr(font, "font_variant") else font
d.text((N / 2, N - pad - 110), "PROVISIONAL", font=small, fill=(250, 240, 222, 200), anchor="mm")
img.save(OUT, optimize=True)
print(OUT)
