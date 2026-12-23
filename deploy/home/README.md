# Run YouTube Buddy on your own PC for ₹0, live at https://youtubebuddy.com

Everything is free and needs no card:

- **Docker Desktop** runs the app on your PC: database, file storage (RustFS), website and AI worker.
- A **Cloudflare Tunnel** connects https://youtubebuddy.com to your PC with HTTPS. You don't open any router ports and you don't need a fixed IP address.
- Your **Firebase Google sign-in** (project `ytbuddy-3`) is already set up in `compose.yaml`.

## The easy way: one line (new laptop, or updating the site)

1. On the laptop, press the Windows key, type `cmd` and press Enter. Paste this line and press Enter:

```bash
powershell -ExecutionPolicy Bypass -c "irm https://api.github.com/repos/kopanathi642/YOUTUBE-BUDDY/contents/deploy/home/SETUP-NEW-SERVER.ps1 -Headers @{Accept='application/vnd.github.raw'} | iex"
```

2. It installs only what is missing (Git, WSL 2, Docker Desktop), makes new passwords, builds the site and starts it. If it asks for a restart, restart, then double-click **YouTube Buddy setup** on your Desktop: it continues where it stopped.
3. Your browser opens Cloudflare once: sign in yourself, click **youtubebuddy.com → Authorize**.
4. When it says **DONE**, open https://youtubebuddy.com and sign in with Google as kumarbhargav642@gmail.com.

To **update** the site later, double-click **YouTube Buddy setup** on your Desktop. It never deletes your database, uploads or passwords. What happened is in `C:\Users\<you>\YB-setup-log.txt` (no passwords in it).

