# Where to change BesPren's design

Line numbers are for this version of the files. If a number is off after you edit, search for the quoted text.

## 1. Colors (the easiest change)
**File: `static/css/themes.css`**. Every color in the app is a variable defined here.

| Want to change | Where |
|---|---|
| The default colors ("Bright campus") | `:root { ... }` at line 22 |
| The Notebook theme | `html[data-theme="notebook"]` at line 33 |
| The Focus dark theme | `html[data-theme="focus"]` at line 41 |
| What each variable colors | the comment at the top of the file |
| Roundness of cards | `--radius: 20px` inside `:root` (smaller = squarer) |
| Fonts | `--serif` (headings) and `--sans` (body) inside `:root` |

**Add your own preset:**
1. In `themes.css`, copy a block, e.g. `html[data-theme="forest"] { ... }`, rename it to `html[data-theme="ocean"]`, change the values.
2. In `static/js/theme.js` add one line to `PRESETS` (line 7): `{ id: "ocean", name: "Ocean", swatch: ["#page", "#main", "#highlight"] }`.
3. In `routes/settings.py` add `"ocean"` to `PRESET_IDS`.
4. Run `python tests/test_themes.py`. It checks your colors are readable.

## 2. Fonts
**File: `templates/base.html`** line 9 is the Google Fonts link (add or swap a family there), then set `--sans` / `--serif` in `themes.css`.

## 3. Layout and shapes
**File: `static/css/style.css`**

| Part of the app | Selector | Line |
|---|---|---|
| Page text and background | `body` | 3 |
| Top bar | `.topbar` | 242 |
| Navigation pills (Home, courses, Budget) | `.pill` | 56 |
| Main content width and padding | `.desk` (change `max-width`) | 27 |
| Buttons | `button.primary` | 233 |
| Text boxes and dropdowns | `input, select, textarea` | 236 |
| White cards and list blocks | `.group, .cat, .note-editor, ...` | 259 |
| Tabs inside a course (Tasks, Grades...) | `.view-tabs` | 59 |
| Home banner | `.hero` | 274 |
| Course cards on Home | `.course-card` | 281 |
| Home's Due soon / Budget grid | `.home-grid` | 211 |
| Progress bars | `.bar .fill` | 188 |
| Theme menu | `.theme-menu` | 320 |
| Assistant button | `.assistant-fab` | 295 |
| Assistant panel | `.assistant-panel` | 296 |
| Your chat bubbles | `.msg.user` | 301 |

## 4. What each page's HTML looks like
- Page structure and top bar: `templates/index.html`
- Login and register pages: `templates/login.html`, `templates/register.html`
- Home dashboard pieces (banner, course cards, cards): `static/js/home.js`
- Budget page: `static/js/budget.js`; Notes: `static/js/notes.js`; Flashcards: `static/js/cards.js`; Grades: `static/js/grades.js`

## 5. Wording
Greetings and button labels are plain text in the `.js` files above. The assistant's replies are in `assistant/engine.py`.

## Tips
- After editing CSS, hard refresh the browser with Ctrl+F5.
- Change one thing at a time. If something breaks, undo the last edit.
- Use `python tests/test_themes.py` after changing colors to catch hard-to-read combinations.

## 6. Animations
All animations are defined in **`static/css/motion.css`**. JavaScript only adds a class (for example `is-new` or `leaving`) and the CSS does the moving. Helpers live in **`static/js/motion.js`**.

| What you see | Change it here |
|---|---|
| Speed of most animations, slide distance, hover lift | `:root { --dur ... }` at motion.css line 10. Bigger `--dur` = slower |
| Hover and press feedback on buttons, pills, cards | "before an action" block, line 37 |
| Menus (Theme, + Course) opening | line 47 |
| Fade and slide when you switch tabs or pages | `.view-enter`, line 53 |
| Home cards appearing one after another | `.stagger ...`, line 54 (delay per card is `60ms`) |
| A new item sliding in with a yellow flash | `.is-new`, line 57 |
| Deleting an item | `.leaving`, line 58 |
| Completing a task (strike-through, then slide out) | `.task-complete`, line 59 |
| Progress bars growing, and the shake over budget | `.bar .fill`, line 63 |
| "Saving..." pulse in notes | line 66 |
| Assistant typing dots, and the check mark | `.typing` line 73, `.check` line 77 |
| Flashcard flip and slide | `.flip`, line 81 |
| Loading placeholders | `.skeleton`, line 94 |
| What "Reduced" does | line 96 |
| What "Off" does | line 110 |

**JavaScript timings** (how long the app waits for an animation before refreshing the list):
- `static/js/motion.js` line 22, `leave(el, cls, ms)`: default 280 ms. If you lengthen an animation in CSS, lengthen this too.
- `static/js/app.js` line 204, `update()`: completing a task waits 480 ms, other task changes 280 ms. The same 480 is in `home.js`.
- Number count-up: `count()` at motion.js line 37, default 650 ms.
- Bar growth: `bar()` at motion.js line 53. The speed itself is the `.bar .fill` transition in CSS.
- How new items are detected: `track()` at motion.js line 30.
- Deleting works everywhere automatically: `api()` in app.js (line 12) plays the leave animation on the row you clicked.

**The Animations setting** is in the Theme menu: Auto follows the device's "reduce motion" setting, then Full, Reduced (fades only), and Off. It is saved to your account with your theme.

**Test it:** `node tests/test_motion.js` checks the helpers. `tests/smoke_frontend.js` clicks through the real pages in a simulated browser (see the note at the top of that file).

## 7. App icon, name, and phone install
- **Icon:** drawn by `tools/make_icons.py` (colors and shape at the top). Run `python tools/make_icons.py` after editing it. The files go in `static/icons/`.
- **Name on the home screen, colors of the splash screen:** the `manifest()` function in `routes/pages.py`.
- **Top-bar menus** (Theme, Feedback, your name): `templates/index.html`, near the top. Their style is the "Menus in the top bar" block at the end of `static/css/style.css`.
- **Privacy notice wording:** `templates/privacy.html`. **Admin page:** `templates/admin.html`.
