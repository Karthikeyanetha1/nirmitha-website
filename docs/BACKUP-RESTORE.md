# Backup and restore

What needs protecting: the database (enquiries, feedback, projects, services, owner login) and the pictures the owner uploads. The supplied original renders are part of the project folder.

## Back up
```
python scripts/backup.py
```
(on Windows PC: `.venv\Scripts\python scripts\backup.py`). It writes `backups/nirmitha-backup-DATE.zip` and is safe to run while the site is running.
- Do it **at least weekly**, and before every update.
- Copy the zip somewhere else (another computer, cloud drive). A backup on the same machine does not protect against that machine failing.
- Keep backups private: they contain enquiries and the owner's password hash.

## Restore
1. Stop the website.
2. `python scripts/restore.py backups/nirmitha-backup-DATE.zip`
3. Start the website.
The old database is kept as `instance/nirmitha.db.before-restore`.

Tested: a backup and restore round trip on a test database (enquiry and uploaded file both came back, supplied renders untouched).
Not included in a backup, on purpose: the secret key (`instance/secret_key`) and `.env`. After a restore on a new server, everyone is signed out and sign in again.

## Automatic weekly backup on Linux
`crontab -e` and add (adjust the path):
`0 3 * * 0 cd /srv/nirmitha && .venv/bin/python scripts/backup.py`
