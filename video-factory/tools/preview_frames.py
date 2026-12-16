#!/usr/bin/env python3
"""Dibuja algunos cuadros de un guion como imágenes, sin crear el video (para revisar el diseño rápido).
Uso: python3 tools/preview_frames.py scripts/es/x.json salida.png [--theme dark]"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render
from PIL import Image, ImageDraw

def main(path, out, theme=None):
    script = json.load(open(path, encoding="utf-8"))
    render.set_theme(theme or script.get("theme", "light"))
    scenes, caps, total, _ = render.build(script)
    times = []
    for sc in scenes:
        if sc.type == "quiz":
            times += [sc.start + sc.t_count + 1.2, sc.start + sc.t_reveal + 1.0]
        else:
            times.append(sc.start + sc.dur * 0.8)
    bg, seg = render.make_base(script, scenes)
    frames = []
    for t in times:
        f = render.draw_frame(bg, seg, scenes, caps, t)
        frames.append(f.convert("RGB").resize((360, 640)))
    cols = 4
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 366, rows * 646), "white")
    for i, f in enumerate(frames):
        sheet.paste(f, ((i % cols) * 366, (i // cols) * 646))
    sheet.save(out)
    print(out, f"{total:.1f}s")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
