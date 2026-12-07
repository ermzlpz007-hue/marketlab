# Market Lab Coach server

The website can't hold an AI key, because anyone could read it from the page. This small server holds the key and passes the Coach's questions to Claude, streaming each answer back as it's written. It runs for free on Cloudflare Workers.

**Do this with a parent or another adult.** It needs an Anthropic account with a payment card, and that account belongs to whoever creates it.

## What it costs

- **Cloudflare Workers:** free for this, up to 100,000 requests a day.
- **Claude:** you pay Anthropic per answer. With the default model (Claude Opus 5.5), a typical Coach answer costs roughly 1 to 2 US cents, so about $1 to $2 per 100 questions. Long chats cost more.
- **Cheaper option:** set `MODEL` to `claude-haiku-5-5`. Answers are a bit simpler, but cost roughly 40 times less.

## Step 1: get a Claude API key (adult)

1. Go to console.anthropic.com, create an account and add a payment method.
2. **Set a spending limit** under Settings → Limits, for example $5 a month. This is the most important safety step: whatever happens, the bill can't go above it.
3. Under API Keys, create a key and copy it. It starts with `sk-ant-`. Keep it secret: never put it in the website files or send it in a chat.

## Step 2: put the server on Cloudflare (no programming tools needed)

1. Make a free account at cloudflare.com.
2. Go to **Workers & Pages → Create → Worker**. Name it `market-lab-coach` and click **Deploy**. It starts as a "Hello World" example.
3. Click **Edit code**. Delete everything in the editor, paste in the whole of `dist/worker.js` from this folder, and click **Deploy**.
4. Go to the Worker's **Settings → Variables and Secrets** and add:
   - `ANTHROPIC_API_KEY`, type **Secret**, value: your key from step 1.
   - `ALLOWED_ORIGINS`, type **Text**, value: `https://ermzlpz007-hue.github.io`. Use your site's address without the `/market-lab` part, and separate several addresses with commas.
   - Optional: `MODEL`, type **Text**, value `claude-haiku-5-5` for the cheaper model.
5. Copy the Worker's address from its overview page. It looks like `https://market-lab-coach.your-name.workers.dev`.

## Step 3: switch the Coach on in the website

Open `config.js` in the website files, paste the address in, and upload the changed file to GitHub:

```js
window.SITE = {
  coachUrl: "https://market-lab-coach.your-name.workers.dev"
};
```

Reload the website. "Coach" appears in the menu, along with the "Explain it another way" button on lesson cards and Coach feedback in "explain it in your own words" tasks.

## Optional: set it up from the command line instead

This way also turns on the built-in limit of 6 questions per minute per visitor, which is in `wrangler.toml`.

```bash
npm install
```

```bash
npx wrangler login
```

```bash
npx wrangler secret put ANTHROPIC_API_KEY
```

```bash
npx wrangler deploy
```

Edit `ALLOWED_ORIGINS` and `MODEL` in `wrangler.toml` first if needed.

## How it protects you

- The API key stays on Cloudflare. The website only knows the server's address.
- Only websites listed in `ALLOWED_ORIGINS` can use it from a browser. This doesn't stop every misuse (programs can pretend to be your site), which is why the **spending limit** in step 1 matters.
- Each request is capped: at most 16 chat messages, 24,000 characters in, and a short answer out.
- The server adds its own rules: Claude only helps with money and markets, never tells anyone which real investments to buy, and never asks for personal details.
- If Claude declines a question, the server retries it on the model Anthropic recommends for that case. This is Anthropic's "fallbacks" feature, and it's on by default. Claude Haiku has no fallback.
- The server doesn't save or log anyone's questions. Anthropic processes them under its API terms.

## Files

| File | What it is |
| --- | --- |
| `src/index.js` | The server's code, using Anthropic's official SDK |
| `dist/worker.js` | The same code with the SDK packed in, ready to paste into the Cloudflare dashboard |
| `wrangler.toml` | Settings for the command-line setup |
| `package.json` | The packages it uses. `npm run build:dashboard` rebuilds `dist/worker.js` after editing `src/index.js` |
