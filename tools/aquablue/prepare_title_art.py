#!/usr/bin/env python3
"""Prepare AquaBlue's authentic title logo and full-screen custom artwork for GBA."""
from pathlib import Path
import struct
from PIL import Image, ImageDraw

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
bg = image.resize((240,160), Image.Resampling.LANCZOS)

# Extract the authentic Pokémon wordmark from the original FireRed title sheet.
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

# Reuse the actual AquaBlue lettering and VERSION line from the user's art,
# rather than substituting a generic system font.
def remove_connected_sky(crop, sky):
    crop = crop.convert("RGBA")
    p = crop.load()
    w, h = crop.size
    seen = bytearray(w*h)
    queue = []
    def is_sky(x, y):
        r,g,b,a = p[x,y]
        return (r > 175 and g > 135 and b < 135
                and abs(r-sky[0]) < 95 and abs(g-sky[1]) < 95
                and abs(b-sky[2]) < 95)
    for x in range(w):
        queue.extend((x, (h-1)*w+x))
    for y in range(h):
        queue.extend((y*w, y*w+w-1))
    head = 0
    while head < len(queue):
        k = queue[head]; head += 1
        if seen[k]:
            continue
        seen[k] = 1
        x, y = k % w, k // w
        if not is_sky(x,y):
            continue
        p[x,y] = (0,0,0,0)
        if x: queue.append(k-1)
        if x+1<w: queue.append(k+1)
        if y: queue.append(k-w)
        if y+1<h: queue.append(k+w)
    return crop

sky = bg.getpixel((5,20))
main_title = remove_connected_sky(bg.crop((12,12,190,60)), sky)
version = remove_connected_sky(bg.crop((54,60,151,86)), sky)
if main_title.getbbox(): main_title = main_title.crop(main_title.getbbox())
if version.getbbox(): version = version.crop(version.getbbox())
wordmark = wordmark.resize((160,23), Image.Resampling.LANCZOS)
main_title = main_title.resize((154,27), Image.Resampling.LANCZOS)
version.thumbnail((92,10), Image.Resampling.LANCZOS)
logo = Image.new("RGBA", (256,64), (0,0,0,0))
logo.alpha_composite(wordmark, ((256-wordmark.width)//2, 0))
logo.alpha_composite(main_title, (4, 23))
logo.alpha_composite(version, (40, 51))

# Clear the artwork's original title lettering from the background so the
# layered logo is not duplicated. Preserve the small left cloud and Blastoise.
left_cloud = bg.crop((4,67,45,89))
center_cloud = bg.crop((48,88,80,99))
mid_cloud = bg.crop((130,87,161,103))
top_cloud = bg.crop((207,26,239,46))
draw_bg = ImageDraw.Draw(bg)
draw_bg.rectangle((0,0,239,58), fill=sky)
draw_bg.rectangle((0,58,154,89), fill=sky)
bg.paste(top_cloud, (207,26))
bg.paste(left_cloud, (4,67))
bg.paste(center_cloud, (48,88))
bg.paste(mid_cloud, (130,87))
bg.save(BG_PREVIEW)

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
