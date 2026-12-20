"""Genera docs/icono-app.png (1024x1024, sin esquinas redondeadas) para el formulario de TikTok."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

S = 1024
img = Image.new("RGB", (S, S), "#000000")
d = ImageDraw.Draw(img)
red, white = "#FF2D3F", "#FFFFFF"
font_paths = ["C:/Windows/Fonts/seguibl.ttf", "C:/Windows/Fonts/arialbd.ttf"]
font = next((p for p in font_paths if Path(p).exists()), None)
big = ImageFont.truetype(font, 520) if font else ImageFont.load_default()
small = ImageFont.truetype(font, 92) if font else ImageFont.load_default()

d.rounded_rectangle((250, 170, 310, 510), radius=10, fill=red)          # barra roja de la marca
d.text((350, 340), "C", font=big, fill=white, anchor="lm")
d.text((S // 2, 650), "LIVE ANALYTICS", font=small, fill=white, anchor="mm")
for i, h in enumerate([40, 80, 60, 110, 90, 150]):                    # mini grafico de barras
    x = 300 + i * 75
    d.rectangle((x, 900 - h, x + 45, 900), fill=red if i == 5 else "#7A1620")
out = Path(__file__).resolve().parent.parent / "docs" / "icono-app.png"
img.save(out)
print(out)
