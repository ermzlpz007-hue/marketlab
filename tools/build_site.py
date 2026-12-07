#!/usr/bin/env python3
"""Turn the Claude artifact version of Market Lab into a normal website page.

Usage: python3 tools/build_site.py path/to/market-lab.html index.html

What it changes:
- wraps the page in a full HTML document (the artifact viewer normally adds this)
- loads site-shim.js first, which swaps Claude-only features for browser ones
- reads real prices from data/prices.json instead of Claude's database
- rewords the few sentences that talk about Claude accounts
- adds optional Google sign-in (site-shim.js does the work; config.js switches it on)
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

# Google sign-in: progress saves to a Google account instead of a Claude account
for old, new in [("Claude account", "Google account"), ("cuenta de Claude", "cuenta de Google")]:
    if old not in s:
        sys.exit(f"Expected to find {old!r}")
    s = s.replace(old, new)
# a "Sign in" button in the top bar; site-shim.js shows it when config.js has Firebase settings
rep('<button class="icon-btn" id="open-settings"',
    '<button class="icon-btn" id="auth-btn" type="button" hidden data-en="Sign in">Sign in</button>\n    <button class="icon-btn" id="open-settings"')
rep('oneRow(".brand, #nav a, #xpchip, #lang-btn, #open-settings")', 'oneRow(".brand, #nav a, #xpchip, #lang-btn, #auth-btn, #open-settings")')
rep('oneRow(".brand, #menu-btn, #xpchip, #lang-btn, #open-settings")', 'oneRow(".brand, #menu-btn, #xpchip, #lang-btn, #auth-btn, #open-settings")')
rep('const ES_UI = {\n', 'const ES_UI = {\n"Sign in":"Iniciar sesión","Account":"Cuenta","Sign in with Google":"Inicia sesión con Google","Your account":"Tu cuenta",\n'
    '"to keep your progress on all your devices, or to bring it here from another one.":"para tener tu progreso en todos tus dispositivos, o para traerlo aquí desde otro.",\n')
# on phones the button moves into the Menu panel, like the language button
rep('.top.tiny.menu-open #lang-btn{display:inline-flex}',
    '.top.tiny.menu-open #lang-btn{display:inline-flex}\n.top.tiny #auth-btn{display:none;order:11}\n.top.tiny.menu-open #auth-btn{display:inline-flex}')
rep('if(e.target.closest("#nav a, #lang-btn, #open-settings")) setMenu(false);',
    'if(e.target.closest("#nav a, #lang-btn, #auth-btn, #open-settings")) setMenu(false);')
# if the database refuses a save (for example, its rules aren't set up), keep saving in the browser
rep('["invalid_argument","not_granted","capability_disabled","capability_removed","revoked","transform_error"]',
    '["invalid_argument","not_granted","capability_disabled","capability_removed","revoked","transform_error","permission-denied","unauthenticated","invalid-argument"]')
# changes made while a save was on its way get saved too, instead of waiting for the next change
rep('  try{ await dbRef.set(JSON.parse(JSON.stringify(S))); }\n',
    '  try{ await dbRef.set(JSON.parse(JSON.stringify(S))); if(dirty){ clearTimeout(saveTimer); saveTimer=setTimeout(flush, document.visibilityState==="hidden"?0:900); } }\n')
# progress loaded from the account is copied to the browser too, so the browser copy is never behind
rep('applySettings(); loaded=true; }', 'applySettings(); loaded=true; try{ localStorage.setItem("marketlab", JSON.stringify(S)); }catch(e){} }')
# save straight away when the page is hidden (switching apps on a phone), and let site-shim.js
# save right before signing out, or stop saving before an account is deleted
rep('  }catch(e){ console.warn("cloud save unavailable", e); dbRef=null; setStore("browser"); }\n})();\n',
    '  }catch(e){ console.warn("cloud save unavailable", e); dbRef=null; setStore("browser"); }\n})();\n'
    'document.addEventListener("visibilitychange",()=>{ if(document.visibilityState==="hidden" && dirty && dbRef){ clearTimeout(saveTimer); flush(); } });\n'
    'window.siteProgress = {\n'
    '  kind: ()=>storeKind,\n'
    '  async saveNow(){ try{ localStorage.setItem("marketlab", JSON.stringify(S)); }catch(e){} if(!dbRef) return false; clearTimeout(saveTimer); for(let i=0; saving && i<100; i++) await new Promise(r=>setTimeout(r,50)); if(saving) return false; dirty=true; await flush(); return !!dbRef && !dirty; },\n'
    '  stop(){ clearTimeout(saveTimer); dbRef=null; }\n'
    '};\n')
# "Sign in with Google" where Market Lab talks about saving progress (only once sign-in is set up)
rep('    <p class="small muted">${saveNote()}</p>\n    <p class="small muted">Market Lab is for learning. Nothing here is advice about real investments.</p>',
    '    <p class="small muted">${saveNote()}</p>${window.siteAccount&&siteAccount.state==="out"?`\n    <p class="small muted"><button class="linkbtn" type="button" data-signin>Sign in with Google</button> to keep your progress on all your devices, or to bring it here from another one.</p>`:""}\n    <p class="small muted">Market Lab is for learning. Nothing here is advice about real investments.</p>')
rep('<a class="btn quiet" href="#backup" style="text-decoration:none">Back up now</a></div>`;',
    '<div class="row" style="gap:8px">${window.siteAccount&&siteAccount.state==="out"?`<button class="btn quiet" type="button" data-signin>Sign in with Google</button>`:""}<a class="btn quiet" href="#backup" style="text-decoration:none">Back up now</a></div></div>`;')
rep('<a class="btn quiet small" href="#backup" id="to-backup" style="justify-self:start;text-decoration:none">Back up or restore</a></div>',
    '${window.siteAccount&&siteAccount.state?`<button class="btn quiet small" type="button" data-signin style="justify-self:start">${siteAccount.state==="in"?"Your account":"Sign in with Google"}</button>`:""}<a class="btn quiet small" href="#backup" id="to-backup" style="justify-self:start;text-decoration:none">Back up or restore</a></div>')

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
