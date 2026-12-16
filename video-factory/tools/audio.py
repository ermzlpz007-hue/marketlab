"""Audio de los videos: voz (Piper), música original y efectos de sonido.

Toda la música y los efectos se generan aquí con matemáticas, no se descargan de ningún
sitio, así que son 100 % tuyos y no pueden recibir reclamos de derechos de autor.
"""
import hashlib
import os
import re
import warnings

import numpy as np
from scipy.signal import butter, sosfilt

SR = 44100
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------------------------------------------------------- voz

_voices = {}


def _voice(name):
    if name not in _voices:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            from piper_tts import PiperVoice
        _voices[name] = PiperVoice.load(os.path.join(ROOT, "assets", "voices", name + ".onnx"))
    return _voices[name]


_kokoro = None


def _kokoro_say(text, voice, speed):
    """Kokoro (modelo abierto, licencia Apache 2.0): más natural que Piper."""
    global _kokoro
    if _kokoro is None:
        from kokoro_onnx import Kokoro
        d = os.path.join(ROOT, "assets", "kokoro")
        _kokoro = Kokoro(os.path.join(d, "kokoro-v1.0.onnx"), os.path.join(d, "voices-v1.0.bin"))
    lang = {"e": "es-419", "a": "en-us", "b": "en-gb"}[voice[0]]   # es-419: pronunciación latinoamericana
    a, sr = _kokoro.create(text, voice=voice, speed=speed, lang=lang)
    return a.astype(np.float32), sr


def _piper_say(text, voice, speed):
    from piper_tts import SynthesisConfig
    chunks = list(_voice(voice).synthesize(text, SynthesisConfig(length_scale=1 / speed)))
    return np.concatenate([c.audio_float_array for c in chunks]).astype(np.float32), chunks[0].sample_rate


def speak(text, voice="kokoro:em_alex", speed=1.0):
    """Devuelve la voz de `text` como audio float32 a 44.1 kHz. Se guarda en caché.
    `voice` es "kokoro:<voz>" (por ejemplo kokoro:em_alex) o el nombre de una voz de Piper."""
    key = hashlib.sha1(f"{voice}|{speed}|{text}".encode()).hexdigest()[:16]
    cache = os.path.join(ROOT, "out", ".cache", "tts", key + ".npy")
    if os.path.exists(cache):
        return np.load(cache)
    if voice.startswith("kokoro:"):
        a, sr = _kokoro_say(text, voice.split(":", 1)[1], speed)
    else:
        a, sr = _piper_say(text, voice, speed)
    a = _trim(a, sr)
    out = np.interp(np.arange(int(len(a) * SR / sr)) * sr / SR, np.arange(len(a)), a).astype(np.float32)
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    np.save(cache, out)
    return out


def _trim(a, sr, thr=0.01):
    idx = np.where(np.abs(a) > thr)[0]
    if len(idx) == 0:
        return a
    s = max(0, idx[0] - int(0.02 * sr))
    e = min(len(a), idx[-1] + int(0.06 * sr))
    return a[s:e]


# ---------------------------------------------------------------- helpers

def _lp(x, hz, order=2):
    return sosfilt(butter(order, hz, "low", fs=SR, output="sos"), x)


def _hp(x, hz, order=2):
    return sosfilt(butter(order, hz, "high", fs=SR, output="sos"), x)


def _bp(x, lo, hi, order=2):
    return sosfilt(butter(order, [lo, hi], "band", fs=SR, output="sos"), x)


def _t(sec):
    return np.arange(int(sec * SR)) / SR


def add(buf, clip, at, gain=1.0):
    i = int(at * SR)
    if i >= len(buf) or i < 0:
        return
    n = min(len(clip), len(buf) - i)
    buf[i:i + n] += clip[:n] * gain


def midi(n):
    return 440.0 * 2 ** ((n - 69) / 12)


# ---------------------------------------------------------------- efectos

