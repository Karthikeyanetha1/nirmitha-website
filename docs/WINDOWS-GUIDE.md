# Run the website on your Windows PC

## One-time setup
1. Install **Python 3.11 or newer** from python.org. On the first screen tick **"Add python.exe to PATH"**.
2. Open the project folder and double-click **setup_windows.bat**. It needs internet and takes a few minutes. When it says "Setup finished", continue.

## Start the website
Double-click **run_windows.bat**. A browser opens at http://127.0.0.1:8000. Keep the black window open while you use the site. Close it to stop the site.

## Create the owner account (first time only)
1. Go to http://127.0.0.1:8000/owner/setup
2. In the black window, find the line "Owner account not created yet... setup code: XXXXXXXX" and type that code in.
3. Choose a username, a recovery email and a password of at least 12 characters (a few unrelated words is strong and easy to remember).
4. You are signed in. Next time, go to http://127.0.0.1:8000/owner/login

## Using the dashboard
- **Projects:** Add project, fill in the name, category, location and description, then upload photographs. Write a short description for each picture (screen readers read it aloud). Choose "Photographs" or "Design renders" correctly. Press **Publish** when ready. Use Up/Down to set the order.
- **Placeholder text:** projects marked "Placeholder text" were written from the renders. Rewrite them, then tick "I have checked this text".
- **Services:** edit wording, hide or show a service, change its picture. Hidden services also disappear from the enquiry form.
- **Enquiries:** every form submission is here. Mark them New, Contacted or Completed.
- **Feedback:** approve, hide, move or delete. Nothing shows publicly until approved.
- **Account:** change password and recovery email.

## Important
- Your PC is only a place to try the site. Visitors can reach it only after it is put online (docs/DEPLOYMENT.md).
- The owner login and all enquiries live in the `instance` folder. Back it up (docs/BACKUP-RESTORE.md).
- Forgot the password and email is not set up yet? Open a Command Prompt in the project folder and run:
  `.venv\Scripts\python manage.py set-owner`