(It is a line to paste, not a file to download, because Windows' Smart App Control refuses downloaded `.bat` and `.ps1` files.)

**A laptop was lost?** First delete the old Cloudflare access: Cloudflare → My Profile → API Tokens → *Cloudflare Tunnel API Token* → ⋯ → Delete. Also sign the lost laptop out of GitHub and Google. Then run the setup on the new laptop and answer **Y** when it offers to delete the old connection.

### Light mode

The setup switches on `compose.light.yaml`, made for a laptop you also use for other things:

| | Light mode | Full mode |
|---|---|---|
| AI models | each downloads on first use (Hindi + English captions and dubbing: about 1 GB) | all of them up front (about 10 GB) |
| Memory of loaded AI models | given back after 10 idle minutes | kept |
| Video and AI jobs | give way to the website | same priority as the website |
| Logs | at most about 30 MB per service | no limit |

- The first use of an AI tool takes longer, because its model downloads then.
- Docker's total share of the laptop is in `C:\Users\<you>\.wslconfig` (the setup writes 6 GB of memory and half the processors, or 4 GB on a laptop with less than 16 GB). Change the numbers there, then restart the laptop.
- For full mode, delete the two `COMPOSE_` lines in `.env`, then `docker compose up -d`.

### Nightly copy (so a lost laptop never means lost data again)

If you say yes, `BACKUP-LIGHT.ps1` saves a copy of the database in your OneDrive every night (folder *YouTube Buddy backups*, newest 14 kept). It holds accounts, projects and plans, **not** the uploaded videos and not `.env`. By hand, or into another folder:

```bash
powershell -ExecutionPolicy Bypass -File BACKUP-LIGHT.ps1 -Dest "E:\YB copies"
```

To put a copy back (also on a new laptop, after the setup has finished), in `YOUTUBE-BUDDY\deploy\home`. This **replaces** everything in the current database:

```bash
docker compose stop web worker
```
```bash
docker cp "C:\Users\<you>\OneDrive\YouTube Buddy backups\db-<date>.dump" youtubebuddy-db-1:/tmp/restore.dump
```
```bash
docker compose exec db pg_restore -U creator -d creator --clean --if-exists --no-owner /tmp/restore.dump
```
```bash
docker compose up -d
```

On a new laptop the encryption key in `.env` is new, so YouTube channels must be connected again.

---

The rest of this page does the same by hand.

## What your PC needs

- Windows 10/11 (64-bit), **8 GB RAM minimum, 16 GB better**, and about **40 GB free disk** in full mode (the AI models alone are about 10 GB) or **20 GB** in light mode.
- It must stay **switched on and connected** while people use the site. Set Windows Settings → System → Power → Sleep to **Never** (plugged in).
- Home broadband is fine. Your upload speed limits how fast people can stream videos.

## One-time setup (about 30–45 minutes, mostly downloads)

### 1. Install the tools (free)
1. **Docker Desktop**: https://www.docker.com/products/docker-desktop/ → install → restart. If it asks for **WSL 2**, accept (it installs itself). Then open Docker Desktop → Settings → General → tick **"Start Docker Desktop when you sign in"**.
2. **Git for Windows**: https://git-scm.com/download/win → install with the default options.

### 2. Move the domain's DNS to Cloudflare (free; this also fixes the current "can't be reached" error)
1. Create a free account at https://dash.cloudflare.com/sign-up. (Use your own email and password. Never share them.)
2. **Add a domain** → `youtubebuddy.com` → choose the **Free** plan → Continue.
3. Cloudflare shows **two nameservers** (for example `xxx.ns.cloudflare.com`). In **BigRock** → your domain → **Name Servers** → replace `dns1–dns4.bigrock.in` with Cloudflare's two → Save.
4. Wait until Cloudflare says the domain is **Active**. This takes minutes to a few hours, and Cloudflare emails you.
5. In Cloudflare → DNS → Records: **delete** any existing `A`, `AAAA` or `CNAME` records for `youtubebuddy.com` and `www`. The tunnel creates the right ones. **Keep** the MX and TXT records.

### 3. Get the app and create its passwords
Open **Command Prompt** (Windows key → type `cmd` → Enter) and run these one at a time:

```bash
git clone https://github.com/kopanathi642/YOUTUBE-BUDDY.git
```
```bash
cd YOUTUBE-BUDDY\deploy\home
```
```bash
docker compose run --rm setup
```
This last command creates `deploy\home\.env` with strong random passwords. **Back this file up** (copy it to a USB drive or private cloud storage): without it you can't open your own database. Never share or upload it.

### 4. Connect the tunnel (still in the same folder)
```bash
docker compose run --rm --no-deps tunnel tunnel login
```
It prints a link: open it, sign in to Cloudflare, click **youtubebuddy.com → Authorize**. The command finishes when it says the certificate was saved.
```bash
docker compose run --rm --no-deps tunnel tunnel create --credentials-file /root/.cloudflared/tunnel.json youtubebuddy
```
```bash
docker compose run --rm --no-deps tunnel tunnel route dns -f youtubebuddy youtubebuddy.com
```
```bash
docker compose run --rm --no-deps tunnel tunnel route dns -f youtubebuddy www.youtubebuddy.com
```
The tunnel's secret files (`cert.pem`, `tunnel.json`) are now in `deploy\home\cloudflared\`. Git ignores them; back them up with `.env`.

### 5. Start everything
```bash
docker compose up -d --build
```
- The first start downloads and builds for 10–30 minutes. Then the worker downloads the free AI models (about 10 GB) and checks each one. Video processing and dubbing start working when that finishes. You can follow it with `docker compose logs -f worker`.
- Open **https://youtubebuddy.com**. Sign in with Google as kumarbhargav642@gmail.com: you get the Pro plan and the Payments admin card.

## Everyday commands (run inside `YOUTUBE-BUDDY\deploy\home`)

| What | Command |
|---|---|
| Start (also runs automatically after a reboot, once Docker Desktop starts) | `docker compose up -d` |
| Stop | `docker compose down` |
| Update to the newest code | `git pull` then `docker compose up -d --build` |
| See what's running | `docker compose ps` |
| See errors | `docker compose logs --tail 100 web` (or `worker`, `tunnel`) |
| Add a free key (Pexels, Pixabay, Google OAuth…) | Open `.env` in Notepad, remove the `#` in front of the line, paste the key after `=`, save, then `docker compose up -d` |

**Never** run `docker compose down -v`: the `-v` deletes the database and every uploaded file.

## Limits to know (honest)

- When the PC is off, asleep or offline, the site is down. Cloudflare shows an error page until the PC is back.
- All files live on this PC. Use the nightly copy above for the database, and keep `.env` somewhere safe yourself. Uploaded videos are not copied anywhere.
- Cloudflare's free plan limits each upload request to 100 MB. The app uploads in 16 MB parts, so big videos still work.
- Cloudflare's free plan isn't designed for heavy video streaming. For the first users and testing it's fine. Once you have many viewers or paying users, move the files to a proper storage service: Cloudflare R2 (10 GB free, but it needs a card) or a paid server. `render.yaml` is ready for that.
- Paid AI is switched off (`AI_*_BUDGET_USD=0`). Only the free models run, at ₹0.
