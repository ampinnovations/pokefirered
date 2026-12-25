#!/usr/bin/env python3
"""Prepare AquaBlue title artwork using the authentic Pokémon wordmark asset."""
from pathlib import Path
from PIL import Image

SOURCE = Path("aquablue-title-source.png")
WORDMARK = Path("graphics/title_screen/firered/game_title_logo.png")
OUT = Path("aquablue-title-corrected.png")
LOGO_OUT = Path("aquablue-title-logo.png")
LOGO_4BPP_OUT = Path("aquablue-title-logo-4bpp.png")

image = Image.open(SOURCE).convert("RGBA")
logo_sheet = Image.open(WORDMARK).convert("RGBA")

if image.size != (1280, 853):
    raise SystemExit(f"Unexpected source dimensions: {image.size}")
if logo_sheet.size != (256, 64):
    raise SystemExit(f"Unexpected FireRed logo dimensions: {logo_sheet.size}")

# The official FireRed sheet places the Pokémon wordmark on the left and
# the FIRE RED VERSION lockup on the right. Keep only the Pokémon wordmark.
pokemon_logo = logo_sheet.crop((0, 0, 176, 64))
bbox = pokemon_logo.getbbox()
if bbox:
    pokemon_logo = pokemon_logo.crop(bbox)
pokemon_logo.save(LOGO_OUT)

# Remove the duplicate, oversized AquaBlue lettering from the recovered art.
# The sky is a smooth yellow field; sample clean pixels at both sides and
# interpolate each scanline so the clouds, ocean, Blastoise and frame remain.
pixels = image.load()
left_x, right_x = 24, 1060
for y in range(72, 315):
    left = pixels[left_x, y]
    right = pixels[right_x, y]
    for x in range(72, 1040):
        t = (x - 72) / (1040 - 72)
        pixels[x, y] = tuple(round(left[c] * (1 - t) + right[c] * t) for c in range(4))

# Use nearest-neighbour scaling to retain the original pixel-art edges.
scale = 2.75
logo_size = (round(pokemon_logo.width * scale), round(pokemon_logo.height * scale))
pokemon_logo = pokemon_logo.resize(logo_size, Image.Resampling.NEAREST)
x = (image.width - pokemon_logo.width) // 2 - 10
y = 98
image.alpha_composite(pokemon_logo, (x, y))

# Preserve the source's existing AQUABLUE / VERSION lettering below the logo.
image.convert("RGB").save(OUT, quality=100)
# A 16-colour indexed copy is ready for the GBA 4bpp graphics conversion step.
indexed = pokemon_logo.convert("RGB").quantize(colors=16, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
indexed.save(LOGO_4BPP_OUT, optimize=False)

print(f"Corrected full title artwork: {OUT} ({image.width}x{image.height})")
print(f"Authentic Pokémon wordmark: {LOGO_OUT} ({pokemon_logo.width}x{pokemon_logo.height})")
print(f"16-colour indexed logo prepared: {LOGO_4BPP_OUT}")
