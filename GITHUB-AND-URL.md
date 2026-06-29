# Put Long Lost Song on GitHub + get a free URL

## What the URL is (important)

Long Lost Song is a **Mac desktop app**. It runs on each person's computer — it does **not** run inside a website.

Your free URL will be a **landing page** with:

- What the app does
- A **Download** button (zip from GitHub Releases)
- Simple instructions

That is the normal setup for apps like this.

---

## Part 1 — Push to GitHub

### 1. Create a repo on GitHub

1. Go to [github.com/new](https://github.com/new)
2. Name it something like `long-lost-song`
3. Leave it **Public** (required for free GitHub Pages)
4. Do **not** add README / .gitignore (you already have them)
5. Click **Create repository**

### 2. Push your code from Terminal

Replace `YOUR_USERNAME` with your GitHub username:

```bash
cd "/Users/gabrielwallis/Desktop/Long-Lost-Music"

git add .
git status
git commit -m "Long Lost Song — Mac app to find DAW projects by lyrics"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/long-lost-song.git
git push -u origin main
```

If `git remote add` says origin already exists:

```bash
git remote set-url origin https://github.com/YOUR_USERNAME/long-lost-song.git
git push -u origin main
```

**Not uploaded to GitHub (on purpose):**

- `.venv/` — too big; users run `SETUP-FIRST.command`
- `dist/` — upload the zip as a **Release** instead
- `static/videos/*.mov` — 236 MB; too big for git (run `COPY-MEDIA.command` locally)

---

## Part 2 — Upload the Mac zip (for friends to download)

1. On GitHub, open your repo → **Releases** → **Create a new release**
2. Tag: `v1.0.0`
3. Title: `Long Lost Song for Mac`
4. Drag **`dist/Long-Lost-Song-mac.zip`** into **Attach binaries**
5. Click **Publish release**

Copy the release URL — that is your real download link.

---

## Part 3 — Free website URL (GitHub Pages)

### Turn on Pages

1. Repo → **Settings** → **Pages**
2. **Build and deployment** → Source: **Deploy from a branch**
3. Branch: **main** → folder: **/docs** → **Save**

After 1–2 minutes your site is live at:

```
https://YOUR_USERNAME.github.io/long-lost-song/
```

That **is** your free URL.

### Point the download button to your release

Edit `docs/index.html` — replace `YOUR_USERNAME` in the download link with your real username, and push again.

---

## Part 4 — Custom domain (optional, if you get a free one)

If you register a domain (e.g. from a registrar promo):

1. GitHub repo → **Settings** → **Pages** → **Custom domain** → enter `longlostsong.com` (your domain)
2. At your domain registrar, add DNS records GitHub shows you (usually `A` records + `CNAME` for `www`)

GitHub Pages + custom domain is still free; you only pay for the domain name if the registrar charges.

**Truly free URL with zero domain purchase:** use `https://YOUR_USERNAME.github.io/long-lost-song/`

---

## Checklist

- [ ] Repo on GitHub
- [ ] Code pushed (`main` branch)
- [ ] Release with `Long-Lost-Song-mac.zip` attached
- [ ] GitHub Pages enabled (`/docs` folder)
- [ ] `docs/index.html` download link updated
- [ ] Test: open your github.io URL in a browser

---

## For you (developer) after cloning on a new Mac

```bash
SETUP-FIRST.command    # once
COPY-MEDIA.command     # copies indexing video (not in git)
START-APP.command      # run the app
BUILD-APP.command      # build zip for sharing
```
