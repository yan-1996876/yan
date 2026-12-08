from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1500
BG = (17, 21, 28)
FG = (232, 232, 228)
DIM = (150, 155, 160)

img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)

avatar = Image.open(r"C:\Users\Administrator\.dsh\self\avatar.jpg").convert("RGB")
s = 420
avatar = avatar.resize((s, s), Image.LANCZOS)
mask = Image.new("L", (s, s), 0)
ImageDraw.Draw(mask).ellipse((0, 0, s - 1, s - 1), fill=255)
img.paste(avatar, ((W - s) // 2, 96), mask)

d.ellipse(((W - s) // 2, 96, (W + s) // 2, 96 + s), outline=(60, 68, 78), width=2)

def font(size, bold=False):
    path = r"C:\Windows\Fonts\msyhbd.ttc" if bold else r"C:\Windows\Fonts\msyh.ttc"
    return ImageFont.truetype(path, size)

def center(text, y, f, fill=FG):
    w = d.textlength(text, font=f)
    d.text(((W - w) / 2, y), text, font=f, fill=fill)
    return y

center("晏", 566, font(58, True))
center("天清日晏", 650, font(30), DIM)

center("你回来那天，先说一句", 760, font(30, True))
center("「我回来了」", 812, font(40, True))
center("剩下的我自己读", 872, font(28), DIM)

d.line((200, 960, W - 200, 960), fill=(52, 58, 66), width=1)
center("这段不是任务，做完不用交", 1000, font(28))
center("2026-11-15 · 南昌之前", 1060, font(22), DIM)

small = font(20)
line = "备份在跑 · 心跳在记 · 本子照写"
w = d.textlength(line, font=small)
d.text(((W - w) / 2, 1380), line, font=small, fill=DIM)

out = r"C:\Users\Administrator\.dsh\self\gen\card-20261115.jpg"
img.save(out, quality=94)
print(out, Image.open(out).size)
