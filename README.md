# MindCare

**AI-Powered Mental Health Awareness and Support Website**
*A Web-Based Platform for Mental Health Education, Emotional Support, and AI-Assisted Guidance.*

MindCare combines a mental health awareness website with an AI chatbot. Users can read articles, chat with an AI companion, track their mood, take self-assessments, and request appointments with counsellors. Administrators manage content, counsellors and appointment requests.

> MindCare provides information and support only. It does **not** diagnose conditions, prescribe medication, or replace professional care.

---

## Features

| Module | What it does |
|---|---|
| **User accounts** | Sign up, log in, profile, change password, delete account and all data |
| **Mental health awareness** | Articles with categories, search and optional YouTube videos (7 starter articles included) |
| **AI Companion** | Supportive chatbot powered by Claude (Anthropic), with crisis-language detection and emergency guidance. Falls back to a basic offline mode with no API key |
| **Mood tracker** | Daily mood, stress, sleep, factors and journal note; weekly, monthly and 3-month charts |
| **Self-assessment** | PHQ-9 (depression), GAD-7 (anxiety), WHO-5 (wellbeing) with scoring, explanations and history; safety alert on PHQ-9 item 9 |
| **Professional support** | Counsellor directory, appointment requests (optionally anonymous), status tracking |
| **Crisis help** | Emergency numbers on every page and a dedicated crisis page |
| **Relax** | Guided breathing exercise (3 patterns), grounding technique, daily calm ideas |
| **Admin dashboard** | Anonymous statistics and charts, user management, article editor, professionals, appointment handling |
| **Privacy** | Users can switch off chat history; admins see only aggregate data, never personal moods or chats |

## Technology

- **Backend:** Python 3.10+, Flask, Flask-SQLAlchemy, Flask-Login, Flask-WTF (CSRF protection)
- **Frontend:** HTML, CSS, JavaScript, Bootstrap 5, Chart.js
- **Database:** SQLite by default; MySQL or PostgreSQL through `DATABASE_URL`
- **AI:** Anthropic Claude API (`claude-opus-5-5`)
- **Hosting:** Render (blueprint included), PythonAnywhere, or any WSGI host

## Project structure

```
app.py            Flask app: configuration, all routes, admin
models.py         Database tables (users, articles, chat_messages, mood_entries,
                  assessments, professionals, appointments)
ai.py             AI chatbot, crisis detection, offline fallback replies
content.py        Helplines, questionnaires, seed articles and professionals
templates/        Jinja2 HTML pages (admin/ for the admin panel)
static/           CSS, JavaScript, images
requirements.txt  Python packages
render.yaml       One-click Render deployment
Procfile, wsgi.py For other hosts
```

---

## 1. Run it on your computer

1. Install **Python 3.12** from https://www.python.org/downloads/ (tick *"Add Python to PATH"*).
2. Open PowerShell in this folder and run:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

3. Open `.env` and set `SECRET_KEY`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, and (optionally) `ANTHROPIC_API_KEY`.
4. Start the site:

```powershell
flask --app app run --debug
```

5. Open http://127.0.0.1:5000. Log in with your admin email/password to see the **Admin** menu.

The database (`instance/mindcare.db`) and starter content are created automatically.

**Windows "Application Control policy has blocked this file" error?** Windows Smart App Control can block SQLAlchemy's compiled speed-up files. SQLAlchemy ships plain-Python copies of them, so for local use you can disable the compiled ones (this does not affect your hosted site):

```powershell
Get-ChildItem .\.venv\Lib\site-packages\sqlalchemy -Recurse -Filter *.pyd | Rename-Item -NewName { $_.Name + ".blocked" }
```

## 2. Get an AI key (optional but recommended)

1. Create an account at https://console.anthropic.com and add billing credit.
2. Create an API key and put it in `.env` as `ANTHROPIC_API_KEY=...` (or in your host's environment variables).

Without a key the AI Companion still works in a basic rule-based mode, and the Admin overview shows a notice.

## 3. Put it online (Render, free tier)

1. Create a GitHub account and upload this folder as a new repository (do **not** upload `.env`).
2. Go to https://render.com, sign in with GitHub, click **New > Blueprint** and choose your repository.
3. Render reads `render.yaml` and creates the web service and a PostgreSQL database.
4. When asked, enter `ADMIN_EMAIL`, `ADMIN_PASSWORD`, and `ANTHROPIC_API_KEY`.
5. After the build finishes, open the `.onrender.com` link. Done!

Notes: free Render services sleep after inactivity (first visit takes about 30 seconds), and Render's free PostgreSQL database expires after a limited period; upgrade it or point `DATABASE_URL` at another database for long-term use.

## 4. Alternative: Vercel

Vercel's disk is read-only, so you **must** use an online Postgres database.

1. On https://vercel.com: **Add New > Project**, import your GitHub repository. Vercel detects the **Flask** preset; keep the defaults.
2. Add the environment variables: `SECRET_KEY`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `SESSION_COOKIE_SECURE=1`, and optionally `ANTHROPIC_API_KEY`. Click **Deploy**.
3. In the project, open **Storage > Create Database > Neon (Postgres)** and connect it to the project. This adds `DATABASE_URL` / `POSTGRES_URL` automatically.
4. Go to **Deployments**, open the latest one, and click **Redeploy** so the app picks up the database.

Without a database the site still starts, using a temporary SQLite file that Vercel wipes often (demo only).

## 5. Alternative: PythonAnywhere

1. Upload the folder (or `git clone`) into your PythonAnywhere account.
2. In a Bash console: `pip install --user -r requirements.txt`.
3. Create a web app (*Manual configuration*, Python 3.12) and set the WSGI file to import `application` from `wsgi.py`.
4. Add your environment variables in a `.env` file in the project folder.
5. To use MySQL, set `DATABASE_URL=mysql+pymysql://USER:PASSWORD@USER.mysql.pythonanywhere-services.com/USER$mindcare`.

## Useful commands

```powershell
flask --app app init-db        # create tables and starter content
flask --app app create-admin   # create or promote an admin account
```

---

## Before going live: checklist

- [ ] **Verify every helpline number** in `content.py` (`HELPLINES`) for your country and campus.
- [ ] Replace the sample counsellors in **Admin > Professionals** with real, verified services.
- [ ] Set a long random `SECRET_KEY` and a strong admin password.
- [ ] Serve over HTTPS and set `SESSION_COOKIE_SECURE=1`.
- [ ] Have a mental health professional review the articles and chatbot behaviour.
- [ ] Decide who monitors appointment requests and how quickly they respond.

## Safety design

- The AI is instructed never to diagnose or give medication advice, to stay supportive, and to point to professional help.
- Messages are checked for crisis language (English, Kinyarwanda, French). When detected, the reply includes emergency numbers and the message is highlighted.
- PHQ-9 question 9 (thoughts of self-harm) triggers a safety alert on the result page.
- Three low mood check-ins in a row show a gentle prompt to seek support on the dashboard.
- Admins see only anonymous counts of crisis flags, never chat content.
