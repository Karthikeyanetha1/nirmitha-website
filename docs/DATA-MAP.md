# Where your website's data is saved

Everything the owner adds or visitors send is saved on the computer or server that runs the website. Nothing is saved in the browser and nothing is sent to another service (except the optional email notifications you set up yourself).

## The database: `instance/nirmitha.db` (SQLite, one file)

| Table | What it holds |
|---|---|
| `owner` | The single owner login: username, password hash (never the password), recovery email |
| `owner_reset` | Short-lived password reset codes (hashed) |
| `projects` | Project title, category, location, description, published or hidden, order |
| `project_images` | Which pictures belong to each project, their descriptions and order |
| `services` | Service names, descriptions, groups, on/off, order |
| `enquiries` | Every enquiry: name, phone, email, service, location, property type, status, time |
| `feedback` | Client reviews: rating, text, optional name, status (pending, approved, hidden) |
| `settings` | Which logo, favicon and video are in use |

## Files

| Place | What it holds |
|---|---|
| `static/img/web/` | Your supplied renders, plus pictures uploaded from the owner area (`up-*.webp`) and `manifest.json` |
| `static/brand/` | Uploaded logo (`logo-*.png`) and favicon (`fav-*.png`). `favicon-placeholder.svg` is only a stand-in |
| `static/video/` | Uploaded home page video |
| `instance/secret_key` | Signs login sessions. Keep private. Not in backups |
| `instance/setup_code` | One-time code to create the owner account. Deleted after use |
| `.env` | Your optional settings (email, site address). Keep private |

## Backups
`python scripts/backup.py` saves the database, uploaded pictures, logo, favicon and video into `backups/`. Keep those files private: they contain enquiries.

## Updating the website files
`instance/`, `.venv`, `.env` and `backups/` are not in the update zip, so extracting the zip over your folder keeps all your data.
