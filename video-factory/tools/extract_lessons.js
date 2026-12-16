// Saca las lecciones de Market Lab (index.html) a data/lessons.json.
// Uso: node tools/extract_lessons.js ../index.html data/lessons.json
const fs = require("fs"), vm = require("vm");
const [src, dest] = process.argv.slice(2);
const html = fs.readFileSync(src, "utf8");

// Junta el código de los bloques de datos: español (glosario y lecciones) y el contenido principal.
const scripts = [...html.matchAll(/<script([^>]*)>([\s\S]*?)<\/script>/g)];
const byId = id => (scripts.find(m => m[1].includes(`id="${id}"`)) || [])[2] || "";
const main = scripts.find(m => m[2].includes("/* ================= CONTENT ================= */"))[2];
const content = main.slice(main.indexOf("/* ================= CONTENT"), main.indexOf("/* ================= STATE"));
const code = [byId("i18n-es-ui"), byId("i18n-es-glossary"), byId("i18n-es-lessons"), content,
  "globalThis.__out = {MODULES, LEVELS, GLOSSARY, ES_GLOSSARY: typeof ES_GLOSSARY!=='undefined'?ES_GLOSSARY:{}, ES_LESSONS, ALT_Q, ALT_ES, ES_UI: typeof ES_UI!=='undefined'?ES_UI:{}};"].join("\n;\n");
const ctx = { console };
vm.createContext(ctx);
vm.runInContext(code, ctx);
const D = ctx.__out;

const strip = h => String(h || "").replace(/<\/b><span>/g, ": ")
  .replace(/<br\s*\/?>/g, "\n").replace(/<\/(p|li|div)>/g, "\n").replace(/<li>/g, "• ")
  .replace(/<[^>]+>/g, "").replace(/&nbsp;/g, " ").replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">")
  .replace(/[ \t]+/g, " ").replace(/\n\s*\n+/g, "\n").trim();
const tx = v => (v && typeof v === "object" && !Array.isArray(v)) ? (v.en ?? v.es ?? "") : (v ?? "");
const q = c => c && { q: strip(tx(c.q)), options: (c.options || []).map(o => strip(tx(o))), answer: c.answer ?? 0, why: strip(tx(c.why)) };

const lessons = [];
for (const m of D.MODULES) for (const l of m.lessons) {
  const es = D.ES_LESSONS[l.id];
  const esCheck = es && es.check && { ...q(es.check), answer: l.check?.answer ?? 0 };
  lessons.push({
    id: l.id, module: m.id, module_title: tx(m.title), level: m.level || 1, title: tx(l.title),
    module_title_es: D.ES_UI[tx(m.title)] || null, title_es: D.ES_UI[tx(l.title)] || null,
    en: { cards: l.cards.map(c => ({ h: strip(tx(c.h)), text: strip(tx(c.p)) })), check: q(l.check),
          alt: q(l.alt || (D.ALT_Q[l.id] && { ...D.ALT_Q[l.id], answer: 0 })) },
    es: es ? { cards: es.cards.map(c => ({ h: strip(c.h), text: strip(c.p) })), check: esCheck,
               alt: q(es.alt ? { ...es.alt, answer: 0 } : (D.ALT_ES[l.id] && { ...D.ALT_ES[l.id], answer: 0 })) } : null,
  });
}
const glossary = (D.GLOSSARY || []).map(([term, def]) => ({ term, def, es: (D.ES_GLOSSARY || {})[term] || null }));
fs.writeFileSync(dest, JSON.stringify({ levels: D.LEVELS, lessons, glossary, es_glossary: D.ES_GLOSSARY }, null, 1));
console.log(`${lessons.length} lecciones (${lessons.filter(l => l.es).length} con español), ${glossary.length} términos de glosario -> ${dest}`);
