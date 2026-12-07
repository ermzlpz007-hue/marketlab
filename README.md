# Market Lab website

**Live site:** https://ermzlpz007-hue.github.io/marketlab/

Market Lab as a normal website: 107 lessons, reviews, exams, a pretend trading desk, real market prices and free university courses, in English and Spanish.

## What's in this folder

| File | What it does |
| --- | --- |
| `index.html` | The whole app |
| `site-shim.js` | Swaps the Claude-only features for browser ones (see below) |
| `config.js` | Website settings: put your Coach server's address here to switch the Coach on |
| `coach-server/` | The small server that lets the Coach talk to Claude (see its README) |
| `data/prices.json` | Real closing prices for 38 markets, read by the Real markets page |
| `.github/workflows/update-prices.yml` | Updates `data/prices.json` every weekday evening |
| `tools/fetch_real.py` | Downloads the prices (used by the workflow) |
| `tools/build_prices.py` | Packs them into `data/prices.json` |
| `tools/build_site.py` | Rebuilds `index.html` from the Claude version after changes |
| `.nojekyll` | Tells GitHub Pages to serve the files as they are |

## Put it online with GitHub Pages (free)

You need a GitHub account (GitHub requires you to be 13 or older).

1. On github.com, click **New repository**. Name it, for example, `market-lab`. Choose **Public**, then **Create repository**.
2. Click **uploading an existing file** and drag in everything from this folder. The hidden `.github` and `.nojekyll` items must be included: on a Mac press Cmd+Shift+. in Finder to show them, or upload the zip and unpack it with GitHub Desktop. Click **Commit changes**.
3. Go to **Settings → Pages**. Under **Build and deployment**, choose **Deploy from a branch**, branch **main**, folder **/ (root)**, then **Save**.
4. Go to **Settings → Actions → General → Workflow permissions**, choose **Read and write permissions**, then **Save**. This lets the daily price update save its file.
5. After a minute or two your site is at `https://YOUR-USERNAME.github.io/market-lab/`.
6. Optional: on the **Actions** tab, open **Update real prices** and press **Run workflow** to test the price update.

A custom address like `marketlab.com` costs about $10 to $15 a year from a domain seller. Ask a parent before buying one, then follow GitHub's guide "Managing a custom domain for your GitHub Pages site".

## What works differently from the Claude version

| Feature | On this website |
| --- | --- |
| Saving progress | Saved in each visitor's browser. Clearing browser data erases it. The Backup page makes a code (or a .txt file) to move progress to another device. |
| Real prices | Read from `data/prices.json`, updated by the workflow every weekday evening. |
| Read it to me | Uses the browser's built-in voice. |
| The Coach and "Explain it another way" | Off until you set up the Coach server and put its address in `config.js` (see below). Model answers in "explain it" tasks always work. |

## Before you share it publicly: the price data

The prices come from Yahoo Finance's public chart data. Yahoo's terms don't clearly allow showing their prices on a public website, and the popular `yfinance` project describes this data as meant for personal use. Free alternatives such as Alpha Vantage also limit their free data to personal, non-commercial use.

Options:

- Keep the site for yourself, your class or friends, and don't promote it widely.
- Ask the data provider for permission, or use a paid plan that allows public display.
- Turn real prices off: delete `data/prices.json` and the workflow. The Real markets page then says prices couldn't load, and everything else keeps working.

## Turning on the Coach

The Coach needs Claude, and the key for it must never go in the website files, because anyone could read it. The `coach-server` folder holds a small server that keeps the key safe. It runs free on Cloudflare; the Claude answers cost roughly 1 to 2 US cents each with the default model, or about 40 times less with Claude Haiku. Set it up with an adult, following `coach-server/README.md`:

1. Get a Claude API key at console.anthropic.com and **set a monthly spending limit**.
2. Paste `coach-server/dist/worker.js` into a new Cloudflare Worker, and add the key and your site's address as settings.
3. Put the Worker's address in `config.js` and upload that file.

## Updating the site after changes in Claude

When the Claude version of Market Lab changes, rebuild the page from its HTML file and upload the new `index.html`:

```bash
python3 tools/build_site.py path/to/market-lab.html index.html
```
