#!/usr/bin/env python3
"""Convierte un guion (JSON) en un video vertical 1080x1920 listo para TikTok.

El diseño copia el de Market Lab: fondo hueso, tinta negra, Inter Tight / Inter /
JetBrains Mono, líneas finas, esquinas rectas y botones negros en forma de píldora.

Uso: python3 tools/render.py scripts/es/m30a-leccion.json [--preview] [--theme dark]
Crea out/<idioma>/<id>.mp4, una portada .jpg y un .txt con el texto para publicar.
"""
import argparse
import json
import math
import os
import subprocess
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audio  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H, FPS = 1080, 1920, 30
SX = 84                      # margen lateral
HEADER_Y = 228               # debajo de las pestañas de TikTok
TOP = 420                    # donde empieza el contenido
CAPTION_Y = 1415             # centro de los subtítulos (encima del texto y botones de TikTok)
CW = W - 2 * SX              # ancho útil

# Colores del sitio (index.html, variables --bg, --ink, etc.)
THEMES = {
    "light": dict(bg="#EEEEEB", surface="#FAFAF7", sunk="#E3E3DE", line="#CBCBC5", ink="#111110", muted="#5A5A55",
                  up="#17734A", up_soft="#DCEFE4", down="#BF3328", down_soft="#F6DEDA", gold="#94700A",
                  gold_soft="#F1E9D2", cats=["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"]),
    "dark": dict(bg="#141413", surface="#1C1C1A", sunk="#262624", line="#3B3B37", ink="#EDEDE8", muted="#A4A49C",
                 up="#52C68E", up_soft="#16342A", down="#FF7B6C", down_soft="#3D1E1A", gold="#E3B547",
                 gold_soft="#36301F", cats=["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181"]),
}
C = {}


def set_theme(name):
    hx = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))  # noqa: E731
    C.clear()
    for k, v in THEMES[name].items():
        C[k] = [hx(x) for x in v] if isinstance(v, list) else hx(v)


set_theme("light")

UI = {
    "es": dict(key="Idea clave", quiz="¿Sabes la respuesta?", comment="Comenta: ¿A, B o C?", myth="Mito",
               fact="Realidad", learn="Aprende gratis en", free="107 lecciones gratis · a tu ritmo · sin registro",
               follow="Sígueme: mañana, la siguiente lección", disclaimer="Contenido educativo. No es asesoría financiera.",
               link="Link en el perfil", card="Tarjeta {i} de {n}"),
    "en": dict(key="Key idea", quiz="Do you know the answer?", comment="Comment: A, B or C?", myth="Myth",
               fact="Fact", learn="Learn for free at", free="107 free lessons · your own pace · no sign-up",
               follow="Follow for tomorrow's lesson", disclaimer="Educational content. Not financial advice.",
               link="Link in bio", card="Card {i} of {n}"),
}
# Voces masculinas de Kokoro. Otras opciones: kokoro:em_santa, kokoro:am_onyx, kokoro:bm_george,
# o las de Piper: es_MX-ald-medium, en_US-ryan-high.
VOICES = {"es": "kokoro:em_alex", "en": "kokoro:am_michael"}
SPEEDS = {"es": 1.0, "en": 1.0}

# ---------------------------------------------------------------- texto

FONT_FILES = {"display": "InterTight.ttf", "body": "Inter.ttf", "mono": "JetBrainsMono.ttf"}
_fonts = {}


