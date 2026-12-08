#!/usr/bin/env python
"""OCR：把图片里的字读出来。

用法：
    py.cmd ocr.py <图片路径> [--json] [--scale 3] [--crop x1,y1,x2,y2]

引擎：RapidOCR（PaddleOCR 模型转 ONNX，离线、CPU）。
输出每行：置信度 <TAB> 文本；--json 给带坐标的完整结构。

实测基线（2026-12-06）：
    干净印刷体（900x420，四行中文+数字+英文）→ 4/4 全对，置信 0.99+
    B 站彩色描边验证码 → 最多 3/4（砂煲鱼头 → 砂煲丽头），放大二值化也治不好
结论：日常截图/文档够用；彩色字叠风景这类别指望，也不必去破它（那是绕风控）。
"""
import sys
import json
from pathlib import Path


def ocr_rapid(path: Path, scale: float = 1.0, crop=None):
    from PIL import Image
    from rapidocr_onnxruntime import RapidOCR

    img_path = str(path)
    if scale != 1.0 or crop:
        im = Image.open(path)
        if crop:
            im = im.crop(crop)
        if scale != 1.0:
            im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
        tmp = path.with_name(path.stem + "_prep.png")
        im.save(tmp)
        img_path = str(tmp)

    engine = RapidOCR()
    result, _ = engine(img_path)
    if not result:
        return []
    out = []
    for item in result:
        box, text, score = item[0], item[1], item[2]
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        out.append({
            "text": text,
            "score": round(float(score), 4),
            "x": int(sum(xs) / len(xs) / scale + (crop[0] if crop else 0)),
            "y": int(sum(ys) / len(ys) / scale + (crop[1] if crop else 0)),
        })
    return out


def main():
    argv = sys.argv[1:]
    args = [a for a in argv if not a.startswith("--")]
    if not args:
        print("用法: ocr.py <图片路径> [--json] [--scale 3] [--crop x1,y1,x2,y2]", file=sys.stderr)
        return 2

    scale = 1.0
    crop = None
    for i, a in enumerate(argv):
        if a == "--scale" and i + 1 < len(argv):
            scale = float(argv[i + 1])
        if a == "--crop" and i + 1 < len(argv):
            crop = tuple(int(v) for v in argv[i + 1].split(","))

    path = Path(args[0])
    if not path.exists():
        print(f"文件不存在: {path}", file=sys.stderr)
        return 2

    items = ocr_rapid(path, scale, crop)
    if "--json" in argv:
        print(json.dumps({"file": str(path), "items": items}, ensure_ascii=False, indent=2))
    else:
        for it in items:
            print(f"{it['score']:.3f}\t{it['text']}")
    if not items:
        print("(没读出任何字)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
