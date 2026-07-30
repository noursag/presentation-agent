import os
from svglib.svglib import svg2rlg
from reportlab.graphics import renderPM
from PIL import Image

ILLUSTRATION_SOURCE_DIR = "assets/illustrations"
ILLUSTRATION_CACHE_DIR = "assets/illustrations_cache"
TARGET_SIZE = 500  # bigger than icons, since these are feature illustrations


def _make_background_transparent(png_path: str):
    img = Image.open(png_path).convert("RGBA")
    pixels = img.getdata()
    new_pixels = []
    for r, g, b, a in pixels:
        if r > 245 and g > 245 and b > 245:
            new_pixels.append((r, g, b, 0))
        else:
            new_pixels.append((r, g, b, a))
    img.putdata(new_pixels)
    img.save(png_path)


def get_illustration(keyword: str) -> str:
    """
    Looks up a curated local unDraw illustration matching the keyword
    (e.g. 'teamwork', 'data', 'idea'), converts it to a sharp PNG with a
    transparent background, caches it, and returns the local file path.

    Unlike get_icon, this does NOT call a live API — unDraw illustrations
    are downloaded once manually into assets/illustrations/, since there's
    no reliable keyword-search API for this asset type. Use this sparingly,
    for one feature illustration per deck rather than every slide, since
    the local set is small and fixed.
    """
    os.makedirs(ILLUSTRATION_CACHE_DIR, exist_ok=True)

    safe_name = keyword.strip().lower().replace(" ", "_")

    if not os.path.exists(ILLUSTRATION_SOURCE_DIR):
        return "No illustrations available at all — assets/illustrations/ folder doesn't exist."

    all_svgs = [f for f in os.listdir(ILLUSTRATION_SOURCE_DIR) if f.endswith(".svg")]
    if not all_svgs:
        return "No illustrations available at all — assets/illustrations/ is empty."

    # Look for the keyword anywhere in the filename (unDraw's default
    # filenames look like 'undraw_studying-science_kk9e.svg', so we can't
    # require an exact match against just the keyword)
    match = next((f for f in all_svgs if safe_name.replace("_", "-") in f.lower()), None)
    chosen_file = match or all_svgs[0]  # fall back to any available illustration

    svg_path = os.path.join(ILLUSTRATION_SOURCE_DIR, chosen_file)
    cache_key = chosen_file.replace(".svg", "")
    cached_path = os.path.join(ILLUSTRATION_CACHE_DIR, f"{cache_key}.png")
    if os.path.exists(cached_path):
        return cached_path

    drawing = svg2rlg(svg_path)
    scale_factor = TARGET_SIZE / max(drawing.width, drawing.height)
    drawing.width *= scale_factor
    drawing.height *= scale_factor
    drawing.scale(scale_factor, scale_factor)

    renderPM.drawToFile(drawing, cached_path, fmt="PNG")
    _make_background_transparent(cached_path)

    return cached_path