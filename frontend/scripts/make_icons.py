"""Render the BB Helpdesk app icons (PNG) with Pillow.  Run: npm run icons

Mark: brand-blue tile with a white speech bubble carrying "BB" (Poppins Black, SIL OFL,
see fonts/OFL-Poppins.txt). Drawn at 4x and downsampled so edges stay crisp.
Maskable icons keep the bubble inside the central 60% safe zone.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "public" / "icons"
FONT = HERE / "fonts" / "Poppins-Black.ttf"
TOP, BOTTOM = (59, 123, 246), (29, 79, 216)  # brand-500 -> brand-700
INK = (29, 79, 216)
SS = 4


def gradient(size):
	col = Image.new("RGB", (1, size))
	for y in range(size):
		t = y / max(size - 1, 1)
		col.putpixel((0, y), tuple(round(a + (b - a) * t) for a, b in zip(TOP, BOTTOM)))
	return col.resize((size, size))


def icon(size, maskable=False, rounded=True, text=True):
	S = size * SS
	tile = gradient(S).convert("RGBA")
	if rounded and not maskable:
		mask = Image.new("L", (S, S), 0)
		ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=S * 0.225, fill=255)
		tile.putalpha(mask)
	d = ImageDraw.Draw(tile)

	box = S * (0.56 if maskable else 0.70)  # bubble width
	bw, bh = box, box * 0.74
	x0 = (S - bw) / 2
	y0 = (S - bh) / 2 - box * 0.06
	d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=bh * 0.30, fill=(255, 255, 255))
	# tail, bottom-left
	tx = x0 + bw * 0.24
	d.polygon(
		[(tx, y0 + bh - 2), (tx + bw * 0.20, y0 + bh - 2), (tx - bw * 0.02, y0 + bh + bh * 0.26)],
		fill=(255, 255, 255),
	)
	if text:
		font = ImageFont.truetype(str(FONT), round(bh * 0.52))
		cap = -font.getbbox("B", anchor="ls")[1]
		d.text((S / 2, y0 + (bh + cap) / 2), "BB", font=font, fill=INK, anchor="ms")
	return tile.resize((size, size), Image.LANCZOS)


def save(img, name, flatten=False):
	OUT.mkdir(parents=True, exist_ok=True)
	if flatten:  # iOS fills transparency with black; give it the tile colour instead
		bg = Image.new("RGB", img.size, BOTTOM)
		bg.paste(img, mask=img.split()[-1])
		img = bg
	img.save(OUT / name, optimize=True)
	print("icon:", name)


save(icon(32, text=False), "favicon-32.png")
save(icon(192), "icon-192.png")
save(icon(512), "icon-512.png")
save(icon(512, maskable=True), "maskable-512.png")
save(icon(180, rounded=False), "apple-touch-icon.png", flatten=True)
save(icon(96), "shortcut-96.png")
