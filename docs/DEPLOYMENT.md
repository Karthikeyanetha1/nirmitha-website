# Putting the website on the internet

**Status:** the steps below are standard but were **not tested on a live server** while building. Test everything after deploying (checklist at the end).

## What you need
1. A **domain name** (for example from any domain registrar).
2. A place to run it. This site stores its data in a **database file and uploaded pictures on disk**, so the host must have a **persistent disk**. Hosts that wipe their disk on every restart (many free plans) will lose enquiries and uploads.
   - Recommended: a small **Linux VPS** (Ubuntu) from any provider. 1 GB of memory is enough.
   - Or a platform that offers a persistent volume. Check that before choosing.
3. HTTPS. The steps below use **Caddy**, which gets and renews the certificate automatically.

## Steps on an Ubuntu VPS
1. Point your domain's A record at the server's IP address.
2. Copy the project folder to the server (for example `/srv/nirmitha`). Do **not** copy a `.env`, `instance` or `backups` folder from your PC unless you mean to carry over your data.
3. Install and prepare:
   ```
   sudo apt update && sudo apt install -y python3-venv caddy
   cd /srv/nirmitha
   python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   cp .env.example .env
   ```
4. Edit `.env`:
   ```
   NIRMITHA_SITE_URL=https://yourdomain.com
   NIRMITHA_HTTPS=1
   NIRMITHA_BEHIND_PROXY=1
   NIRMITHA_HOST=127.0.0.1
   PORT=8000
   ```
   Add the email settings too (docs/EMAIL-SETUP.md).
5. Keep it running with systemd. Create `/etc/systemd/system/nirmitha.service`:
   ```
   [Unit]
   Description=Nirmitha website
   After=network.target
   [Service]
   WorkingDirectory=/srv/nirmitha
   ExecStart=/srv/nirmitha/.venv/bin/python serve.py
   Restart=always
   User=www-data
   [Install]
   WantedBy=multi-user.target
   ```
   Then: `sudo chown -R www-data /srv/nirmitha && sudo systemctl enable --now nirmitha`
6. Caddy: put this in `/etc/caddy/Caddyfile`, then `sudo systemctl reload caddy`:
   ```
   yourdomain.com {
       encode gzip
       reverse_proxy 127.0.0.1:8000
   }
   ```
7. Open `https://yourdomain.com/owner/setup` **immediately** and create the owner account. The setup code is in `sudo journalctl -u nirmitha` or `/srv/nirmitha/instance/setup_code`. Until the account exists, anyone who knows the code could claim it; the code is only on the server.

## After deploying, check
- Home, About, Services, Projects and Contact open on a phone.
- Send a real test enquiry; see it in `/owner/enquiries`; delete it.
- Send test feedback; approve and then delete it.
- `https://yourdomain.com/robots.txt` and `/sitemap.xml` show your domain.
- Padlock shows in the browser. Try `http://` and confirm it redirects to `https://`.
- Forgot-password email arrives (after email setup).
- Set up a regular backup (docs/BACKUP-RESTORE.md) and test one restore.

## Updating the site
Stop the service, copy the new files over the old (keep `instance`, `.env`, `static/img/web` uploads), start the service. The database upgrades itself on start.
