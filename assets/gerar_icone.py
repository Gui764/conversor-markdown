"""Gera assets/icone.ico e assets/icone.png (rode de novo se mudar o desenho)."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PASTA = Path(__file__).parent
T = 512
img = Image.new("RGBA", (T, T), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle((16, 16, T - 16, T - 16), radius=110, fill=(37, 99, 235, 255))
fonte = ImageFont.truetype("segoeuib.ttf", 230)
d.text((T * 0.40, T * 0.52), "M", font=fonte, fill="white", anchor="mm")
# seta para baixo
x, y0, y1 = T * 0.74, T * 0.30, T * 0.70
d.rectangle((x - 22, y0, x + 22, y1 - 40), fill="white")
d.polygon([(x - 70, y1 - 70), (x + 70, y1 - 70), (x, y1 + 10)], fill="white")
img.save(PASTA / "icone.png")
img.save(PASTA / "icone.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("ok")
