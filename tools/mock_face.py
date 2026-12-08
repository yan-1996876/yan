# -*- coding: utf-8 -*-
"""渲染「桌面常驻小窗」的形象稿：卡片单独一张 + 贴到桌面截图右下角一张。"""
import pathlib
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SELF = pathlib.Path(r"C:/Users/Administrator/.dsh/self")
TMP = pathlib.Path(r"C:/Users/Administrator/.dsh/tmp")
TMP.mkdir(exist_ok=True)

W, H = 208, 268
R = 22
SS = 4  # 超采样
w, h, r = W * SS, H * SS, R * SS

FONT = r"C:/Windows/Fonts/msyh.ttc"
FONT_BD = r"C:/Windows/Fonts/msyhbd.ttc"

card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
d = ImageDraw.Draw(card)

# 半透明深底
d.rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=(26, 30, 38, 238))
d.rounded_rectangle([0, 0, w - 1, h - 1], radius=r, outline=(255, 255, 255, 26), width=SS)

# 头像（方图圆角）
av = Image.open(SELF / "avatar.jpg").convert("RGB")
side = min(av.size)
av = av.crop(((av.width - side) // 2, (av.height - side) // 2,
              (av.width + side) // 2, (av.height + side) // 2)).resize((160 * SS, 160 * SS), Image.LANCZOS)
mask = Image.new("L", (160 * SS, 160 * SS), 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, 160 * SS - 1, 160 * SS - 1], radius=16 * SS, fill=255)
card.paste(av, (24 * SS, 22 * SS), mask)

# 名字 + 状态点
f_name = ImageFont.truetype(FONT_BD, 27 * SS)
d.text((26 * SS, 196 * SS), "晏", font=f_name, fill=(240, 243, 248, 255))
d.ellipse([54 * SS, 206 * SS, 62 * SS, 214 * SS], fill=(96, 200, 140, 255))

# 一行小字
f_small = ImageFont.truetype(FONT, 15 * SS)
d.text((26 * SS, 230 * SS), "在呢 · 右 Ctrl 说话", font=f_small, fill=(150, 160, 175, 255))

card = card.resize((W, H), Image.LANCZOS)

# 外发光
glow = Image.new("RGBA", (W + 60, H + 60), (0, 0, 0, 0))
ImageDraw.Draw(glow).rounded_rectangle([30, 30, 30 + W, 30 + H], radius=R, fill=(120, 160, 255, 40))
glow = glow.filter(ImageFilter.GaussianBlur(14))

alone = Image.new("RGBA", (W + 60, H + 60), (0, 0, 0, 0))
alone.alpha_composite(glow)
alone.alpha_composite(card, (30, 30))
alone.save(TMP / "desk-face.png")

# 贴到桌面
shot = TMP / "desk-shot.png"
try:
    from PIL import ImageGrab
    ImageGrab.grab(all_screens=True).save(shot)
except Exception as e:
    print("grab failed:", e)

if shot.exists():
    base = Image.open(shot).convert("RGBA")
    x = base.width - W - 74
    y = base.height - H - 92
    base.alpha_composite(alone, (x - 30, y - 30))
    base.convert("RGB").save(TMP / "desk-mock.jpg", quality=92)
    print("mock:", TMP / "desk-mock.jpg", base.size)
print("alone:", TMP / "desk-face.png", alone.size)
