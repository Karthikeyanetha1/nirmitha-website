# Security and testing report

## Protections in place
- **Owner area:** one account, scrypt-hashed password, no sign-up page, every owner route and action checked for sign-in, security token on every form post, failed-login lockout (8 per 15 minutes per connection, 30 overall), signed-out on password change, 4-hour sessions, never cached, hidden from search engines.
- **Account creation and recovery:** the first-time page is closed once an owner exists and needs a code only the server holds. Password reset codes are 6 digits, stored hashed, valid 10 minutes, 5 tries, one use, 3 requests per hour. The site answers the same way whether or not an email matches.
- **Forms:** security token, hidden spam trap field, size limits, rate limits, duplicate-submit protection, all output escaped. A success message appears only after the database has saved the entry.
- **Uploads:** only real JPEG, PNG or WebP pictures; decoded and re-encoded (removes hidden content and location data); size, pixel and count limits; random file names; originals never kept or served.
- **Headers:** Content-Security-Policy (no external scripts), frame blocking, no content sniffing, referrer policy, permissions policy, HSTS when HTTPS is on.
- **Data:** SQLite with parameterised queries throughout. Database, secret key and source files are not reachable from the web (tested).

## Automated checks (`python tests/run_all.py`)
188 checks across: owner access control, login limits, upload rejection, project/service/enquiry/feedback management, password setup and reset, feedback moderation, reviewer names, SEO files, headers, caching, compression and error pages. All pass.
`tests/a11y.py` (page structure, labels, alt text, headings, colour contrast, keyboard focus on 10 pages at phone and desktop width): no issues.
`tests/perf.py` (phone, lab conditions): 32 to 371 KB per page, largest paint under 0.5 s on this machine, zero layout shift.

## Not tested / limits (please read)
- **Lighthouse was not run** (no internet access here), so no Lighthouse scores are claimed. Run it in Chrome on the live site.
- **No real email provider tested** (see docs/EMAIL-SETUP.md).
- **Waitress (`serve.py`) and the deployment steps were not run** here (packages could not be installed). Test on first deploy.
- **No screen reader or real-device testing.** Automated checks do not replace them.
- No penetration test by an outside specialist.
- Google fonts load from Google's servers (visitors' browsers contact Google). Hosting the font files yourself would avoid that.
- Rate limits are kept in memory per running process, so they reset on restart.
- Privacy policy text is not written (needs your approved wording; no invented registration details).
