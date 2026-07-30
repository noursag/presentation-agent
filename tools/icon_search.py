import os
import requests
from svglib.svglib import svg2rlg
from reportlab.graphics import renderPM
from PIL import Image

ICON_CACHE_DIR = "assets/icons_cache"
TARGET_SIZE = 256  # pixels — big enough to look sharp on a slide

# Icon sets known to be full-color (not just single-color outlines)
PREFERRED_COLORFUL_SETS = ["flat-color-icons", "logos", "emojione", "twemoji", "noto", "fxemoji"]


def _make_background_transparent(png_path: str):
    """
    Strips near-white background pixels out of the rendered PNG so the icon
    doesn't sit inside an ugly white square when placed on a slide.
    """
    img = Image.open(png_path).convert("RGBA")
    pixels = img.getdata()

    new_pixels = []
    for r, g, b, a in pixels:
        if r > 240 and g > 240 and b > 240:  # near-white pixel
            new_pixels.append((r, g, b, 0))  # make transparent
        else:
            new_pixels.append((r, g, b, a))

    img.putdata(new_pixels)
    img.save(png_path)


def get_icon(keyword: str) -> str:
    """
    Searches Iconify for a colorful icon matching the keyword, downloads it,
    converts it to a sharp, transparent-background PNG, caches it locally,
    and returns the local file path.

    Used by the agent to add real visual icons to slides instead of plain
    bullet-only text, which is one of the main things that makes AI-generated
    presentations look generic.
    """
    os.makedirs(ICON_CACHE_DIR, exist_ok=True)

    safe_name = keyword.strip().lower().replace(" ", "_")
    cached_path = os.path.join(ICON_CACHE_DIR, f"{safe_name}.png")

    # Reuse a previously downloaded icon instead of hitting the API again
    if os.path.exists(cached_path):
        return cached_path

    # 1. Search Iconify — ask for several results so we can pick a colorful one
    search_url = f"https://api.iconify.design/search?query={keyword}&limit=15"
    search_response = requests.get(search_url, timeout=10)
    search_response.raise_for_status()
    results = search_response.json()

    icons = results.get("icons", [])
    if not icons:
        return "No icon found for that keyword."

    # 2. Order candidates: prefer colorful sets first, then everything else
    colorful = [i for i in icons if i.split(":")[0] in PREFERRED_COLORFUL_SETS]
    others = [i for i in icons if i not in colorful]
    ordered_candidates = colorful + others

    last_error = None
    for icon_id in ordered_candidates:
        try:
            prefix, name = icon_id.split(":")

            # Download the SVG
            svg_url = f"https://api.iconify.design/{prefix}/{name}.svg"
            svg_response = requests.get(svg_url, timeout=10)
            svg_response.raise_for_status()

            svg_path = os.path.join(ICON_CACHE_DIR, f"{safe_name}.svg")
            with open(svg_path, "wb") as f:
                f.write(svg_response.content)

            # Convert SVG -> PNG, upscaled to TARGET_SIZE so it's crisp
            drawing = svg2rlg(svg_path)
            scale_factor = TARGET_SIZE / max(drawing.width, drawing.height)
            drawing.width *= scale_factor
            drawing.height *= scale_factor
            drawing.scale(scale_factor, scale_factor)

            renderPM.drawToFile(drawing, cached_path, fmt="PNG")

            # Strip the white background so the icon blends into the slide
            _make_background_transparent(cached_path)

            return cached_path

        except Exception as e:
            # Some icons use SVG features (like certain clip paths) that
            # svglib can't render and crashes on. Instead of letting one
            # bad icon crash the whole agent run, skip it and try the
            # next candidate from the search results.
            last_error = e
            continue

    return f"Could not render any icon for '{keyword}' (all candidates failed: {last_error})"