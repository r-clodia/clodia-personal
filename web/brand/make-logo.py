"""Draw the Clodia Personal mark: the brand master and the macOS app icon.

One drawing, two outputs:
- `web/brand/logo-master.png`: the lockup (badge + wordmark) on a transparent
  1536x1024 canvas, the input of `web/scripts/gen-brand-assets.py`;
- `app/src-tauri/icons/src/icon-1024.png`: the badge alone, for
  `npx tauri icon` (see that folder).

The badge is an amber disc in a cream ring with a "CP" monogram. It is
deliberately unlike the portrait of the old Clodia.app. Needs macOS fonts
(Georgia, Avenir Next); the CI check only re-encodes the committed master.

    python3 web/brand/make-logo.py
    python3 web/scripts/gen-brand-assets.py      # from web/
    (cd app && npx tauri icon src-tauri/icons/src/icon-1024.png)
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

REPO = Path(__file__).resolve().parents[2]
MASTER = REPO / "web" / "brand" / "logo-master.png"
ICON = REPO / "app" / "src-tauri" / "icons" / "src" / "icon-1024.png"

CREAM = (225, 220, 207, 255)       # the wordmark cream of the brand (#e1dccf)
AMBER_TOP, AMBER_BOTTOM = (236, 158, 66), (178, 76, 38)
DARK = (29, 23, 20, 255)
SERIF = "/System/Library/Fonts/Supplemental/Georgia Bold.ttf"
SANS = "/System/Library/Fonts/Avenir Next.ttc"


def badge(d: int) -> Image.Image:
    """The round mark, d x d, drawn at 4x and scaled down for clean edges."""
    k = 4
    n = d * k
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((0, 0, n - 1, n - 1), fill=DARK)
    ring = round(n * 0.045)
    draw.ellipse((ring, ring, n - 1 - ring, n - 1 - ring), fill=CREAM)
    inner = ring + round(n * 0.022)
    # amber disc with a vertical gradient
    grad = Image.new("RGBA", (n, n))
    gp = grad.load()
    for y in range(n):
        t = y / (n - 1)
        c = tuple(round(a + (b - a) * t) for a, b in zip(AMBER_TOP, AMBER_BOTTOM)) + (255,)
        for x in range(n):
            gp[x, y] = c
    mask = Image.new("L", (n, n), 0)
    ImageDraw.Draw(mask).ellipse((inner, inner, n - 1 - inner, n - 1 - inner), fill=255)
    img.paste(grad, (0, 0), mask)
    # monogram, with a soft shadow
    font = ImageFont.truetype(SERIF, round(n * 0.40))
    shadow = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).text((n / 2 + n * 0.008, n / 2 + n * 0.018), "CP", font=font,
                                fill=(60, 20, 5, 110), anchor="mm")
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(n * 0.012)))
    ImageDraw.Draw(img).text((n / 2, n / 2 + n * 0.01), "CP", font=font, fill=(250, 242, 226, 255), anchor="mm")
    return img.resize((d, d), Image.LANCZOS)


def master() -> Image.Image:
    W, H = 1536, 1024
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = 330
    x0, y0 = 226, (H - d) // 2 - 41
    img.alpha_composite(badge(d), (x0, y0))
    draw = ImageDraw.Draw(img)
    word = ImageFont.truetype(SANS, 112, index=0)  # Avenir Next Regular
    tag = ImageFont.truetype(SANS, 44, index=0)
    tx = x0 + d + 54
    cy = y0 + d / 2
    draw.text((tx, cy - 18), "Clodia", font=word, fill=CREAM, anchor="ls")
    cw = draw.textlength("Clodia ", font=word)
    draw.text((tx + cw, cy - 18), "Personal", font=word, fill=AMBER_TOP + (255,), anchor="ls")
    draw.text((tx + 4, cy + 62), "your own AI agents, on your Mac", font=tag,
              fill=(225, 220, 207, 190), anchor="ls")
    return img


def icon() -> Image.Image:
    # macOS grid: an 824 px shape inside the 1024 canvas.
    img = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    img.alpha_composite(badge(824), (100, 100))
    return img


if __name__ == "__main__":
    master().save(MASTER, optimize=True)
    ICON.parent.mkdir(parents=True, exist_ok=True)
    icon().save(ICON, optimize=True)
    print(MASTER, ICON, sep="\n")
