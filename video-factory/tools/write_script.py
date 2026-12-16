#!/usr/bin/env python3
"""Escribe el guion de un video a partir de una lección de Market Lab, usando la API de Claude.

Uso: python3 tools/write_script.py m30a --lang es --format leccion
Necesita una credencial de la API de Claude (ANTHROPIC_API_KEY o `ant auth login`).
Guarda el guion en scripts/<idioma>/<lección>-<formato>.json.
"""
import argparse
import json
import os
import re
import sys
from typing import List, Literal

import anthropic
from pydantic import BaseModel, Field

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audio  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.environ.get("VF_MODEL", "claude-opus-5-5")
FORMATS = ["leccion", "quiz", "mito"]


# ---------------------------------------------------------------- forma del guion

class BarItem(BaseModel):
    label: str
    value: float
    display: str


class Scene(BaseModel):
    # Todos los campos son obligatorios (los que no usa la escena van vacíos, "" o []):
    # la API rechaza los esquemas con demasiados campos opcionales ("Schema is too complex").
    type: Literal["hook", "point", "bars", "number", "compare", "keyidea", "quiz", "cta"]
    say: str = Field(description="What the voice says. Use {on-screen|spoken} for numbers and symbols.")
    kicker: str
    text: str
    sub: str
    title: str
    bullets: List[str]
    items: List[BarItem]
    label: str
    value: float
    prefix: str
    suffix: str
    tone: Literal["up", "down", "neutral"]
    math: str
    left_text: str
    right_text: str
    question: str
    options: List[str]
    answer: int
    reveal_say: str


class VideoScript(BaseModel):
    post_title: str
    caption: str
    hashtags: List[str]
    scenes: List[Scene]


# ---------------------------------------------------------------- instrucciones (fijas, para que se guarden en caché)