def font(size, weight=500, kind="display"):
    key = (size, weight, kind)
    if key not in _fonts:
        f = ImageFont.truetype(os.path.join(ROOT, "assets", "fonts", FONT_FILES[kind]), size)
        f.set_variation_by_axes([min(32, max(14, size // 3)), weight] if kind == "body" else [weight])
        _fonts[key] = f
    return _fonts[key]


def word_w(f, w, track):
    return f.getlength(w) + track * max(0, len(w) - 1)


def draw_word(d, x, y, w, f, fill, track):
    if not track:
        d.text((x, y), w, font=f, fill=fill)
        return
    for i, ch in enumerate(w):
        # avance con interletrado, conservando el kerning entre pares
        d.text((x + f.getlength(w[:i]) + track * i, y), ch, font=f, fill=fill)


def rich(text, size, weight=500, kind="display", color=None, max_w=CW, align="left", gap=1.12, track=None,
         upper=False, hi=None, mark=True, emph_weight=None):
    """Texto con ajuste de líneas. *palabras* entre asteriscos van resaltadas como en el sitio
    (fondo dorado suave). `hi` invierte una palabra (píldora negra) para los subtítulos."""
    color = color or C["ink"]
    if track is None:
        track = {"display": -0.035, "body": 0.0, "mono": 0.0}[kind] * size
    f = font(size, weight, kind)
    fe = font(size, emph_weight or weight, kind)
    words = [(w.upper() if upper else w, e) for w, _, e in audio.units(text)]
    sp = f.getlength(" ") * (0.9 if kind == "display" else 1) * (1.6 if hi is not None else 1)
    lines, cur, cw = [], [], 0.0
    for i, (w, e) in enumerate(words):
        ww = word_w(fe if e else f, w, track)
        if cur and cw + sp + ww > max_w:
            lines.append((cur, cw))
            cur, cw = [], 0.0
        cw += (sp if cur else 0) + ww
        cur.append((i, w, e, ww))
    if cur:
        lines.append((cur, cw))
    asc, desc = f.getmetrics()
    lh = int(size * gap) if kind == "display" else int((asc + desc) * gap)
    padx, pady = int(size * (0.24 if hi is not None else 0.14)), int(size * 0.1)
    iw = int(max([lw for _, lw in lines] + [1])) + 2 * padx
    ih = lh * (len(lines) - 1) + asc + desc + 2 * pady
    img = Image.new("RGBA", (iw, ih), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for li, (ws, lw) in enumerate(lines):
        x = padx + ((iw - 2 * padx - lw) / 2 if align == "center" else 0)
        y = pady + li * lh
        for i, w, e, ww in ws:
            ff = fe if e else f
            fill = color
            if i == hi:
                d.rounded_rectangle([x - size * 0.2, y + size * 0.04, x + ww + size * 0.2, y + asc + desc * 0.6],
                                    radius=int(size * 0.5), fill=C["ink"] + (255,))
                fill = C["bg"]
            elif e and mark:
                d.rectangle([x - size * 0.06, y + size * 0.28, x + ww + size * 0.06, y + asc + desc * 0.25],
                            fill=C["gold_soft"] + (255,))
            draw_word(d, x, y, w, ff, fill, track)
            x += ww + sp
    return img


def label(text, size=28, color=None, weight=500):
    """Etiqueta en mayúsculas con letras espaciadas (como .label del sitio)."""
    return rich(text, size, weight, "body", color=color or C["muted"], track=0.07 * size, upper=True, max_w=CW, mark=False)


# ---------------------------------------------------------------- formas

def block(w, h, fill=None, top=None, left=None, top_w=4, left_w=7):
    img = Image.new("RGBA", (int(w), int(h)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if fill:
        d.rectangle([0, 0, w, h], fill=fill + (255,))
    if top:
        d.rectangle([0, 0, w, top_w - 1], fill=top + (255,))
    if left:
        d.rectangle([0, 0, left_w - 1, h], fill=left + (255,))
    return img


def logo(scale=3.0, color=None):
    """El logo del sitio: la línea en zigzag (svg 30x20, trazo 2.4)."""
    color = color or C["ink"]
    w, h = int(30 * scale), int(20 * scale)
    img = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pts = [(2, 17), (10, 8), (16, 12), (27, 2)]
    pts = [(x * scale * 2, y * scale * 2) for x, y in pts]
    lw = int(2.4 * scale * 2)
    d.line(pts, fill=color + (255,), width=lw, joint="curve")
    for p in (pts[0], pts[-1]):
        d.ellipse([p[0] - lw / 2, p[1] - lw / 2, p[0] + lw / 2, p[1] + lw / 2], fill=color + (255,))
    return img.resize((w, h), Image.LANCZOS)


def circle_badge(text, size=64, state="normal"):
    img = Image.new("RGBA", (size * 2, size * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = size * 2
    if state == "right":
        d.ellipse([0, 0, s - 1, s - 1], fill=C["up"] + (255,))
        wd = int(s * 0.1)
        d.line([(s * .28, s * .52), (s * .44, s * .67), (s * .73, s * .35)], fill=C["surface"] + (255,), width=wd, joint="curve")
    else:
        d.ellipse([3, 3, s - 4, s - 4], outline=C["ink"] + (255,), width=5)
        t = rich(text, int(size * 0.46), 600, "mono", color=C["ink"], mark=False, track=0)
        t = t.resize((t.width * 2, t.height * 2))
        img.alpha_composite(t, ((s - t.width) // 2, (s - t.height) // 2))
    return img.resize((size, size), Image.LANCZOS)


# ---------------------------------------------------------------- composición

def fade(img, a):
    if a >= 1:
        return img
    img = img.copy()
    alpha = np.asarray(img.getchannel("A"), dtype=np.float32) * max(0.0, a)
    img.putalpha(Image.fromarray(alpha.astype(np.uint8)))
    return img


def put(frame, img, x, y, a=1.0):
    if a <= 0.01 or img is None:
        return
    img = fade(img, a)
    x, y = int(round(x)), int(round(y))
    sx, sy = max(0, -x), max(0, -y)
    ex, ey = min(img.width, W - x), min(img.height, H - y)
    if ex <= sx or ey <= sy:
        return
    if (sx, sy, ex, ey) != (0, 0, img.width, img.height):
        img = img.crop((sx, sy, ex, ey))
    frame.alpha_composite(img, (x + sx, y + sy))


def clamp(v, a=0.0, b=1.0):
    return max(a, min(b, v))


def ease(p):
    """La curva del sitio: cubic-bezier(.2,.75,.2,1), aproximada."""
    p = clamp(p)
    return 1 - (1 - p) ** 4


def enter(t, t0, dur=0.45, dist=48):
    p = (t - t0) / dur
    return clamp(p * 1.6), (1 - ease(p)) * dist


def wipe(img, p):
    """Revela una imagen de izquierda a derecha (como las líneas del sitio al cargar)."""
    p = clamp(p)
    if p >= 1:
        return img
    w = max(1, int(img.width * ease(p)))
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    out.alpha_composite(img.crop((0, 0, w, img.height)))
    return out


# ---------------------------------------------------------------- escenas

class Scene:
    """Una escena: lo que se ve, lo que se dice y cuándo."""

    def __init__(self, data, lang, index, total_scenes):
        self.d, self.lang, self.ui = data, lang, UI[lang]
        self.type = data["type"]
        self.index, self.n = index, total_scenes
        self.start = 0.0
        self.dur = 0.0
        self.captions = data.get("captions", self.type not in ("hook", "cta"))
        self.lines = []          # [(texto, audio, inicio_relativo)]
        self.events = []         # [(tiempo_relativo, efecto)]

    def draw(self, frame, t):
        getattr(self, "draw_" + self.type)(frame, t)

    def _starts(self):
        return [s for _, _, s in self.lines]

    def _kicker(self):
        k = self.d.get("kicker")
        return label(k) if k else None

    # ---- hook: frase grande con la palabra clave resaltada
    def build_hook(self):
        self.k = self._kicker()
        self.big = rich(self.d["text"], 118, 500, emph_weight=600, gap=1.0)
        self.sub = rich(self.d["sub"], 46, 400, "body", color=C["muted"], gap=1.35) if self.d.get("sub") else None

    def draw_hook(self, frame, t):
        y = TOP + 80
        if self.k:
            a, dy = enter(t, 0)
            put(frame, self.k, SX - 4, y + dy, a)
            y += self.k.height + 30
        a, dy = enter(t, 0.05, 0.5, 70)
        put(frame, self.big, SX - 16, y + dy, a)
        y += self.big.height + 46
        if self.sub:
            put(frame, wipe(block(CW, 3, fill=C["ink"]), (t - 0.35) / 0.6), SX, y)
            a, dy = enter(t, 0.55)
            put(frame, self.sub, SX - 6, y + 34 + dy, a)

    # ---- point: título y filas numeradas (como la lista de lecciones del sitio)
    def build_point(self):
        self.k = label(self.d.get("kicker") or self.ui["card"].format(i=self.index, n=self.n - 1))
        self.title = rich(self.d["title"], 92, 500, emph_weight=600, gap=1.02)
        self.rows = []
        for i, b in enumerate(self.d.get("bullets", [])):
            num = rich(f"{i + 1:02d}", 34, 500, "mono", color=C["muted"], mark=False)
            body = rich(b, 58, 500, max_w=CW - 130, gap=1.1, emph_weight=600)
            h = max(body.height, num.height) + 50
            row = Image.new("RGBA", (CW, h), (0, 0, 0, 0))
            row.alpha_composite(num, (0, 28))
            row.alpha_composite(body, (110, 22))
            self.rows.append(row)
        self.events += [(self._row_time(i), "pop") for i in range(len(self.rows))]

    def _row_time(self, i):
        n, st = len(self.rows), self._starts()
        if len(st) >= n + 1:              # una frase por fila, después de la frase del título
            return st[i + 1]
        if len(st) == n:
            return st[i] + (0.4 if i == 0 else 0)
        return 0.6 + i * max(0.6, (self.dur - 1.2) * 0.7 / max(1, n))

    def draw_point(self, frame, t):
        y = TOP
        a, dy = enter(t, 0)
        put(frame, self.k, SX - 4, y + dy, a)
        y += self.k.height + 22
        a, dy = enter(t, 0.06)
        put(frame, self.title, SX - 12, y + dy, a)
        y += self.title.height + 40
        put(frame, wipe(block(CW, 4, fill=C["ink"]), (t - 0.15) / 0.7), SX, y)
        y += 4
        for i, r in enumerate(self.rows):
            t0 = self._row_time(i)
            a, dy = enter(t, t0)
            put(frame, r, SX, y + dy, a)
            y += r.height
            put(frame, wipe(block(CW, 2, fill=C["line"]), (t - t0) / 0.6), SX, y)
            y += 2

    # ---- number: una cifra grande que cuenta, con la cuenta al estilo .steps-math
    def build_number(self):
        self.k = label(self.d["label"], 30)
        self.sub = rich(self.d["sub"], 50, 500, max_w=CW, emph_weight=600) if self.d.get("sub") else None
        self.color = {"up": C["up"], "down": C["down"]}.get(self.d.get("tone"), C["ink"])
        self.math = None
        if self.d.get("math"):
            m = rich(self.d["math"], 40, 500, "mono", mark=False, max_w=CW - 60)
            self.math = block(CW, m.height + 30, left=C["ink"])
            self.math.alpha_composite(m, (40, 15))
        self.events.append((0.35, "pop"))

    def _fmt(self, v):
        s = f"{v:,.{self.d.get('decimals', 0)}f}"
        return f"{self.d.get('prefix', '')}{s}{self.d.get('suffix', '')}"

    def draw_number(self, frame, t):
        y = TOP + 40
        a, dy = enter(t, 0)
        put(frame, self.k, SX - 4, y + dy, a)
        y += self.k.height + 10
        p = ease((t - 0.35) / 1.2)
        v0, v1 = self.d.get("from", 0), self.d["value"]
        num = rich(self._fmt(v0 + (v1 - v0) * p), 250, 500, color=self.color, mark=False, track=-0.05 * 250)
        a2, dy2 = enter(t, 0.3)
        put(frame, num, SX - 30, y + dy2, a2)
        y += num.height + 10
        put(frame, wipe(block(CW, 4, fill=C["ink"]), (t - 0.5) / 0.7), SX, y)
        y += 40
        if self.sub:
            a3, dy3 = enter(t, 1.2)
            put(frame, self.sub, SX - 8, y + dy3, a3)
            y += self.sub.height + 40
        if self.math:
            st = self._starts()
            a4, dy4 = enter(t, st[1] if len(st) > 1 else 1.8)
            put(frame, self.math, SX, y + dy4, a4)

    # ---- bars: barras planas con la paleta de gráficas del sitio
    def build_bars(self):
        self.k = label(self.d.get("kicker") or self.ui["card"].format(i=self.index, n=self.n - 1))
        self.title = rich(self.d["title"], 92, 500, emph_weight=600, gap=1.02)
        self.items = self.d["items"]
        self.vmax = max(i["value"] for i in self.items) or 1
        self.labels = [rich(i["label"], 50, 500, max_w=CW - 260, mark=False) for i in self.items]
        self.vals = [rich(i.get("display", str(i["value"])), 46, 500, "mono", mark=False) for i in self.items]
        self.events += [(self._bar_time(i), "pop") for i in range(len(self.items))]

    def _bar_time(self, i):
        st, n = self._starts(), len(self.items)
        if len(st) >= n + 1:
            return st[i + 1]
        return 0.5 + i * max(0.5, (self.dur - 1.0) * 0.6 / max(1, n))

    def draw_bars(self, frame, t):
        y = TOP
        a, dy = enter(t, 0)
        put(frame, self.k, SX - 4, y + dy, a)
        y += self.k.height + 22
        a, dy = enter(t, 0.06)
        put(frame, self.title, SX - 12, y + dy, a)
        y += self.title.height + 40
        put(frame, wipe(block(CW, 4, fill=C["ink"]), (t - 0.15) / 0.7), SX, y)
        y += 50
        for i, it in enumerate(self.items):
            t0 = self._bar_time(i)
            a, dy = enter(t, t0)
            put(frame, self.labels[i], SX - 8, y + dy, a)
            put(frame, self.vals[i], W - SX - self.vals[i].width + 6, y + dy + 6, a)
            by = y + self.labels[i].height + 6
            p = ease((t - t0) / 0.9)
            bar = block(CW, 58, fill=C["sunk"])
            bw = max(1, int(CW * it["value"] / self.vmax * p))
            ImageDraw.Draw(bar).rectangle([0, 0, bw, 57], fill=C["cats"][i % 5] + (255,))
            put(frame, bar, SX, by + dy, a)
            y = by + 58 + 50

    # ---- compare: mito contra realidad, con la franja de color de .feedback
    def build_compare(self):
        L, R = self.d["left"], self.d["right"]
        self.left = self._side(L.get("label", self.ui["myth"]), L["text"], C["down"], C["down_soft"])
        self.right = self._side(R.get("label", self.ui["fact"]), R["text"], C["up"], C["up_soft"])
        self.title = rich(self.d["title"], 84, 500, emph_weight=600, gap=1.02) if self.d.get("title") else None
        st = self._starts()
        self.t_right = st[1] if len(st) > 1 else self.dur * 0.45
        self.events += [(0.1, "pop"), (self.t_right, "pop")]

    def _side(self, lab, text, color, soft):
        k = label(lab, 30, color=color, weight=600)
        body = rich(text, 56, 500, max_w=CW - 110, emph_weight=600, gap=1.1)
        img = block(CW, body.height + k.height + 100, fill=soft, left=color, left_w=9)
        img.alpha_composite(k, (52, 40))
        img.alpha_composite(body, (44, 40 + k.height + 14))
        return img

    def draw_compare(self, frame, t):
        y = TOP
        if self.title:
            a, dy = enter(t, 0)
            put(frame, self.title, SX - 12, y + dy, a)
            y += self.title.height + 40
        a, dy = enter(t, 0.1)
        put(frame, self.left, SX, y + dy, a * (0.5 if t > self.t_right + 0.4 else 1))
        y += self.left.height + 36
        a, dy = enter(t, self.t_right)
        put(frame, self.right, SX, y + dy, a)

    # ---- keyidea: franja negra a la izquierda, como .keyidea del sitio
    def build_keyidea(self):
        k = label(self.ui["key"], 30, color=C["ink"], weight=600)
        body = rich(self.d["text"], 78, 500, max_w=CW - 70, emph_weight=600, gap=1.06)
        self.box = block(CW, body.height + k.height + 40, left=C["ink"], left_w=9)
        self.box.alpha_composite(k, (52, 4))
        self.box.alpha_composite(body, (40, k.height + 22))
        self.events.append((0.05, "pop"))

    def draw_keyidea(self, frame, t):
        a, dy = enter(t, 0.05, 0.5)
        put(frame, wipe(self.box, (t - 0.05) / 0.5), SX, TOP + 120 + dy, a)

    # ---- quiz: pregunta, opciones en filas, cuenta regresiva y respuesta
    def build_quiz(self):
        d = self.d
        self.k = label(self.ui["quiz"], 30, color=C["ink"], weight=600)
        self.q = rich(d["question"], 72, 500, emph_weight=600, gap=1.05)
        self.opts = [{s: self._opt(i, o, s) for s in ("normal", "right", "dim")} for i, o in enumerate(d["options"])]
        self.events += [(self.t_opts + i * 0.22, "pop") for i in range(len(self.opts))]
        self.events += [(self.t_count + k, "tick") for k in range(int(self.count))]
        self.events.append((self.t_reveal, "ding"))
        self.comment = rich(self.ui["comment"], 50, 600, color=C["ink"], align="center", mark=False)

    def _opt(self, i, text, state):
        body = rich(text, 54, 500, max_w=CW - 170, mark=False, color=C["ink"])
        h = max(132, body.height + 60)
        img = block(CW, h, fill=C["up_soft"] if state == "right" else None, left=C["up"] if state == "right" else None, left_w=9)
        ImageDraw.Draw(img).rectangle([0, h - 2, CW, h], fill=C["line"] + (255,))
        img.alpha_composite(circle_badge("ABCD"[i], 72, "right" if state == "right" else "normal"), (30, (h - 72) // 2))
        img.alpha_composite(body, (130, (h - body.height) // 2))
        return fade(img, 0.35) if state == "dim" else img

    def draw_quiz(self, frame, t):
        y = TOP - 10
        a, dy = enter(t, 0)
        put(frame, self.k, SX - 4, y + dy, a)
        y += self.k.height + 18
        a, dy = enter(t, 0.06)
        put(frame, self.q, SX - 12, y + dy, a)
        y += self.q.height + 36
        put(frame, block(CW, 2, fill=C["line"]), SX, y, enter(t, self.t_opts)[0])
        y += 2
        revealed = t >= self.t_reveal
        for i, o in enumerate(self.opts):
            a, dy = enter(t, self.t_opts + i * 0.22)
            img = o["normal"]
            if revealed:
                img = o["right"] if i == self.d["answer"] else o["dim"]
                if i == self.d["answer"]:
                    img = wipe(img, (t - self.t_reveal) / 0.35) if t - self.t_reveal < 0.35 else img
                    put(frame, o["normal"], SX, y + dy, a * (1 - clamp((t - self.t_reveal) / 0.35)))
            put(frame, img, SX, y + dy, a)
            y += o["normal"].height
        if self.t_count <= t < self.t_reveal:
            left = self.t_reveal - t
            n = int(math.ceil(left))
            ring = Image.new("RGBA", (440, 440), (0, 0, 0, 0))
            rd = ImageDraw.Draw(ring)
            rd.ellipse([12, 12, 428, 428], outline=C["line"] + (255,), width=12)
            rd.arc([12, 12, 428, 428], -90, -90 + 360 * (left / self.count), fill=C["ink"] + (255,), width=12)
            ring = ring.resize((220, 220), Image.LANCZOS)
            num = rich(str(n), 110, 500, color=C["ink"], mark=False, align="center")
            ring.alpha_composite(num, ((220 - num.width) // 2, (220 - num.height) // 2 - 4))
            a = clamp((t - self.t_count) / 0.2)
            put(frame, self.comment, (W - self.comment.width) / 2, CAPTION_Y - 190, a)
            put(frame, ring, (W - 220) / 2, CAPTION_Y - 100, a)

    # ---- cta: logo, nombre y botón negro en forma de píldora
    def build_cta(self):
        u = self.ui
        self.lab = label(u["learn"], 30)
        self.logo = logo(6.0)
        self.name = rich("Market Lab", 150, 500, mark=False, track=-0.05 * 150)
        self.tag = rich(self.d.get("tagline", u["free"]), 46, 400, "body", color=C["muted"], gap=1.35)
        t = rich(self.d.get("link", u["link"]) + "  →", 50, 500, "body", color=C["bg"], mark=False)
        self.pill = Image.new("RGBA", (t.width + 110, t.height + 52), (0, 0, 0, 0))
        ImageDraw.Draw(self.pill).rounded_rectangle([0, 0, self.pill.width - 1, self.pill.height - 1],
                                                    self.pill.height // 2, fill=C["ink"] + (255,))
        self.pill.alpha_composite(t, (55, 26))
        self.follow = rich(self.d.get("follow", u["follow"]), 52, 500, emph_weight=600)
        self.disc = rich(u["disclaimer"], 30, 400, "body", color=C["muted"], mark=False)
        self.events.append((0.0, "riser"))

    def draw_cta(self, frame, t):
        y = TOP + 40
        seq = [(self.lab, 24), (self.logo, 20), (self.name, 26), (self.tag, 60), (self.pill, 90)]
        for i, (img, g) in enumerate(seq):
            a, dy = enter(t, 0.1 + i * 0.15)
            put(frame, img, SX - (12 if img is self.name else 0), y + dy, a)
            y += img.height + g
        put(frame, wipe(block(CW, 4, fill=C["ink"]), (t - 0.9) / 0.7), SX, y)
        a, dy = enter(t, 1.0)
        put(frame, self.follow, SX - 10, y + 34 + dy, a)
        put(frame, self.disc, SX - 4, 1500, enter(t, 1.1)[0])


# ---------------------------------------------------------------- armado

def build(script):
    lang = script.get("lang", "es")
    voice = script.get("voice", VOICES[lang])
    speed = script.get("speed", SPEEDS[lang])
    scenes, captions = [], []
    t = 0.0
    LEAD, GAP, TAIL = 0.12, 0.16, 0.32
    n = len(script["scenes"])
    for idx, sd in enumerate(script["scenes"]):
        print(f"  voz: escena {idx + 1} de {n}", flush=True)
        sc = Scene(sd, lang, idx, n)
        sc.start = t
        rel = LEAD
        for s in audio.sentences(sd.get("say", "")):
            a = audio.speak(audio.spoken(s), voice, speed)
            sc.lines.append((s, a, rel))
            rel += len(a) / audio.SR + GAP
        if sd["type"] == "quiz":
            sc.t_opts = max(0.6, sc.lines[-1][2] + 0.2) if sc.lines else 0.6
            sc.count = float(sd.get("countdown", 3))
            sc.t_count = rel + 0.1
            sc.t_reveal = sc.t_count + sc.count
            rel = sc.t_reveal + 0.35
            for s in audio.sentences(sd.get("reveal_say", "")):
                a = audio.speak(audio.spoken(s), voice, speed)
                sc.lines.append((s, a, rel))
                rel += len(a) / audio.SR + GAP
        sc.dur = max(rel - GAP + TAIL, sd.get("min_dur", 1.6 if sd["type"] != "cta" else 3.2))
        getattr(sc, "build_" + sc.type)()
        if sc.captions:
            for s, a, st in sc.lines:
                captions += caption_chunks(s, sc.start + st, len(a) / audio.SR)
        scenes.append(sc)
        t += sc.dur
    return scenes, captions, t, voice


def caption_chunks(sentence, start, dur, max_words=3, max_chars=20):
    us = audio.units(sentence)
    total = sum(w for _, w, _ in us) or 1
    times, acc = [], 0.0
    for txt, w, e in us:
        times.append((txt, start + acc / total * dur, start + (acc + w) / total * dur, e))
        acc += w
    chunks, cur = [], []
    for item in times:
        cur_len = sum(len(c[0]) + 1 for c in cur)
        if cur and (len(cur) >= max_words or cur_len + len(item[0]) > max_chars or cur[-1][0][-1] in ".,;:?!"):
            chunks.append(cur)
            cur = []
        cur.append(item)
    if cur:
        chunks.append(cur)
    out = []
    for i, ch in enumerate(chunks):
        end = chunks[i + 1][0][1] if i + 1 < len(chunks) else ch[-1][2] + 0.25
        out.append(dict(words=ch, start=ch[0][1], end=min(end, ch[-1][2] + 0.6)))
    return out


_cap_cache = {}


def draw_caption(frame, caps, t):
    for c in caps:
        if c["start"] <= t < c["end"]:
            hi = 0
            for i, w in enumerate(c["words"]):
                if w[1] <= t:
                    hi = i
            text = " ".join(w[0] for w in c["words"])
            key = (text, hi)
            if key not in _cap_cache:
                _cap_cache[key] = rich(text, 80, 600, hi=hi, align="center", mark=False, max_w=CW - 40)
            img = _cap_cache[key]
            p = clamp((t - c["start"]) / 0.1)
            put(frame, img, (W - img.width) / 2, CAPTION_Y - img.height / 2 + (1 - ease(p)) * 14, clamp(p * 2))
            return


def render(path, preview=False, theme=None):
    script = json.load(open(path, encoding="utf-8"))
    set_theme(theme or script.get("theme", "light"))
    _cap_cache.clear()
    lang = script.get("lang", "es")
    sid = script["id"]
    outdir = os.path.join(ROOT, "out", lang)
    os.makedirs(outdir, exist_ok=True)
    t0 = time.time()
    print(f"Creando el video {sid}...", flush=True)
    scenes, caps, total, voice = build(script)

    # ---------------- audio
    n = int(total * audio.SR) + audio.SR
    voice_tr = np.zeros(n, np.float32)
    fx = np.zeros(n, np.float32)
    for i, sc in enumerate(scenes):
        for _, a, st in sc.lines:
            audio.add(voice_tr, a, sc.start + st)
        if i > 0 and sc.type != "cta":
            audio.add(fx, audio.sfx("whoosh"), sc.start - 0.18, 0.45)
        for et, kind in sc.events:
            audio.add(fx, audio.sfx(kind), sc.start + et, 0.45)
    seed = int(script.get("music_seed", sum(map(ord, sid))))
    mus = audio.music(total + 0.5, seed=seed)[:n]
    mus = np.pad(mus, (0, n - len(mus)))
    mix = voice_tr * 0.95 + audio.duck(mus, voice_tr) * script.get("music_volume", 1.0) + fx
    wav = os.path.join(outdir, f".{sid}.wav")
    audio.write_wav(wav, mix[: int(total * audio.SR)])

    # ---------------- video
    print("  armando las imágenes del video:", flush=True)
    bg, seg = make_base(script, scenes)
    mp4 = os.path.join(outdir, f"{sid}.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "veryfast" if preview else "medium", "-crf", "20",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
           "-movflags", "+faststart", "-shortest", mp4]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    nframes = int(total * FPS)
    cover = None
    for fi in range(nframes):
        t = fi / FPS
        rgb = draw_frame(bg, seg, scenes, caps, t).convert("RGB")
        if cover is None and fi == int(1.2 * FPS):
            cover = rgb
        ff.stdin.write(rgb.tobytes())
        if fi % (FPS * 10) == 0:
            print(f"  {t:5.1f}/{total:.1f} s", flush=True)
    ff.stdin.close()
    ff.wait()
    os.remove(wav)
    (cover or rgb).save(os.path.join(outdir, f"{sid}.jpg"), quality=90)
    write_post(script, os.path.join(outdir, f"{sid}.txt"), total)
    print(f"Listo: {mp4}  ({total:.1f} s de video, {time.time() - t0:.0f} s para crearlo)")
    if total < 62:
        print("  OJO: dura menos de 61 s. TikTok solo paga videos de más de 1 minuto.")
    return mp4, total


def make_base(script, scenes):
    """Fondo fijo: color del sitio, logo, nombre, serie y la línea negra del encabezado."""
    bg = Image.new("RGBA", (W, H), C["bg"] + (255,))
    head = Image.new("RGBA", (W, 120), (0, 0, 0, 0))
    lg = logo(2.6)
    head.alpha_composite(lg, (SX, 30))
    nm = rich("Market Lab", 46, 600, mark=False)
    head.alpha_composite(nm, (SX + lg.width + 18, 60 - nm.height // 2 + 2))
    if script.get("series"):
        se = label(script["series"], 24)
        head.alpha_composite(se, (W - SX - se.width + 4, 60 - se.height // 2))
    ImageDraw.Draw(head).rectangle([0, 117, W, 119], fill=C["ink"] + (255,))
    bg.alpha_composite(head, (0, HEADER_Y - 60))
    seg_y, seg_gap = HEADER_Y + 92, 12
    seg_w = (CW - seg_gap * (len(scenes) - 1)) / len(scenes)
    return bg, (seg_y, seg_gap, seg_w)


def draw_frame(bg, seg, scenes, caps, t):
    seg_y, seg_gap, seg_w = seg
    si = max(i for i, s in enumerate(scenes) if s.start <= t + 1e-6)
    sc = scenes[si]
    frame = bg.copy()
    d = ImageDraw.Draw(frame)
    # barra de progreso por tarjetas, como en las lecciones del sitio
    for k, s2 in enumerate(scenes):
        x0 = SX + k * (seg_w + seg_gap)
        d.rectangle([x0, seg_y, x0 + seg_w, seg_y + 5], fill=C["line"])
        p = 1 if k < si else (clamp((t - s2.start) / s2.dur) if k == si else 0)
        if p > 0:
            d.rectangle([x0, seg_y, x0 + seg_w * p, seg_y + 5], fill=C["ink"])
    lt = t - sc.start
    out_a = clamp((sc.dur - lt) / 0.14) if si + 1 < len(scenes) else 1
    if out_a < 1:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sc.draw(layer, lt)
        put(frame, layer, 0, -(1 - out_a) * 30, out_a)
    else:
        sc.draw(frame, lt)
    draw_caption(frame, caps, t)
    return frame


def write_post(script, path, total):
    lang = script.get("lang", "es")
    tags = " ".join("#" + h.lstrip("#") for h in script.get("hashtags", []))
    note = {"es": ("Al publicar: activa la etiqueta \"Contenido generado por IA\" (la voz es sintética) y "
                   "no lo marques como contenido para niños."),
            "en": ("When posting: turn on the \"AI-generated content\" label (the voice is synthetic) and "
                   "don't mark it as made for kids.")}[lang]
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"{script.get('post_title', '')}\n\n{script.get('caption', '')}\n\n{tags}\n\n")
        f.write(f"---\n{total:.1f} s\n{note}\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("scripts", nargs="+")
    ap.add_argument("--preview", action="store_true", help="más rápido, un poco menos de calidad")
    ap.add_argument("--theme", choices=list(THEMES), help="light (como el sitio) o dark (modo oscuro del sitio)")
    a = ap.parse_args()
    for s in a.scripts:
        render(s, preview=a.preview, theme=a.theme)
