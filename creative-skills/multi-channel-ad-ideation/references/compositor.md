# Image Compositor Scripts

Python scripts for compositing logo overlays and headline text onto AI-generated images using Pillow and numpy.

**Used by**: [image-gen](../channels/image-gen/SKILL.md) channel skill

---

## Step 1: Save Base Image

Run these snippets in order in one Python session with Pillow 10.1+ and NumPy. Set `source_path` to the returned PNG path. Set `placement`, `concept_slug` and `final_size` from the confirmed concept and the [placement table](../channels/image-gen/SKILL.md). The example uses Profile Feed.

```python
from pathlib import Path
from datetime import datetime
from math import ceil
from PIL import Image

source_path = Path("<returned image path>")
placement, concept_slug = "profile-feed", "summer-sale"
final_size = (1080, 1080)
width, height = final_size
# Exclude Instagram controls from the usable rectangle.
side = ceil(width * 0.06) if placement == "reels" else 0
top = ceil(height * 0.14) if placement in ("stories", "reels") else 0
bottom = height - ceil(height * {"stories": 0.20, "reels": 0.35}.get(placement, 0))
right = width - side
# Pass these coordinates and the placement key to the editor for later adjustments.
safe_bounds = {"left": side, "top": top, "right": right, "bottom": bottom}
base_path = Path.cwd() / f"{placement}-{concept_slug}_base.png"
overlay_path = base_path.with_name(f"{placement}-{concept_slug}_with_logo.png")

with Image.open(source_path) as source:
    if source.width * final_size[1] != source.height * final_size[0]:
        raise ValueError("Confirm the crop or regenerate at the requested aspect ratio")
    source.convert("RGB").resize(final_size, Image.Resampling.LANCZOS).save(base_path)
```

## Step 2: Logo Overlay

Composite a brand logo onto the AI-generated base image with automatic light/dark variant selection.

```python
from PIL import Image
import numpy as np

LOGO_DARK_PATH = None   # Optional dark logo on light backgrounds
LOGO_LIGHT_PATH = None  # Optional light logo on dark backgrounds
LOGO_POSITION = "top-right"
LOGO_MAX_WIDTH = 100
LOGO_PADDING = 40

img = Image.open(base_path).convert("RGBA")
def logo_position(w, h):
    left, upper = side + LOGO_PADDING, top + LOGO_PADDING
    x, y = right - w - LOGO_PADDING, bottom - h - LOGO_PADDING
    if x < left or y < upper:
        raise ValueError("Reduce the logo size to fit the placement")
    return {"top-left": (left, upper), "top-right": (x, upper),
            "bottom-left": (left, y), "bottom-right": (x, y),
            "center": ((width-w)//2, (top+bottom-h)//2)}[LOGO_POSITION]

logo_box = None
if LOGO_DARK_PATH or LOGO_LIGHT_PATH:
    preferred = LOGO_DARK_PATH or LOGO_LIGHT_PATH
    if LOGO_DARK_PATH and LOGO_LIGHT_PATH:
        with Image.open(LOGO_DARK_PATH) as dark:
            sample_h = max(1, round(LOGO_MAX_WIDTH * dark.height / dark.width))
        x, y = logo_position(LOGO_MAX_WIDTH, sample_h)
        sample = img.crop((x, y, x+LOGO_MAX_WIDTH, y+sample_h)).convert("L")
        if np.mean(np.asarray(sample)) < 128:
            preferred = LOGO_LIGHT_PATH
    logo = Image.open(preferred).convert("RGBA")
    logo_height = max(1, round(LOGO_MAX_WIDTH * logo.height / logo.width))
    x, y = logo_position(LOGO_MAX_WIDTH, logo_height)
    logo = logo.resize((LOGO_MAX_WIDTH, logo_height), Image.Resampling.LANCZOS)
    logo_box = (x, y, x+logo.width, y+logo.height)
    img.alpha_composite(logo, dest=(x, y))
img.save(overlay_path)
```

With both variants, choose the light logo on a dark background and vice versa. A single supplied logo works on its own. Leave both paths unset to skip the logo.

## Step 3: Headline Text Compositing

Overlay headline text onto the generated image with gradient backdrop, font selection, shadow effects, and optional subtitle support.