SYSTEM = """You write scripts for short vertical videos (TikTok) that promote Market Lab, a free website with
107 short lessons about money and markets. Each video turns ONE lesson into a script that a renderer
animates in the website's own minimalist style, read aloud by a synthetic voice.

## Audience and voice
- Viewers are 16 to 34 years old, complete beginners. Talk to one person ("tú" in Spanish, "you" in English),
  warm and direct, like a smart older friend. No hype, no "hey guys", no emojis, no slang that will age.
- Spanish videos are for Mexico: Mexican Spanish ("celular", "pesos", "ahorrar", "chamba" is too slangy;
  avoid Spain-only words like "móvil", "cromos", "colegio", "zapatillas", "vale", "mola"). Money examples in pesos.
- English videos are for a US/global audience, money examples in dollars.
- The lessons were written for younger students (school, pocket money, lemonade stands). Keep the idea but
  re-angle every example so it works for a 16-year-old AND a 30-year-old: first paycheck, phone plan, rent,
  streaming subscriptions, a first credit card, saving for a trip.

## Accuracy and safety (non-negotiable)
- Teach only what the lesson teaches. Do not add facts, statistics or numbers the lesson doesn't support,
  except simple worked arithmetic that you check twice.
- Never recommend a specific stock, fund, coin, broker, app or bank, never promise returns, never tell the viewer
  to buy or sell. This is education, not personal financial advice.
- Every number on screen must match what the voice says.

## Timing
- Total spoken words across all scenes: 170 to 210 in Spanish, 185 to 225 in English. The video must run longer than 60 seconds,
  because TikTok only pays for videos over one minute. Aim for 65 to 80 seconds.
- Sentences are short (under 18 words). One idea per sentence.

## Markup inside `say`, `reveal_say`, `text`, `title`, `bullets`, `sub`, `question`, `math`
- *word* marks emphasis (highlighted on screen). Use it on 1 to 3 key words per scene, never on whole sentences.
- In `say` and `reveal_say`, write every number, symbol and abbreviation the way it is spoken, and show the
  written form with braces: {on-screen text|spoken words}. Examples:
  "{$8,000|ocho mil pesos}", "{20%|veinte por ciento}", "{50/30/20|cincuenta, treinta, veinte}",
  "{$1,600|sixteen hundred dollars}", "{ETF|E T F}". Never leave a digit, %, $ or / outside braces in `say`.
- Fields that are only shown (title, bullets, labels, options, math) use digits and symbols normally.

## Scene types (every scene has every field: fill only the fields listed, set the others to "" or [] or 0, and tone to "neutral")
- hook: `kicker` (short series label, e.g. "Tu dinero · Lección 3"), `text` (the hook question or bold claim,
  max 12 words, one *emphasis*), `sub` (max 9 words, promise of what they will learn), `say` (exactly the hook text,
  spoken). The first 2 seconds decide everything: open with a question, a surprising number or a common mistake.
  Never open with "Hola", "En este video" or the lesson title.
- point: `kicker` (2-3 words), `title` (max 8 words), `bullets` (2 or 3 items, max 7 words each), and `say` with
  EXACTLY one sentence that introduces the title followed by EXACTLY one sentence per bullet, in order
  (so a 3-bullet scene has 4 sentences). The renderer shows bullet N when sentence N+1 starts.
- bars: `kicker`, `title`, `items` (2 to 4: label, value, display like "50%"), and `say` with one intro sentence
  followed by exactly one sentence per item, in order.
- number: `label` (what the number is, max 7 words), `value` (the number), `prefix`/`suffix` (like "$" or "%"),
  `tone` (up = good/growth, down = loss, neutral), optional `math` (one line of worked arithmetic like
  "8,000 × 20% = 1,600"), `sub` (max 8 words). `say`: 2 or 3 sentences.
- compare: `title` (optional), `left_text` (the myth or the wrong way, max 14 words), `right_text` (the truth or
  the better way, max 14 words). `say`: first sentence(s) about the left side, then the right side starting
  in a new sentence.
- keyidea: `text` (the single takeaway, max 18 words). `say`: 2 to 4 sentences.
- quiz: `question` (max 16 words), `options` (exactly 3, max 5 words each, one correct, plausible wrong ones),
  `answer` (index 0-2 of the correct option; vary it, do not always use 0), `say` (one short lead-in sentence
  like "A ver si quedó claro." then the question spoken), `reveal_say` (starts with the letter, e.g.
  "Es la B: ...", then one sentence of why).
- cta: `say` only: one or two sentences saying this lesson is part of Market Lab, free, at your own pace,
  link in profile. In Spanish end with "El link está en mi perfil." In English, "The link is in my bio."

## Formats
- leccion (lesson explainer): hook, point, (bars or number), keyidea, quiz, cta. 6 or 7 scenes.
- quiz (test yourself first): hook that challenges the viewer ("El 80% falla esta pregunta" is NOT allowed
  unless the lesson says so; prefer "¿Sabrías responder esto?"), quiz, point explaining the why,
  (number or bars), keyidea, cta.
- mito (myth vs fact): hook stating a common belief, compare, point, (number or bars), keyidea, cta.

## Post text
- post_title: max 50 characters, no hashtags.
- caption: 1 to 3 sentences that invite a comment (a question to the viewer). Mention it's a free lesson.
- hashtags: 4 to 6, lowercase, no '#', in the video's language, broad + specific
  (e.g. finanzaspersonales, educacionfinanciera, ahorro).
"""


def lesson_block(lesson, lang):
    side = lesson[lang] or lesson["en"]
    cards = "\n\n".join(f"### {c['h']}\n{c['text']}" for c in side["cards"])
    qs = []
    for k in ("check", "alt"):
        q = side.get(k)
        if q:
            opts = "\n".join(f"  {'*' if i == q['answer'] else '-'} {o}" for i, o in enumerate(q["options"]))
            qs.append(f"Q: {q['q']}\n{opts}\n  Why: {q['why']}")
    title = (lesson.get("title_es") or lesson["title"]) if lang == "es" else lesson["title"]
    return f"## Lesson {lesson['id']}: {title} (module: {lesson['module_title']}, level {lesson['level']})\n\n" \
           f"{cards}\n\n## Review questions (* = correct)\n" + "\n\n".join(qs)


