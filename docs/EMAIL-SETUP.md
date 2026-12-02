# Email settings

Email is used for two things, both optional:
1. **Password reset codes** to the owner's recovery email. Needs the SMTP settings below.
2. **A notice for each new enquiry** to a private address. Needs the SMTP settings and `NIRMITHA_NOTIFY_TO`.

Enquiries are **always saved and shown in the dashboard**, whether or not email works. A failed email never loses an enquiry.

The website sends mail through an email account you already have (an "SMTP" login). Put the values in the `.env` file:
```
NIRMITHA_SMTP_HOST=smtp.example.com
NIRMITHA_SMTP_PORT=587
NIRMITHA_SMTP_USER=the login name
NIRMITHA_SMTP_PASSWORD=the password or app password
NIRMITHA_SMTP_FROM=the address mails are sent from
NIRMITHA_NOTIFY_TO=private address for enquiry notices (optional)
```
Restart the website after changing `.env`.

## Gmail example
- Turn on 2-step verification for the Google account, then create an **App password** (Google Account > Security > App passwords).
- `NIRMITHA_SMTP_HOST=smtp.gmail.com`, port `587`, user = the full Gmail address, password = the 16-letter app password, from = the same Gmail address.

Other providers (Zoho, Outlook, your hosting company's mail) publish their SMTP host, port and login on their help pages.

## Test it
Go to `/owner/forgot`, enter the recovery email, and check the code arrives. **This was not tested with a real mail provider while building** (only with a stand-in), so please test once.

## Privacy
Enquiry notification emails contain the enquiry details the visitor typed. The reset email contains only the code. Neither is sent to anyone but the addresses you set.