def sfx(kind, rng=None):
    rng = rng or np.random.default_rng(1)
    if kind == "whoosh":
        t = _t(0.42)
        noise = rng.standard_normal(len(t))
        env = np.sin(np.pi * np.clip(t / 0.42, 0, 1)) ** 2
        # barrido: mezcla de dos filtros para simular que el sonido "pasa"
        a = _bp(noise, 300, 1200) * (1 - t / 0.42) + _bp(noise, 1500, 6000) * (t / 0.42)
        return (a * env * 0.35).astype(np.float32)
    if kind == "pop":
        t = _t(0.12)
        f = 520 + 500 * (t / 0.12)
        return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 38) * 0.35).astype(np.float32)
    if kind == "tick":
        t = _t(0.05)
        return (np.sin(2 * np.pi * 1900 * t) * np.exp(-t * 120) * 0.35).astype(np.float32)
    if kind == "ding":
        t = _t(0.9)
        a = sum(np.sin(2 * np.pi * f * t) * g for f, g in ((1318.5, 1), (1975.5, 0.45), (2637, 0.2)))
        return (a * np.exp(-t * 5) * 0.22).astype(np.float32)
    if kind == "riser":
        t = _t(0.8)
        f = 200 + 900 * (t / 0.8) ** 2
        a = np.sin(2 * np.pi * np.cumsum(f) / SR) * (t / 0.8) ** 2 * 0.12
        return a.astype(np.float32)
    raise ValueError(kind)


# ---------------------------------------------------------------- música

PROGRESSIONS = [
    # acordes en notas MIDI (estilo lo-fi suave, acordes de séptima)
    [[53, 57, 60, 64], [52, 55, 59, 62], [50, 53, 57, 60], [48, 52, 55, 59]],   # Fmaj7 Em7 Dm7 Cmaj7
    [[57, 60, 64, 67], [53, 57, 60, 64], [48, 52, 55, 59], [55, 59, 62, 65]],   # Am7 Fmaj7 Cmaj7 G7
    [[50, 53, 57, 60], [55, 59, 62, 65], [48, 52, 55, 59], [45, 48, 52, 55]],   # Dm7 G7 Cmaj7 Am7
]


def music(seconds, seed=0, bpm=84):
    """Pista lo-fi original: acordes suaves, piano eléctrico, bombo, caja y ruido de vinilo."""
    rng = np.random.default_rng(seed)
    prog = PROGRESSIONS[seed % len(PROGRESSIONS)]
    beat = 60 / bpm
    bar = beat * 4
    n = int(seconds * SR) + SR
    out = np.zeros(n, np.float32)

    # colchón de acordes
    pad = np.zeros(n)
    nbars = int(seconds / bar) + 2
    for b in range(nbars):
        chord = prog[b % len(prog)]
        t = _t(bar + 0.6)
        env = np.minimum(1, t / 0.5) * np.minimum(1, (bar + 0.6 - t) / 0.6)
        tone = sum(np.sin(2 * np.pi * midi(m) * t * (1 + d)) for m in chord for d in (-0.002, 0.002))
        add(pad, tone * env * 0.05, b * bar)
    out += _lp(pad, 1200).astype(np.float32)

    # piano eléctrico: acorde en tiempos 1 y 3 (y a veces 2 y medio)
    keys = np.zeros(n)
    for b in range(nbars):
        chord = prog[b % len(prog)]
        hits = [0, 2] + ([1.5] if rng.random() < 0.5 else [])
        for h in hits:
            t = _t(1.6)
            env = np.exp(-t * 2.8)
            tone = sum(np.sin(2 * np.pi * midi(m + 12) * t) + 0.3 * np.sin(4 * np.pi * midi(m + 12) * t) for m in chord)
            add(keys, tone * env * 0.035 * (0.8 + 0.4 * rng.random()), b * bar + h * beat + rng.normal(0, 0.008))
    out += _lp(keys, 2500).astype(np.float32)

    # batería suave
    drums = np.zeros(n)
    t = _t(0.35)
    kick = np.sin(2 * np.pi * np.cumsum(50 + 90 * np.exp(-t * 30)) / SR) * np.exp(-t * 9)
    tn = _t(0.25)
    snare = _bp(rng.standard_normal(len(tn)), 1200, 5000) * np.exp(-tn * 22)
    th = _t(0.06)
    hat = _hp(rng.standard_normal(len(th)), 7000) * np.exp(-th * 70)
    for b in range(nbars):
        s = b * bar
        add(drums, kick, s, 0.5)
        add(drums, kick, s + 2.5 * beat, 0.4)
        add(drums, snare, s + beat, 0.16)
        add(drums, snare, s + 3 * beat, 0.16)
        for e in range(8):
            add(drums, hat, s + e * beat / 2 + (0.03 if e % 2 else 0), 0.05 if e % 2 else 0.08)
    out += _lp(drums, 6000).astype(np.float32)

    # vinilo
    crackle = np.zeros(n)
    clicks = rng.integers(0, n, int(seconds * 6))
    crackle[clicks] = rng.uniform(-0.15, 0.15, len(clicks))
    out += (_lp(crackle, 4000) + _lp(rng.standard_normal(n) * 0.004, 3000)).astype(np.float32)

    # entrada y salida suaves
    fade = int(1.5 * SR)
    out[:fade] *= np.linspace(0, 1, fade)
    end = int(seconds * SR)
    out[end - fade:end] *= np.linspace(1, 0, fade)
    out[end:] = 0
    return out[:end] / (np.max(np.abs(out[:end])) + 1e-9) * 0.9