def write(lesson_id, lang="es", fmt="leccion", model=MODEL, effort="medium"):
    data = json.load(open(os.path.join(ROOT, "data", "lessons.json"), encoding="utf-8"))
    lessons = data["lessons"]
    idx = next(i for i, l in enumerate(lessons) if l["id"] == lesson_id)
    lesson = lessons[idx]
    lang_name = {"es": "Spanish (Mexico)", "en": "English"}[lang]
    user = (f"Write a `{fmt}` video in {lang_name} for this lesson. It is lesson number {idx + 1} of 107 on the site.\n\n"
            f"{lesson_block(lesson, lang)}")

    client = anthropic.Anthropic()
    common = dict(
        model=model,
        max_tokens=16000,
        system=[{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
        thinking={"type": "adaptive"},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    try:
        resp = client.beta.messages.parse(
            **common,
            messages=[{"role": "user", "content": user}],
            output_config={"effort": effort},
            output_format=VideoScript,
        )
        check_stop(resp, lesson_id)
        vs = resp.parsed_output
    except anthropic.BadRequestError as e:
        if "schema" not in str(e).lower():
            raise
        # Respaldo: si la API no acepta el esquema, se pide el JSON como texto y se valida aquí.
        print("  (la API no aceptó el esquema; pido el guion como texto JSON)")
        schema = json.dumps(VideoScript.model_json_schema(), ensure_ascii=False)
        resp = client.beta.messages.create(
            **common,
            messages=[{"role": "user", "content": user + "\n\nReply with ONLY one JSON object (no code fences, "
                       "no other text) that matches this JSON schema:\n" + schema}],
            output_config={"effort": effort},
        )
        check_stop(resp, lesson_id)
        raw = "".join(b.text for b in resp.content if b.type == "text")
        raw = raw[raw.find("{"):raw.rfind("}") + 1]
        vs = VideoScript.model_validate_json(raw)
    if vs is None:
        raise SystemExit(f"El guion de {lesson_id} quedó incompleto; vuelve a intentarlo.")

    script = {
        "id": f"{lesson_id}-{fmt}", "lang": lang, "lesson_id": lesson_id, "format": fmt,
        "series": series_name(lesson, lang),
        "post_title": vs.post_title, "caption": vs.caption, "hashtags": vs.hashtags,
        "scenes": [clean(s) for s in vs.scenes],
    }
    problems = check(script)
    out = os.path.join(ROOT, "scripts", lang, script["id"] + ".json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(script, f, ensure_ascii=False, indent=1)
    u = resp.usage
    print(f"Guion: {out}  (tokens: entrada {u.input_tokens}, caché {u.cache_read_input_tokens}, salida {u.output_tokens})")
    for p in problems:
        print("  revisar:", p)
    return out


def check_stop(resp, lesson_id):
    if resp.stop_reason == "refusal":
        raise SystemExit(f"Claude no escribió el guion de {lesson_id} (rechazo: {resp.stop_details}).")
    if resp.stop_reason == "max_tokens":
        raise SystemExit(f"El guion de {lesson_id} quedó incompleto; vuelve a intentarlo.")


def series_name(lesson, lang):
    mod = (lesson.get("module_title_es") or lesson["module_title"]) if lang == "es" else lesson["module_title"]
    return f"{'Nivel' if lang == 'es' else 'Level'} {lesson['level']} · {mod}"


def clean(scene):
    """Quita los campos vacíos y adapta el guion al formato del renderizador."""
    keep = {"number": ("value", "tone"), "quiz": ("answer",)}.get(scene.type, ())
    d = {"type": scene.type}
    for k, v in scene.model_dump().items():
        if k == "type" or k in ("value", "tone", "answer") and k not in keep:
            continue
        if k in keep or v not in ("", [], None):
            d[k] = v
    if scene.type == "compare":
        d["left"] = {"text": d.pop("left_text", "")}
        d["right"] = {"text": d.pop("right_text", "")}
    return d


def check(script):
    """Revisiones automáticas: duración aproximada, números sin llaves, respuestas válidas."""
    issues = []
    words = 0
    for s in script["scenes"]:
        for k in ("say", "reveal_say"):
            txt = s.get(k, "")
            words += len(audio.spoken(txt).split())
            bare = re.sub(r"\{[^{}]*\}", "", txt)
            if re.search(r"[0-9%$/]", bare):
                issues.append(f"escena {s['type']}: hay números o símbolos sin llaves en '{k}'")
        if s["type"] == "quiz" and not (0 <= s.get("answer", -1) < len(s.get("options", []))):
            issues.append("quiz: la respuesta no corresponde a ninguna opción")
        if s["type"] == "point":
            n = len(audio.sentences(s.get("say", "")))
            if n != len(s.get("bullets", [])) + 1:
                issues.append(f"point: {n} frases para {len(s.get('bullets', []))} viñetas (las viñetas no irán sincronizadas)")
    if words < (165 if script.get("lang", "es") == "es" else 180):
        issues.append(f"solo {words} palabras habladas: el video podría durar menos de 1 minuto")
    return issues


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("lesson", help="id de la lección, por ejemplo m30a")
    ap.add_argument("--lang", default="es", choices=["es", "en"])
    ap.add_argument("--format", default="leccion", choices=FORMATS)
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--effort", default="medium", choices=["low", "medium", "high"])
    a = ap.parse_args()
    write(a.lesson, a.lang, a.format, a.model, a.effort)
