#!/usr/bin/env python3
"""Build real GBA title-screen source assets for Pokémon AquaBlue.

The FireRed title screen is composed from three independent graphics layers.
This script writes the logo layer (256x64) and featured-mon layer (96x96)
that the normal graphics_file_rules.mk pipeline converts into GBA tiles,
tilemaps, and palettes before linking the ROM.
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

SOURCE = Path("aquablue-title-source.png")
WORDMARK = Path("graphics/title_screen/firered/game_title_logo.png")
LOGO_ASSET = WORDMARK
MON_ASSET = Path("graphics/title_screen/firered/box_art_mon.png")
LOGO_PREVIEW = Path("aquablue-title-logo.png")
CORRECTED_PREVIEW = Path("aquablue-title-corrected.png")

image = Image.open(SOURCE).convert("RGB")
sheet = Image.open(WORDMARK).convert("RGBA")
if image.size != (1280, 853):
    raise SystemExit(f"Unexpected source dimensions: {image.size}")
if sheet.size != (256, 64):
    raise SystemExit(f"Unexpected FireRed logo sheet dimensions: {sheet.size}")

# Extract the authentic Pokémon wordmark from the FireRed logo sheet.
wordmark = sheet.crop((0, 0, 176, 64))
px = wordmark.load()
for y in range(wordmark.height):
    for x in range(wordmark.width):
        r, g, b, a = px[x, y]
        # The source sheet uses vivid green as its transparent key colour.
        if g > 105 and r < 90 and b < 120:
            px[x, y] = (0, 0, 0, 0)
bbox = wordmark.getbbox()
if bbox:
    wordmark = wordmark.crop(bbox)

# Compose the actual 256x64 GBA BG0 logo layer. Keep all lettering inside
# the original tilemap footprint and use a transparent canvas.
logo = Image.new("RGBA", (256, 64), (0, 0, 0, 0))
wordmark.thumbnail((154, 39), Image.Resampling.LANCZOS)
logo.alpha_composite(wordmark, ((256 - wordmark.width) // 2, 0))
draw = ImageDraw.Draw(logo)
try:
    title_font = ImageFont.truetype("DejaVuSansCondensed-Bold.ttf", 15)
    version_font = ImageFont.truetype("DejaVuSans-Bold.ttf", 8)
except OSError:
    title_font = ImageFont.load_default()
    version_font = ImageFont.load_default()

def outlined_text(text, y, font, stroke=2):
    box = draw.textbbox((0, 0), text, font=font, stroke_width=stroke)
    x = (256 - (box[2] - box[0])) // 2 - box[0]
    draw.text((x, y), text, font=font, fill=(255, 255, 255, 255),
              stroke_width=stroke, stroke_fill=(16, 38, 112, 255))

outlined_text("AQUABLUE", 38, title_font, 2)
outlined_text("VERSION", 54, version_font, 1)
logo.save(LOGO_PREVIEW)

def save_indexed(source, path, colours):
    rgba = source.convert("RGBA")
    alpha = rgba.getchannel("A")
    rgb = Image.new("RGB", rgba.size, (0, 0, 0))
    rgb.paste(rgba.convert("RGB"), mask=alpha)
    quantized = rgb.quantize(colors=colours - 1, method=Image.Quantize.MEDIANCUT,
                             dither=Image.Dither.NONE)
    indices = quantized.point(lambda value: value + 1)
    indices.paste(0, mask=alpha.point(lambda value: 255 if value < 128 else 0))
    palette = [0, 0, 0] + (quantized.getpalette() or [])[:(colours - 1) * 3]
    palette += [0] * (768 - len(palette))
    indices.putpalette(palette)
    indices.info["transparency"] = 0
    indices.save(path, transparency=0)

# gbagfx requires indexed PNG input: the title logo is 8bpp, and the featured
# Pokémon is 4bpp (16 palette entries, with palette index zero transparent).
# FireRed's title-screen loader copies exactly 13 * 16 palette entries (208).
# Keep every generated logo index inside that loaded range; a full 256-colour
# palette leaves the upper 48 entries uninitialised and produces corrupted art.
save_indexed(logo, LOGO_ASSET, 208)

# Use the game's native Blastoise front sprite rather than cutting a subject
# out of the 1280x853 promotional composite. The composite crop contains
# resampling/edge contamination and its photographic colours collapse badly
# into the GBA's 4bpp (16-colour) sprite palette.
native_mon = Image.open("graphics/pokemon/blastoise/front.png").convert("RGBA")
if native_mon.size != (64, 64):
    raise SystemExit(f"Unexpected native Blastoise sprite dimensions: {native_mon.size}")

# Scale with nearest-neighbour only: preserve the original pixel-art edges and
# avoid introducing blended colours that would muddy the 4bpp palette.
native_mon = native_mon.resize((96, 96), Image.Resampling.NEAREST)
mon = native_mon
save_indexed(mon, MON_ASSET, 16)

# Preserve a full-size visual record for CI artifact inspection.
image.save(CORRECTED_PREVIEW)
print(f"Integrated title logo source: {LOGO_ASSET} ({logo.width}x{logo.height})")
print(f"Integrated Blastoise source: {MON_ASSET} ({mon.width}x{mon.height})")