def duck(music_track, voice_track, low=0.12, high=0.32):
    """Baja la música mientras se oye la voz y la sube en los silencios."""
    env = np.abs(voice_track)
    win = int(0.25 * SR)
    env = np.convolve(env, np.ones(win) / win, mode="same")
    talking = np.clip(env / 0.02, 0, 1)
    talking = np.convolve(talking, np.ones(win) / win, mode="same")
    return music_track * (high - (high - low) * talking)


def write_wav(path, x):
    import wave
    x = np.clip(x, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


# ---------------------------------------------------------------- texto hablado vs. texto en pantalla

_BRACE = re.compile(r"\{([^|{}]*)\|([^{}]*)\}")


def spoken(text):
    """'{$40|cuarenta dólares}' -> 'cuarenta dólares'; también quita los * de énfasis."""
    return _BRACE.sub(lambda m: m.group(2), text).replace("*", "")


def units(text):
    """Como _units, pero pega la puntuación suelta ('$800' + '.') a la palabra anterior."""
    out, lead = [], ""
    for u in _units(text):
        if out and re.fullmatch(r"[.,;:?!…»)\]\"”]+", u[0]):
            prev = out[-1]
            out[-1] = (prev[0] + u[0], prev[1] + 4, prev[2])
        elif re.fullmatch(r"[¿¡«(\[\"“]+", u[0]):
            lead += u[0]          # signos de apertura sueltos: se pegan a la palabra siguiente
        else:
            out.append((lead + u[0], u[1], u[2]))
            lead = ""
    return out


def _units(text):
    """Divide una frase en palabras para subtítulos: [(texto_en_pantalla, peso_de_tiempo, énfasis)]."""
    out = []
    pos = 0
    for m in _BRACE.finditer(text):
        out += _plain_units(text[pos:m.start()])
        disp = m.group(1).split()
        sp = len(m.group(2))
        for d in disp:
            out.append((d.replace("*", ""), sp / max(1, len(disp)) + 2, "*" in d))
        pos = m.end()
    out += _plain_units(text[pos:])
    return out


def _plain_units(s):
    res = []
    emph = False
    for tok in re.split(r"(\*)", s):
        if tok == "*":
            emph = not emph
            continue
        for w in tok.split():
            res.append((w, len(w) + 2 + (4 if w[-1] in ".,;:?!" else 0), emph))
    return res


def sentences(text):
    parts = re.split(r"(?<=[.!?…])\s+(?=[¿¡A-ZÁÉÍÓÚÑ0-9{*\"“])", text.strip())
    return [p for p in parts if p.strip()]
