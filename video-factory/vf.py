#!/usr/bin/env python3
"""Fábrica de videos de Market Lab: de lección a video de TikTok, en español y en inglés.

Comandos:
  python3 vf.py extraer                      saca las 107 lecciones del sitio a data/lessons.json
  python3 vf.py siguiente --cuantos 3        escribe y crea los videos de las 3 lecciones que siguen
  python3 vf.py guion m30a --idioma es       solo escribe el guion de una lección
  python3 vf.py video scripts/es/m30a-leccion.json   solo crea el video de un guion
  python3 vf.py estado                       qué lecciones ya tienen video
"""
import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "tools"))
PROGRESS = os.path.join(ROOT, "data", "progress.json")
FORMATS = ["leccion", "quiz", "mito"]


def load_progress():
    if os.path.exists(PROGRESS):
        return json.load(open(PROGRESS, encoding="utf-8"))
    return {"es": {}, "en": {}}


def save_progress(p):
    with open(PROGRESS, "w", encoding="utf-8") as f:
        json.dump(p, f, ensure_ascii=False, indent=1)


def lessons():
    return json.load(open(os.path.join(ROOT, "data", "lessons.json"), encoding="utf-8"))["lessons"]


def cmd_extract(a):
    subprocess.run(["node", os.path.join(ROOT, "tools", "extract_lessons.js"), a.sitio,
                    os.path.join(ROOT, "data", "lessons.json")], check=True)


def cmd_next(a):
    import render
    import write_script
    prog = load_progress()
    langs = a.idioma.split(",")
    done = 0
    for i, les in enumerate(lessons()):
        if done >= a.cuantos:
            break
        todo = [lg for lg in langs if les["id"] not in prog.get(lg, {})]
        if not todo:
            continue
        fmt = FORMATS[i % len(FORMATS)]          # se van turnando los formatos
        for lg in todo:
            path = write_script.write(les["id"], lg, fmt, a.modelo, a.esfuerzo)
            mp4, secs = render.render(path, theme=a.tema)
            prog.setdefault(lg, {})[les["id"]] = {"format": fmt, "video": os.path.relpath(mp4, ROOT), "seconds": round(secs, 1)}
            save_progress(prog)
        done += 1
    print(f"\n{done} lección(es) lista(s). Revisa cada video y su .txt en out/ antes de publicarlo.")


def cmd_script(a):
    import write_script
    write_script.write(a.leccion, a.idioma, a.formato, a.modelo, a.esfuerzo)


def cmd_video(a):
    import render
    for s in a.guiones:
        render.render(s, preview=a.rapido, theme=a.tema)


def cmd_status(a):
    prog = load_progress()
    ls = lessons()
    for lg in ("es", "en"):
        n = len(prog.get(lg, {}))
        print(f"{lg}: {n} de {len(ls)} lecciones con video")
    nxt = [l["id"] for l in ls if l["id"] not in prog.get("es", {})][:5]
    print("siguientes:", ", ".join(nxt))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("extraer")
    p.add_argument("--sitio", default=os.path.join(ROOT, "..", "index.html"))
    p.set_defaults(fn=cmd_extract)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--modelo", default=os.environ.get("VF_MODEL", "claude-opus-5-5"))
    common.add_argument("--esfuerzo", default="medium", choices=["low", "medium", "high"])

    p = sub.add_parser("siguiente", parents=[common])
    p.add_argument("--cuantos", type=int, default=1)
    p.add_argument("--idioma", default="es,en", help="es, en o es,en")
    p.add_argument("--tema", choices=["light", "dark"])
    p.set_defaults(fn=cmd_next)

    p = sub.add_parser("guion", parents=[common])
    p.add_argument("leccion")
    p.add_argument("--idioma", default="es", choices=["es", "en"])
    p.add_argument("--formato", default="leccion", choices=FORMATS)
    p.set_defaults(fn=cmd_script)

    p = sub.add_parser("video")
    p.add_argument("guiones", nargs="+")
    p.add_argument("--rapido", action="store_true")
    p.add_argument("--tema", choices=["light", "dark"])
    p.set_defaults(fn=cmd_video)

    p = sub.add_parser("estado")
    p.set_defaults(fn=cmd_status)

    a = ap.parse_args()
    a.fn(a)
