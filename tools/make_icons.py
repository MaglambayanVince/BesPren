"""Draws the app icons (run once, or again if you change the design):  python tools/make_icons.py
Needs Pillow:  pip install pillow"""
import os
from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "icons")
NAVY, YELLOW, WHITE = (20, 33, 61), (255, 224, 138), (255, 255, 255)
FONTS = ["/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]


def font(size):
    for path in FONTS:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def icon(size, rounded=True, content=1.0):
    """content < 1 keeps the artwork inside a 'safe zone' (needed for maskable icons)."""
    scale = 4                                              # draw big, then shrink for smooth edges
    big = size * scale
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if rounded:
        d.rounded_rectangle([0, 0, big - 1, big - 1], radius=int(big * 0.22), fill=NAVY)
    else:
        d.rectangle([0, 0, big, big], fill=NAVY)
    f = font(int(big * 0.62 * content))
    box = d.textbbox((0, 0), "B", font=f)
    w, h = box[2] - box[0], box[3] - box[1]
    x, y = (big - w) / 2 - box[0], (big - h) / 2 - box[1] - big * 0.04 * content
    d.text((x, y), "B", font=f, fill=WHITE)
    bar_w, bar_h = big * 0.34 * content, big * 0.045 * content
    cx, by = big / 2, y + box[3] + big * 0.07 * content
    d.rounded_rectangle([cx - bar_w / 2, by, cx + bar_w / 2, by + bar_h], radius=int(bar_h / 2), fill=YELLOW)
    return img.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    icon(192).save(os.path.join(OUT, "icon-192.png"))
    icon(512).save(os.path.join(OUT, "icon-512.png"))
    icon(512, rounded=False, content=0.72).save(os.path.join(OUT, "maskable-512.png"))      # Android crops its own shape
    icon(180, rounded=False).convert("RGB").save(os.path.join(OUT, "apple-touch-icon.png"))  # iOS rounds the corners itself
    icon(32).save(os.path.join(OUT, "favicon-32.png"))
    with open(os.path.join(OUT, "icon.svg"), "w") as f:
        f.write('''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128"><rect width="128" height="128" rx="28" fill="#14213D"/>
<path fill="#fff" fill-rule="evenodd" d="M40 28h26c15 0 23 7 23 18 0 8-5 13-12 15 9 2 15 8 15 18 0 12-9 20-25 20H40zm14 14v14h9c6 0 9-3 9-7s-3-7-9-7zm0 28v16h11c6 0 10-3 10-8s-4-8-10-8z"/>
<rect x="46" y="108" width="36" height="6" rx="3" fill="#FFE08A"/></svg>''')
    print("icons written to", OUT)
