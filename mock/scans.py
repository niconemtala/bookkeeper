"""Scanned and photographed documents for the mock inbox: images in a PDF, no text layer.

Uses Pillow, only to make test data.
"""
from __future__ import annotations

import random
import time

from PIL import Image, ImageDraw, ImageFilter, ImageFont

MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FIXED = time.gmtime(1796040000)  # fixed, so the same bytes come out every time


def _font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


def till_receipt(path, lines, seed, width=420, fade=0.0, angle=1.5, size=19, fmt="PDF"):
    """A thermal till receipt, photographed: narrow, slightly rotated, grainy, maybe faded."""
    rnd = random.Random(seed)
    font = _font(MONO, size)
    h = 60 + len(lines) * (size + 9)
    img = Image.new("L", (width, h), 250)
    d = ImageDraw.Draw(img)
    y = 30
    for text in lines:
        if text.startswith("^"):  # centred
            text = text[1:]
            w = d.textlength(text, font=font)
            d.text(((width - w) / 2, y), text, fill=int(30 + fade * 150), font=font)
        else:
            d.text((22, y), text, fill=int(30 + fade * 150), font=font)
        y += size + 9
    px = img.load()
    for _ in range(width * h // 9):  # grain
        x, yy = rnd.randrange(width), rnd.randrange(h)
        px[x, yy] = max(0, min(255, px[x, yy] + rnd.randint(-60, 60)))
    img = img.filter(ImageFilter.GaussianBlur(0.6))
    bg = Image.new("L", (width + 160, h + 160), 120)
    bg.paste(img, (80, 80))
    bg = bg.rotate(angle, resample=Image.BICUBIC, fillcolor=120)
    if fmt == "JPEG":  # a phone photo sent straight from a chat app
        bg.convert("RGB").save(path, "JPEG", quality=72)
    else:
        bg.convert("RGB").save(path, "PDF", resolution=150, quality=70, creationDate=FIXED, modDate=FIXED)


def logo(path):
    """The kind of email-signature image that rides along with real attachments."""
    img = Image.new("RGB", (220, 60), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, 50, 59), fill=(0, 47, 167))
    d.text((62, 18), "Harbour Offices", fill=(30, 30, 30), font=_font(SANS, 18))
    img.save(path, "PNG", optimize=False)


def scanned_letter(path, lines, seed, angle=0.8):
    """An A4 page that went through an office scanner: grey, a little skewed, soft."""
    rnd = random.Random(seed)
    W, H = 1240, 1754
    img = Image.new("L", (W, H), 236)
    d = ImageDraw.Draw(img)
    y = 110
    for item in lines:
        text, size, bold = item if isinstance(item, tuple) else (item, 24, False)
        if text:
            d.text((110, y), text, fill=45 if not bold else 15, font=_font(SANS, size))
        y += int(size * 1.6) if text else 22
    px = img.load()
    for _ in range(W * H // 25):
        x, yy = rnd.randrange(W), rnd.randrange(H)
        px[x, yy] = max(0, min(255, px[x, yy] + rnd.randint(-40, 40)))
    img = img.filter(ImageFilter.GaussianBlur(0.9)).rotate(angle, resample=Image.BICUBIC, fillcolor=236)
    img.convert("RGB").save(path, "PDF", resolution=150, quality=55, creationDate=FIXED, modDate=FIXED)
