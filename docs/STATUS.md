# Status: done and pending

## Done
- Five public pages: Home, About Us, Services, Our Projects (with detail pages), Contact & Enquiries, plus a Privacy page.
- Enquiry form (six optional fields). Saved in the database first; success is shown only after saving.
- Owner area: sign in, projects, photos, services, enquiries, feedback moderation, Site (logo, favicon, video), Account (password, recovery email).
- First-time account creation with a setup code; password reset by email code (needs email settings to work).
- Client feedback with star rating, text and optional name; shown only after owner approval.
- Brighter text, tighter spacing, mobile menu locks page scroll, coloured animated 3D house.
- Security: hashed password, CSRF protection, sign-in limits, safe image and video checks, security headers.
- Automated tests: all pass (run `python tests/run_all.py`). Accessibility check: 0 issues. No sideways overflow at 320-1440 px.

## Pending: things only you can supply
- Real logo and favicon (Owner area > Site)
- Real home page video of your work (Owner area > Site)
- Project descriptions in your words
- Your story, portrait and approved service wording
- Office address, if you want one shown
- Read the Privacy page and confirm it matches how you work
- Domain name and a host with a permanent disk
- Email settings for password reset and enquiry notifications
- Decision on Google picture sign-in for reviewers (not built)

## Not tested (honest limits)
- Lighthouse scores, real email delivery, a real hosting server, screen readers, real phones.