```python
from PIL import Image, ImageDraw, ImageFont
from itertools import count
import os

HEADLINE_TEXT = "<Headline from confirmed concept>"
FONT_STYLE = "serif"       # serif, sans, or helvetica
FONT_SIZE = 72
TEXT_COLOR = (255, 255, 255, 255)
TEXT_POSITION = "bottom"   # bottom, center, or top
TEXT_PADDING = 60          # 60px for bottom/center, 200px for top (avoids logo)
GRADIENT_STYLE = "medium"  # subtle, medium, heavy
SUBTITLE_TEXT = None       # Optional: "Brand Name" for two-line treatment
SUBTITLE_FONT_STYLE = "serif"
SUBTITLE_FONT_SIZE = 36
SUBTITLE_COLOR = (255, 255, 255, 240)

img = Image.open(overlay_path).convert("RGBA")
width, height = img.size

# Keep the strongest contrast behind the text within the usable rectangle.
overlay = Image.new("RGBA", img.size)
draw_overlay = ImageDraw.Draw(overlay)
alpha_max, fraction = {"subtle": (120, .25), "medium": (180, .30), "heavy": (220, .40)}[GRADIENT_STYLE]
gradient_height = int((bottom-top)*fraction)
edge = {"top": top, "bottom": bottom, "center": (top+bottom)//2}[TEXT_POSITION]
opposite = bottom if TEXT_POSITION == "top" else top
for row in range(height):
    distance = abs(row-edge)
    if SUBTITLE_TEXT:
        distance = min(distance, abs(row-opposite))
    alpha = max(0, int(alpha_max * (1 - distance / gradient_height)))
    draw_overlay.line((0, row, width, row), fill=(0, 0, 0, alpha))
img = Image.alpha_composite(img, overlay)

# Font selection
font_map = {
    "serif": ["/System/Library/Fonts/Supplemental/Georgia Bold.ttf", "/System/Library/Fonts/Supplemental/Georgia.ttf"],
    "sans": ["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Supplemental/Verdana Bold.ttf"],
    "helvetica": ["/System/Library/Fonts/Helvetica.ttc"],
}
def load_font(style, size):
    for fp in font_map.get(style, font_map["sans"]):
        if os.path.exists(fp):
            try: return ImageFont.truetype(fp, size)
            except OSError: continue
    return ImageFont.load_default(size=size)

draw = ImageDraw.Draw(img)
def add_line(text, style, size, color, position, padding):
    font = load_font(style, size)
    l, t, r, b = draw.textbbox((0, 0), text, font=font)
    w, h = r-l, b-t
    x = (width-w)//2
    y = {"top": top+padding, "bottom": bottom-h-padding,
         "center": (top+bottom-h)//2}[position]
    if x < side+4 or y < top+4 or y+h+4 > bottom:
        raise ValueError("Shorten the line or reduce font size to fit the safe area")
    if logo_box:
        a, u, c, v = logo_box
        if x < c and x+w > a and y < v and y+h > u:
            raise ValueError("Move the text or logo to avoid overlap")
    for ox, oy in [(3, 3), (-1, -1), (2, 2), (0, 3)]:
        draw.text((x-l+ox, y-t+oy), text, fill=(0, 0, 0, 220), font=font)
    draw.text((x-l, y-t), text, fill=color, font=font)

add_line(HEADLINE_TEXT, FONT_STYLE, FONT_SIZE, TEXT_COLOR, TEXT_POSITION, TEXT_PADDING)
if SUBTITLE_TEXT:
    add_line(SUBTITLE_TEXT, SUBTITLE_FONT_STYLE, SUBTITLE_FONT_SIZE, SUBTITLE_COLOR,
             "bottom" if TEXT_POSITION == "top" else "top", 60)

stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
for version in count(1):
    suffix = "" if version == 1 else f"-v{version}"
    final_path = Path.cwd() / f"instagram-{placement}-ad-{concept_slug}-{stamp}{suffix}.png"
    try:
        output = final_path.open("xb")
    except FileExistsError:
        continue
    with output:
        img.convert("RGB").save(output, format="PNG")
    break
print(final_path)
```
