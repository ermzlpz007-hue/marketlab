#!/usr/bin/env python3
"""Turn the Claude artifact version of Market Lab into a normal website page.

Usage: python3 tools/build_site.py path/to/market-lab.html index.html

What it changes:
- wraps the page in a full HTML document (the artifact viewer normally adds this)
- loads site-shim.js first, which swaps Claude-only features for browser ones
- reads real prices from data/prices.json instead of Claude's database
- rewords the few sentences that talk about Claude accounts
"""
import sys

src, dest = sys.argv[1], sys.argv[2]
s = open(src, encoding="utf-8").read()


def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        sys.exit(f"Expected {count} match(es), found {n}: {old[:70]!r}")
    s = s.replace(old, new)


# real prices from the website's own file
rep('let db=null; try{ db = await window.claude?.use?.("db"); }catch(e){}\n  if(!db){ REAL.status="unavailable"',
    'let db=null; try{ db = window.siteRealDb ? await window.siteRealDb() : await window.claude?.use?.("db"); }catch(e){}\n  if(!db){ REAL.status="unavailable"')
# wording that only makes sense inside Claude
rep("Real prices are saved in Market Lab's database, which works when you open Market Lab inside Claude while signed in. The rest of Market Lab still works.",
    "Real prices couldn't load. Check your internet connection and reload the page. The rest of Market Lab still works.", 2)
rep("Los precios reales se guardan en la base de datos de Market Lab, que funciona cuando abres Market Lab dentro de Claude con tu sesión iniciada. El resto de Market Lab sigue funcionando.",
    "No se han podido cargar los precios reales. Revisa tu conexión a internet y vuelve a cargar la página. El resto de Market Lab sigue funcionando.")
rep("plus a real-price practice account. Needs you to be signed in to Claude.", "plus a real-price practice account.", 2)
rep("más una cuenta de práctica con precios reales. Necesitas tener la sesión iniciada en Claude.", "más una cuenta de práctica con precios reales.")

# the Coach: on the website it runs on the site owner's server, not on the visitor's Claude account
COACH_TEXT = {
    "This asks Claude to explain the card a different way. It uses a little of <b>your own</b> Claude usage, and the first time Claude asks for your permission.":
        ("This asks the Coach, an AI, to explain the card a different way.",
         "Esto le pide al tutor, una IA, que explique la tarjeta de otra forma."),
    "<li>The coach is Claude, the same AI as in the Claude app.</li>":
        ("<li>The coach is an AI called Claude, made by Anthropic.</li>",
         "El tutor es una IA llamada Claude, creada por Anthropic."),
    "<li>Each question uses a little of <b>your own</b> Claude usage, like sending a message in a chat.</li>":
        ("<li>Your questions are sent to Claude so it can answer. Don't share personal details like your full name, address or passwords.</li>",
         "Tus preguntas se envían a Claude para que pueda responder. No compartas datos personales como tu nombre completo, tu dirección o contraseñas."),
    "<li>The first time, Claude asks for your permission. If you say no, everything else in Market Lab still works.</li>":
        ("<li>AI can make mistakes. If something sounds wrong, check it in the lessons or ask a trusted adult.</li>",
         "La IA puede equivocarse. Si algo te parece raro, compruébalo en las lecciones o pregunta a un adulto de confianza."),
}
es_entries = []
for old, (new_en, new_es) in COACH_TEXT.items():
    rep(old, new_en)
    plain_en = new_en.replace("<li>", "").replace("</li>", "")
    es_entries.append('"%s":"%s",' % (plain_en.replace('"', '\\"'), new_es.replace('"', '\\"')))
rep('const ES_UI = {\n', 'const ES_UI = {\n' + "\n".join(es_entries) + "\n")
# the "explain it in your own words" check is written in both languages in place
rep('T("This asks Claude to read your answer. It uses a little of <b>your own</b> Claude usage, and the first time Claude asks for your permission.","Esto le pide a Claude que lea tu respuesta. Usa un poco de <b>tu propio</b> uso de Claude, y la primera vez Claude te pide permiso.")',
    'T("This sends your answer to the Coach, an AI, for feedback. Don\'t include personal details like your full name or address.","Esto envía tu respuesta al tutor, una IA, para que te dé su opinión. No incluyas datos personales como tu nombre completo o tu dirección.")')

# the <title> and meta tag the artifact page carried go into the real <head>
title = "<title>Market Lab</title>\n"
rep(title, "")
s = s.replace('<meta name="claude:viewport-fit-sides" content="cover">\n', "", 1)

head = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Market Lab</title>
<meta name="description" content="Learn how money and markets work, one small step at a time. Free lessons, a pretend trading desk and real prices, in English and Spanish.">
<meta name="theme-color" content="#EEEEEB" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#141413" media="(prefers-color-scheme: dark)">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='7' fill='%23111110'/%3E%3Cpath d='M6 23L13 14L18 18L26 8' fill='none' stroke='%23FAFAF7' stroke-width='3' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E">
<style>:root{color-scheme:light;padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}body{margin:0}img{max-width:100%}[hidden]{display:none!important}</style>
<script src="config.js"></script>
<script src="site-shim.js"></script>
</head>
<body>
"""
open(dest, "w", encoding="utf-8").write(head + s + "\n</body>\n</html>\n")
print(f"Built {dest} ({len(head + s) // 1024} KB)")
