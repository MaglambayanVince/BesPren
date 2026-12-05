# BesPren

Personal study system. Step 1: tasks and deadlines. Step 2: grade tracker.
Step 3: Markdown notes and course files. Step 4: flashcards with spaced repetition. Step 5: budget and expense tracker. Step 6: home dashboard. Step 7: Bright campus theme. Step 8: built-in assistant. Step 9: color themes. Step 10: animations. Step 11: new name. Step 12: installable app and deployment-ready.

## Run it (Windows cmd)
```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

## Updating from an earlier step
Copy the new files over your existing project folder (keep `instance` and `venv`; don't rename that folder, or `venv` breaks).
Stop the server (Ctrl+C), run `pip install -r requirements.txt`, then `python app.py`.
New tables are created automatically and your existing data stays.

## Where your data lives
- `instance/studyhub.db`: courses, tasks, grades, notes, flashcards, budget
- `instance/uploads/`: uploaded course files (25 MB max each)
Back up the whole `instance` folder.

Set a real secret before deploying: `SECRET_KEY=<long random string>`.

## The assistant
Click **Ask BesPren** (bottom right). It is written from scratch in plain Python (folder `assistant/`),
runs on your own computer, and sends nothing to any outside service.

- `assistant/entities.py`: finds dates, money, courses, and categories in a message (English and Taglish)
- `assistant/classifier.py`: nearest-example intent classifier (TF-IDF + cosine similarity)
- `assistant/training.py`: the example phrases it learns from. Add yours here.
- `assistant/engine.py`: looks the answer up in your data. Changes always wait for your Confirm click.

Check how well it understands new phrases:
```
python tests/evaluate_intents.py
python tests/test_assistant.py
```

## Changing the design
See `DESIGN-GUIDE.md` for the exact files and lines. Colors are in `static/css/themes.css`.
In the app, click **Theme** in the top bar to pick a preset or make your own.

## Animations
Defined in `static/css/motion.css` and `static/js/motion.js` (see section 6 of `DESIGN-GUIDE.md`).
Turn them Full / Reduced / Off, or follow your device, from **Theme** in the top bar.

## Optional: front-end smoke test
`tests/smoke_frontend.js` loads the real pages in a simulated browser and clicks through them.
Run `npm install jsdom`, then `python tests/serve_for_smoke.py` in one terminal and `node tests/smoke_frontend.js` in another.

## Changing the app's name
Edit `APP_NAME` in `app_info.py`. Page titles, the top bar, and the assistant button all follow it.
(`instance/studyhub.db` keeps its old file name on purpose, so existing data keeps working.)

## Going online
See `DEPLOY.md` for the step-by-step PythonAnywhere guide.

Settings come from environment variables or a `.env` file (copy `.env.example`). On your own PC nothing is needed.
Useful commands:
```
python manage.py check                      # is the setup ready for the internet?
python manage.py invite-create --uses 1 --note "Maria"
python manage.py users
python manage.py reset-password someone@example.com
python manage.py backup
```
To try production mode on your PC (cmd): `set BESPREN_ENV=production`, `set SECRET_KEY=<64 random characters>`, then `python manage.py check`.
`python tools/make_icons.py` redraws the app icons (needs `pip install pillow`).
