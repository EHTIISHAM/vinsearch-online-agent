"""Draws the app icon (vin_agent/assets/app.ico): a blue tile with "VIN" and a small "AI".

Each size is drawn on its own so the letters stay sharp; the smallest sizes show only "V".
Run it again only to change the icon:  .venv\\Scripts\\python.exe packaging\\make_icon.py
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / "vin_agent" / "assets" / "app.ico"
FONT = Path(r"C:\Windows\Fonts\segoeuib.ttf")
TOP, BOTTOM = (26, 115, 232), (19, 84, 178)
SIZES = (256, 128, 64, 48, 32, 24, 16)


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT), size)


def tile(size: int) -> Image.Image:
    scale = 4  # draw large, then shrink: smooth edges
    big = size * scale
    gradient = Image.new("RGB", (1, big))
    for y in range(big):
        t = y / (big - 1)
        gradient.putpixel((0, y), tuple(round(a + (b - a) * t) for a, b in zip(TOP, BOTTOM)))
    gradient = gradient.resize((big, big))
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, big - 1, big - 1), radius=big * 0.22, fill=255)
    image = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    image.paste(gradient, (0, 0), mask)
    draw = ImageDraw.Draw(image)
    white = (255, 255, 255, 255)
    if size >= 32:
        draw.text((big / 2, big * 0.43), "VIN", font=font(int(big * 0.40)), fill=white, anchor="mm")
        draw.rounded_rectangle((big * 0.30, big * 0.66, big * 0.70, big * 0.86), radius=big * 0.05,
                               fill=(255, 255, 255, 235))
        draw.text((big / 2, big * 0.765), "AI", font=font(int(big * 0.17)), fill=BOTTOM, anchor="mm")
    else:
        draw.text((big / 2, big * 0.53), "V", font=font(int(big * 0.78)), fill=white, anchor="mm")
    return image.resize((size, size), Image.Resampling.LANCZOS)


def main() -> None:
    images = [tile(s) for s in SIZES]
    images[0].save(OUT, format="ICO", sizes=[(s, s) for s in SIZES], append_images=images[1:])
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
