# Putting BesPren online (PythonAnywhere)

This guide uses PythonAnywhere's free "Beginner" plan, which keeps files on disk, so your database and uploads survive.
Screens change over time, so if a button has moved, check PythonAnywhere's help pages (help.pythonanywhere.com, "Flask").
Plans and limits change too: read the current free-plan terms before you invite people.

Throughout, replace **USERNAME** with your PythonAnywhere username.

---
## Part 0. What you need
1. A **GitHub** account (free).
2. A **PythonAnywhere** account (free). Your username becomes your address: `USERNAME.pythonanywhere.com`.
3. **Git** on your PC (git-scm.com), if you don't have it.

## Part 1. Put the code on GitHub (on your PC)
In cmd, inside your project folder:
```
git init
git add .
git commit -m "BesPren 1.0.0-alpha"
```
On github.com create a new empty repository named `bespren`. Then:
```
git remote add origin https://github.com/YOURGITHUB/bespren.git
git branch -M main
git push -u origin main
```
`.gitignore` already keeps your `.env`, `instance` (your database), and `venv` out of GitHub.
A **public** repository is fine because no secrets are in the code. If you make it private, PythonAnywhere needs a read-only access token to clone it.

## Part 2. Set it up on PythonAnywhere
Open **Consoles → Bash** and run these one at a time:
```
git clone https://github.com/YOURGITHUB/bespren.git
mkvirtualenv --python=/usr/bin/python3.12 bespren-env
cd bespren
pip install -r requirements.txt
```
(Use a Python version PythonAnywhere offers, 3.10 or newer. Use the same version in step 6 below.)

**Create your settings file:**
```
cp .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
nano .env
```
Paste the long random text after `SECRET_KEY=`, and fill in `ADMIN_EMAILS` (the email you will register with), `CONTACT_EMAIL`, and `MAX_USERS=6` for the alpha.
Save in nano with Ctrl+O, Enter, Ctrl+X.

**Check it:**
```
python manage.py check
```
It lists anything still missing and ends with "Ready." when you're set.

**Create the web app** (Web tab):
1. Click **Add a new web app**, then Next.
2. Choose **Manual configuration** (not Flask), then your Python version.
3. In the **Virtualenv** section type `bespren-env` and press Enter. It expands to the full path.
4. In the **Code** section set **Source code** to `/home/USERNAME/bespren`.
5. Click the **WSGI configuration file** link, delete everything in it, and paste:
```python
import sys
path = "/home/USERNAME/bespren"
if path not in sys.path:
    sys.path.insert(0, path)

from wsgi import application
```
Save it.
6. (Optional, a little faster) In **Static files** add URL `/static/` with directory `/home/USERNAME/bespren/static`.
7. Click the green **Reload** button, then open `https://USERNAME.pythonanywhere.com`.

**Create your own account:**
```
python manage.py invite-create --uses 1 --note "me"
```
Register with that code, using the email you put in `ADMIN_EMAILS`. Your name at the top right now has an **Admin** link.

**Keep it running:** free web apps have to be extended every so often. The Web tab shows the date and a button to extend it. Put a monthly reminder in your phone.

## Part 3. Install it on a phone
It must be opened from the `https://` address.
- **Android (Chrome):** open the address. Tap the **Install app** button in BesPren's top bar, or Chrome's menu → Install app / Add to Home screen.
- **iPhone / iPad (Safari):** tap the Share button → **Add to Home Screen**.

It opens full-screen with the BesPren icon. It still needs an internet connection to load your data. Offline, it shows a friendly "You're offline" page.

## Part 4. Releasing an update
1. On your PC: make the change and try it. Run the tests:
   `python tests/test_deploy.py`, `python tests/test_assistant.py`, `python tests/test_themes.py`, plus the other `tests/` files.
2. `git add -A`, then `git commit -m "what changed"`, then `git push`.
3. On PythonAnywhere (Bash): `cd ~/bespren && git pull`. If `requirements.txt` changed, first run `workon bespren-env` and `pip install -r requirements.txt`.
4. Web tab → **Reload**. Open `/healthz` to confirm (it shows the version). 
5. People who already have the app open see "A new version was installed. Refresh".

**Database changes** need a migration (see the top of `migrations.py`). The app makes a backup by itself before running one. Always try a database change on a copy first.

## Part 5. Backups
- Easiest: open `/admin` and click **Download a backup**. You get one zip with the database and every uploaded file.
- Or on the server: `python manage.py backup` (saved in `instance/backups`, newest 10 kept).
- **Restore:** disable the web app, unzip the backup, put `bespren.db` into `instance/` as `studyhub.db`, and the `uploads` folder into `instance/`, then Reload.
- Take a backup before every release and at least weekly. If your plan allows scheduled tasks, you can schedule `python manage.py backup`.

## Part 6. Running the alpha and beta
| Phase | `MAX_USERS` | Who |
|---|---|---|
| Alpha | 6 (you + 4–5 people you know) | 1–2 weeks |
| Beta | 30 | a class section | 2–4 weeks |

- Make one invite per person: `python manage.py invite-create --uses 1 --note "Maria"`, or use the `/admin` page.
- To grow, change `MAX_USERS` in `.env`, then Reload.
- Read **Feedback** and **Phrases the assistant did not understand** on `/admin`. Add the useful phrases to `assistant/training.py`.
- Move from alpha to beta when a week passes with no crashes or lost data, a backup has been restored at least once, and the reported problems are fixed.

## Part 7. Troubleshooting
- **Error page or blank site:** Web tab → **Error log**. It names the problem.
- **"SECRET_KEY must be..."**: the `.env` file is missing or `SECRET_KEY` is empty.
- **ImportError / ModuleNotFoundError:** the Virtualenv path on the Web tab is wrong, or `pip install -r requirements.txt` didn't finish.
- **Still the old version after an update:** you forgot **Reload**. Then hard refresh the browser.
- **Someone is locked out of signing in:** too many wrong passwords. It clears in 10 minutes (or after a Reload). For a forgotten password run `python manage.py reset-password their@email.com` and send them the temporary password.
- **"Invite code isn't valid":** the code is used up or turned off. Make a new one.

## Part 8. What this version protects, and what it does not yet
Done: secure cookies, same-site writes only, login and sign-up limits, invite-only sign-up with a user cap, safe headers, password rules, change password, export and delete account, backups, a privacy notice.
Not yet: password reset by email (use `reset-password` for now), a strict content-security policy, and shared rate limits across several servers (limits live in memory in one process).
The Philippines has a Data Privacy Act that may apply once you collect other people's information. Ask your school or adviser to review the privacy notice (`templates/privacy.html`) before the beta.
