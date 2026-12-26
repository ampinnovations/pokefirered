#!/usr/bin/env python3
"""Prepare AquaBlue's authentic title logo and full-screen custom artwork for GBA."""
from pathlib import Path
import struct
from PIL import Image, ImageDraw, ImageFont

SOURCE = Path("aquablue-title-source.png")
WORDMARK = Path("graphics/title_screen/firered/game_title_logo.png")
LOGO_ASSET = WORDMARK
BG_TILES_PNG = Path("graphics/title_screen/firered/aquablue_bg.png")
BG_MAP = Path("graphics/title_screen/firered/aquablue_bg.bin")
BG_PREVIEW = Path("aquablue-title-corrected.png")
LOGO_PREVIEW = Path("aquablue-title-logo.png")

image = Image.open(SOURCE).convert("RGB")
sheet = Image.open(WORDMARK).convert("RGBA")
if image.size != (1280, 853):
    raise SystemExit(f"Unexpected source dimensions: {image.size}")
if sheet.size != (256, 64):
    raise SystemExit(f"Unexpected logo sheet dimensions: {sheet.size}")

# Keep the official Pokémon wordmark from the original FireRed title asset.
wordmark = sheet.crop((0, 0, 176, 64))
pix = wordmark.load()
for y in range(wordmark.height):
    for x in range(wordmark.width):
        r, g, b, a = pix[x, y]
        if g > 105 and r < 90 and b < 120:
            pix[x, y] = (0, 0, 0, 0)
bbox = wordmark.getbbox()
if bbox:
    wordmark = wordmark.crop(bbox)
logo = Image.new("RGBA", (256, 64), (0, 0, 0, 0))
wordmark.thumbnail((190, 40), Image.Resampling.LANCZOS)
logo.alpha_composite(wordmark, ((256-wordmark.width)//2, 0))
draw = ImageDraw.Draw(logo)
try:
    title_font = ImageFont.truetype("DejaVuSansCondensed-Bold.ttf", 15)
    version_font = ImageFont.truetype("DejaVuSans-Bold.ttf", 8)
except OSError:
    title_font = ImageFont.load_default()
    version_font = ImageFont.load_default()
def outlined(text, y, font, stroke):
    b = draw.textbbox((0,0), text, font=font, stroke_width=stroke)
    x = (256-(b[2]-b[0]))//2-b[0]
    draw.text((x,y), text, font=font, fill="white", stroke_width=stroke,
              stroke_fill=(16,38,112,255))
outlined("AQUABLUE", 39, title_font, 2)
outlined("VERSION", 54, version_font, 1)
def save_indexed(src, path, colours):
    rgba=src.convert("RGBA"); alpha=rgba.getchannel("A")
    rgb=Image.new("RGB",src.size,(0,0,0)); rgb.paste(rgba.convert("RGB"),mask=alpha)
    q=rgb.quantize(colors=colours-1,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
    idx=q.point(lambda v:v+1); idx.paste(0,mask=alpha.point(lambda v:255 if v<128 else 0))
    pal=[0,0,0]+(q.getpalette() or [])[:(colours-1)*3]; pal += [0]*(768-len(pal))
    idx.putpalette(pal); idx.info["transparency"]=0; idx.save(path,transparency=0)
save_indexed(logo,LOGO_ASSET,208)
logo.save(LOGO_PREVIEW)

# The custom artwork itself supplies both the yellow sky/ocean and the
# illustrated Blastoise foreground. It is rendered as one native GBA BG.
bg=image.resize((240,160),Image.Resampling.LANCZOS)
bg.save(BG_PREVIEW)
chosen=None
for ncol in range(16,5,-1):
    q=bg.quantize(colors=ncol,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
    ids=list(q.getdata()); tiles=[]; lookup={}; entries=[]
    for ty in range(20):
        for tx in range(30):
            tile=tuple(ids[(ty*8+y)*240+tx*8+x] for y in range(8) for x in range(8))
            ti=lookup.get(tile)
            if ti is None:
                ti=len(tiles); lookup[tile]=ti; tiles.append(tile)
            entries.append(ti)
    if len(tiles)<=512:
        chosen=(q,tiles,entries,ncol); break
if chosen is None:
    raise SystemExit("AquaBlue background exceeds the 512-tile BG2 VRAM budget after quantization.")
q,tiles,entries,ncol=chosen
# gbagfx consumes an indexed PNG and emits the .4bpp tiles and .gbapal
# palette during the normal build. Store the deduplicated 8x8 tile atlas in
# row-major order so the custom map's tile indices match the generated data.
atlas=Image.new("P",(16*8,32*8),0)
atlas.putpalette(q.getpalette() or [0]*768)
for ti,tile in enumerate(tiles):
    tile_img=Image.new("P",(8,8),0)
    tile_img.putpalette(q.getpalette() or [0]*768)
    tile_img.putdata(tile)
    atlas.paste(tile_img,((ti%16)*8,(ti//16)*8))
atlas.save(BG_TILES_PNG)
# 32x32 text screen: 30x20 visible, remaining cells point to tile zero.
tilemap=bytearray(32*32*2)
for y in range(20):
    for x in range(30):
        struct.pack_into("<H",tilemap,(y*32+x)*2,entries[y*30+x] | (15 << 12))
BG_MAP.write_bytes(tilemap)
assert len(tiles)<=512 and atlas.size==(128,256)
assert len(tilemap)==2048
print(f"Logo: official Pokémon wordmark + AquaBlue/Version, 256x64")
print(f"Custom full-screen Blastoise/yellow-sky/ocean BG: 240x160, {ncol} colours, {len(tiles)} unique tiles, {len(tiles)*32} bytes")
