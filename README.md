# Market Lab website

**Live site:** https://ermzlpz007-hue.github.io/marketlab/

Market Lab as a normal website: 107 lessons, reviews, exams, a pretend trading desk, real market prices and free university courses, in English and Spanish.

## What's in this folder

| File | What it does |
| --- | --- |
| `index.html` | The whole app |
| `site-shim.js` | Swaps the Claude-only features for browser ones (see below) |
| `config.js` | Website settings: switches Google sign-in and the Coach on |
| `firebase/firestore.rules` | Database rules for Google sign-in: each person can only see and change their own progress |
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
| Saving progress | Saved in each visitor's browser. Clearing browser data erases it. The Backup page makes a code (or a .txt file) to move progress to another device. Once you turn on Google sign-in (see below), visitors can also sign in so their progress follows them to any device. |
| Real prices | Read from `data/prices.json`, updated by the workflow every weekday evening. |
| Read it to me | Uses the browser's built-in voice. |
| The Coach and "Explain it another way" | Off until you set up the Coach server and put its address in `config.js` (see below). Model answers in "explain it" tasks always work. |

## Before you share it publicly: the price data

The prices come from Yahoo Finance's public chart data. Yahoo's terms don't clearly allow showing their prices on a public website, and the popular `yfinance` project describes this data as meant for personal use. Free alternatives such as Alpha Vantage also limit their free data to personal, non-commercial use.

Options:

- Keep the site for yourself, your class or friends, and don't promote it widely.
- Ask the data provider for permission, or use a paid plan that allows public display.
- Turn real prices off: delete `data/prices.json` and the workflow. The Real markets page then says prices couldn't load, and everything else keeps working.

## Turning on Google sign-in

With sign-in on, a **Sign in** button appears at the top of the site. Signing in is optional: anyone can still use Market Lab without an account. People who sign in have their progress saved online with their Google account, so it follows them to any phone, tablet or computer.

It runs on Firebase, Google's service for apps, on the free Spark plan. Spark doesn't take a payment card, so it can't charge you.

Do this with a parent or another adult. You'll be looking after other people's names and email addresses, and in some countries Google's terms need an adult to agree to them.

1. Go to **console.firebase.google.com** and sign in with the Google account that should own the project.
2. Click **Create a project**. Name it `Market Lab`. When asked about Google Analytics, switch it off (Market Lab doesn't use it). Click **Create project**.
3. On the project's home page, click the **Web** button (`</>`) to add a web app. Call it `Market Lab website`, leave **Firebase Hosting** unticked, and click **Register app**. Firebase shows some code containing `const firebaseConfig = { ... }`. Keep that page open.
4. Open `config.js` and replace `firebase: null` with the values from that code, like this (yours will be different):

   ```js
   firebase: {
     apiKey: "AIza...",
     authDomain: "market-lab-1a2b3.firebaseapp.com",
     projectId: "market-lab-1a2b3",
     appId: "1:123456789012:web:abc123def456"
   }
   ```

   These values aren't secret: every website that uses Firebase sends them to its visitors. The database rules in step 7 are what keep everyone's progress private.
5. In Firebase's left menu, open **Authentication** (it may be inside **Build** or **Security**). Click **Get started**, choose **Google**, switch it on, pick your email as the support email, and click **Save**.
6. Still in Authentication, open the **Settings** tab, then **Authorized domains**. Click **Add domain** and add `ermzlpz007-hue.github.io`.
7. In the left menu, open **Firestore Database** (it may be inside **Build** or **Databases & Storage**) and click **Create database**:
   - If you're asked for an edition, keep **Standard**. Keep the database ID as `(default)`.
   - Choose a location near your learners. It can't be changed later.
   - Choose **Start in production mode**, then create it.
   - Open the **Rules** tab (it appears once the database exists). Select everything in the box and delete it, paste in the rules below (on GitHub, the copy button is at the top right of the box), and click **Publish**. The same rules are in `firebase/firestore.rules`.

     ```
     rules_version = '2';

     // Market Lab: database rules for Google sign-in.
     // Each signed-in person can read, save and delete only their own progress,
     // stored at data/users/{their user ID}/progress. Nobody can read anyone else's.
     // Paste this into Firebase: Firestore Database > Rules > Publish.
     service cloud.firestore {
       match /databases/{database}/documents {
         match /data/users/{uid}/{docId} {
           allow read, delete: if request.auth != null && request.auth.uid == uid;
           allow create, update: if request.auth != null && request.auth.uid == uid
             && docId == "progress"
             && request.resource.data.keys().hasOnly(["json", "xp", "updated"])
             && request.resource.data.json is string
             && request.resource.data.json.size() < 900000
             && request.resource.data.xp is number
             && request.resource.data.updated == request.time;
         }
       }
     }
     ```

8. Upload the changed `config.js` to GitHub. About a minute later, the **Sign in** button appears on your site.

### How much it can handle for free

Firebase's free plan allows 50,000 database reads and 20,000 saves a day. Market Lab reads once when a signed-in person opens it, and saves about a second after each change. That's enough for well over a hundred busy learners a day. If a day's free saves ever run out, progress keeps saving in each person's browser and catches up with their account later.

### Looking after people's details

- In Firebase, **Authentication → Users** shows the name and email of everyone who has signed in. Keep them private: don't share them or use them for anything else, like sending messages.
- The sign-in box tells visitors what's kept, says they must be at least 13 (or older in some countries, like 14 in Spain and 16 in Germany), and asks them to confirm their age.
- Visitors can delete their account themselves: **Account → Delete my account** removes their saved progress and their account. If someone asks you to do it for them, delete their user in **Authentication → Users** and their progress in **Firestore Database** (under `data` → `users` → their user ID).
- This is a careful starting point, not legal advice. If Market Lab grows, ask an adult to check the privacy rules where you live (for example GDPR in Europe or COPPA in the US), and consider adding a privacy page.

### If sign-in doesn't work

- **"Google sign-in isn't fully set up on this website yet"**: check steps 5 and 6. The domain must be exactly `ermzlpz007-hue.github.io`.
- **The Account box says progress "couldn't reach your account"**: the database isn't created yet, or its rules weren't published (step 7).
- **Nothing happens on a phone**: the Google window opens as a pop-up or a new tab. If the browser blocks it, allow pop-ups for the site. Google also blocks sign-in inside apps like Instagram or TikTok: open the site in Safari or Chrome instead.
- **No Sign in button at all**: check that `config.js` was uploaded and that its `firebase: { ... }` part has the commas and quotes exactly as Firebase showed them.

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
