# Fábrica de videos de Market Lab

Convierte las 107 lecciones del sitio en videos verticales para TikTok, en español y en inglés, con el mismo diseño del sitio.

**De dónde sale cada parte:**
- **Guion:** lo escribe Claude a partir de cada lección.
- **Voz:** Kokoro, un modelo gratuito que corre en tu computadora.
- **Música y efectos:** se generan con código, así que son tuyos y no reciben reclamos de derechos de autor.
- **Video:** lo arma el programa con los colores, las letras y el logo de tu sitio.

```
lección del sitio → guion (Claude) → voz + música → video 1080×1920 + texto para publicar
```

## Instalar (una sola vez)

Necesitas Python 3.10 o más nuevo, Node.js y ffmpeg.

```bash
cd video-factory
pip install -r requirements.txt
bash tools/descargar_modelos.sh
```

Para que Claude escriba los guiones, inicia sesión con tu cuenta de la Consola de Claude (`ant auth login`). Si lo prefieres, usa una clave de API en la variable `ANTHROPIC_API_KEY`.

### En Windows

- **Versión de Python:** usa Python 3.12 o 3.13. Con una versión más nueva, algunas librerías (scipy, onnxruntime) todavía no tienen instalador listo y `pip` falla. Si tienes otra versión, instala la 3.13 desde python.org o con `py install 3.13`, y luego usa `py -3.13` en lugar de `python3`:
  ```powershell
  py -3.13 -m pip install -r requirements.txt
  ```
  ```powershell
  py -3.13 vf.py siguiente --cuantos 1
  ```
- **Descargar las voces:** en lugar de `descargar_modelos.sh`, usa:
  ```powershell
  powershell -ExecutionPolicy Bypass -File tools\descargar_modelos.ps1
  ```
- **Instalar ffmpeg y Node.js:**
  ```powershell
  winget install Gyan.FFmpeg
  ```
  ```powershell
  winget install OpenJS.NodeJS.LTS
  ```
  Al terminar, cierra la terminal y abre otra.

## Uso diario

```bash
python3 vf.py siguiente --cuantos 1
```

Toma la siguiente lección que todavía no tiene video y crea dos videos, uno en español y otro en inglés. Los videos quedan en `out/es/` y `out/en/`. Cada uno viene con:

- `<lección>-<formato>.mp4`: el video.
- `.jpg`: la portada.
- `.txt`: el título, la descripción y los hashtags para publicar.

**Antes de publicar, revisa cada video.** Al subirlo a TikTok:
1. Activa la etiqueta **"Contenido generado por IA"**, porque la voz es sintética.
2. No lo marques como contenido para niños.
3. Usa una cuenta para español y otra para inglés.

Otros comandos:

```bash
python3 vf.py estado                                   # cuántas lecciones ya tienen video
python3 vf.py guion m30a --idioma es --formato quiz    # solo el guion
python3 vf.py video scripts/es/m30a-leccion.json       # solo el video de un guion (puedes editarlo antes)
python3 vf.py video scripts/es/m30a-leccion.json --tema dark   # versión en modo oscuro del sitio
python3 vf.py extraer                                  # vuelve a leer las lecciones si cambias el sitio
```

## Automático en GitHub (todos los días)

El archivo `.github/workflows/daily-videos.yml` (en la raíz del repositorio) crea los videos en los servidores
de GitHub, aunque tu computadora esté apagada:

- Corre todos los días a las **5:17 am, hora del centro de México**, y hace la siguiente lección en español y en inglés.
- Deja los videos, sus portadas y el texto para publicar en **Releases** del repositorio
  (`https://github.com/ermzlpz007-hue/marketlab/releases`). Ojo: el repositorio es público, así que esos videos también.
- Guarda el avance en `data/progress.json` y los guiones en `scripts/`.
- Si algo falla, GitHub te manda un correo.

**Para activarlo (una vez):** en GitHub, entra a **Settings > Secrets and variables > Actions > New repository secret**,
ponle de nombre `ANTHROPIC_API_KEY` y pega tu clave de la Consola de Claude.

**Para correrlo a mano o hacer más videos:** pestaña **Actions > Videos diarios > Run workflow**, y ahí eliges
cuántas lecciones e idiomas.

**Para cambiar la hora:** edita la línea `cron` del archivo (está en hora UTC: México centro es UTC-6).
**Para pausarlo:** Actions > Videos diarios > los tres puntos > Disable workflow.

Cada día cuesta unos US$0.20 de la API de Claude (dos guiones), unos US$6 al mes.

## Formatos

Se turnan solos, para que los videos no se vean repetidos (YouTube y TikTok castigan el contenido en serie):

| Formato | Cómo va |
| --- | --- |
| `leccion` | gancho → el problema → gráfica o cifra → idea clave → pregunta → cierre |
| `quiz` | gancho → pregunta primero → explicación → cifra → idea clave → cierre |
| `mito` | creencia común → mito contra realidad → por qué → cifra → idea clave → cierre |

Todos duran más de un minuto, que es el mínimo para que TikTok pague. Al terminar cada video se muestra cuánto dura.

## Cuánto cuesta

| Parte | Costo |
| --- | --- |
| Voz, música, efectos y video | $0, todo corre en tu computadora |
| Guion con Claude Opus 5.5 | unos US$0.07 a 0.10 por guion. Las 107 lecciones en dos idiomas salen en unos US$15 a 21 |

Si quieres gastar menos, usa `--modelo claude-haiku-5-5`. Es mucho más barato, pero escribe con menos calidad.

Si Claude se niega a escribir un guion, el sistema prueba sola otro modelo de respaldo.

## Cambiar la voz

Las voces están en `tools/render.py`, en `VOICES`. Ahora son `kokoro:em_alex` (español) y `kokoro:am_michael` (inglés).

Otras opciones:
- **Kokoro:** `kokoro:em_santa`, `kokoro:am_onyx`, `kokoro:bm_george` (acento británico).
- **Piper:** `es_MX-ald-medium`, `en_US-ryan-high`.

También puedes cambiar la voz de un solo video con `"voice"` dentro de su guion.

## Cómo se escribe un guion a mano

Los guiones son archivos JSON en `scripts/<idioma>/`. Puedes corregir cualquiera y volver a crear su video. Hay tres marcas especiales:

- `*palabra*`: la resalta en pantalla, como en el sitio.
- `{$8,000|ocho mil pesos}`: en pantalla aparece `$8,000` y la voz dice "ocho mil pesos". Úsala para cualquier número o símbolo dentro de `say`.
- En una escena `point`, la primera frase presenta el título y después va una frase por viñeta. Así cada viñeta aparece justo cuando la voz la menciona.

## Archivos

| Archivo | Qué hace |
| --- | --- |
| `vf.py` | El comando principal |
| `tools/extract_lessons.js` | Lee las lecciones de `../index.html` |
| `tools/write_script.py` | Le pide el guion a Claude y lo revisa |
| `tools/render.py` | Dibuja el video con el diseño del sitio |
| `tools/audio.py` | La voz, la música original y los efectos |
| `tools/preview_frames.py` | Dibuja cuadros sueltos para revisar el diseño rápido |
| `data/lessons.json` | Las 107 lecciones en inglés y en español |
| `data/progress.json` | Qué lecciones ya tienen video |

**Licencias:**
- Kokoro: Apache 2.0, permite uso comercial.
- Letras Inter, Inter Tight y JetBrains Mono: SIL Open Font License.
- Voces de Piper: cada voz tiene su propia licencia. Revísala antes de usarla en videos monetizados.
