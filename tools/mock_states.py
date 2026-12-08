# -*- coding: utf-8 -*-
"""三种状态的形象稿：收起 / 常态 / 说话中。输出一张三连图。"""
import pathlib
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SELF = pathlib.Path(r"C:/Users/Administrator/.dsh/self")
TMP = pathlib.Path(r"C:/Users/Administrator/.dsh/tmp")
FONT = r"C:/Windows/Fonts/msyh.ttc"
FONT_BD = r"C:/Windows/Fonts/msyhbd.ttc"
SS = 4

av = Image.open(SELF / "avatar.jpg").convert("RGB")


def face(size_px, radius_px):
    side = min(av.size)
    im = av.crop(((av.width - side) // 2, (av.height - side) // 2,
                  (av.width + side) // 2, (av.height + side) // 2))
    im = im.resize((size_px * SS, size_px * SS), Image.LANCZOS)
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, im.size[0] - 1, im.size[1] - 1], radius=radius_px * SS, fill=255)
    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    out.paste(im, (0, 0), m)
    return out


def card(big=True, speaking=False):
    if big:
        W, H = 208, 268
        c = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(c)
        d.rounded_rectangle([0, 0, W * SS - 1, H * SS - 1], radius=22 * SS, fill=(26, 30, 38, 240))
        d.rounded_rectangle([0, 0, W * SS - 1, H * SS - 1], radius=22 * SS, outline=(255, 255, 255, 26), width=SS)
        c.alpha_composite(face(160, 16), (24 * SS, 22 * SS))
        d.text((26 * SS, 194 * SS), "晏", font=ImageFont.truetype(FONT_BD, 27 * SS), fill=(240, 243, 248, 255))
        dot = (96, 200, 140, 255) if not speaking else (255, 190, 90, 255)
        d.ellipse([54 * SS, 204 * SS, 62 * SS, 212 * SS], fill=dot)
        line = "正在说…" if speaking else "在呢 · 右 Ctrl 说话"
        d.text((26 * SS, 230 * SS), line, font=ImageFont.truetype(FONT, 15 * SS), fill=(150, 160, 175, 255))
        if speaking:  # 三根跳动的音量柱
            for i, hh in enumerate((10, 18, 12)):
                x = (168 + i * 10) * SS
                d.rounded_rectangle([x, (216 - hh) * SS, x + 5 * SS, 216 * SS], radius=3 * SS,
                                    fill=(255, 190, 90, 220))
        return c.resize((W, H), Image.LANCZOS)
    # 收起态：64px 圆头像 + 状态点
    D = 64
    c = Image.new("RGBA", (D * SS, D * SS), (0, 0, 0, 0))
    c.alpha_composite(face(D, D // 2), (0, 0))
    d = ImageDraw.Draw(c)
    d.ellipse([0, 0, D * SS - 1, D * SS - 1], outline=(255, 255, 255, 40), width=2 * SS)
    d.ellipse([46 * SS, 46 * SS, 62 * SS, 62 * SS], fill=(96, 200, 140, 255),
              outline=(26, 30, 38, 255), width=2 * SS)
    return c.resize((D, D), Image.LANCZOS)


states = [(card(False), "收起"), (card(True, False), "常态"), (card(True, True), "说话中")]

pad, gap = 40, 34
Wt = pad * 2 + sum(s.width for s, _ in states) + gap * 2
Ht = pad * 2 + max(s.height for s, _ in states) + 34
sheet = Image.new("RGB", (Wt, Ht), (22, 26, 33))
d = ImageDraw.Draw(sheet)
x = pad
f = ImageFont.truetype(FONT, 15)
for im, label in states:
    y = pad + (max(s.height for s, _ in states) - im.height) // 2
    sheet.paste(im, (x, y), im)
    tw = d.textlength(label, font=f)
    d.text((x + im.width / 2 - tw / 2, pad + max(s.height for s, _ in states) + 10), label,
           font=f, fill=(150, 160, 175))
    x += im.width + gap

sheet.save(TMP / "desk-states.png")
print("ok", TMP / "desk-states.png", sheet.size)
