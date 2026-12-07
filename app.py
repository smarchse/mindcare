"""MindCare: AI-Powered Mental Health Awareness and Support Website.

Run locally:   flask --app app run --debug
Production:    gunicorn app:app
"""
import os
import random
import re
from datetime import date, datetime, timedelta
from functools import wraps

from dotenv import load_dotenv
from flask import (Flask, abort, flash, jsonify, redirect, render_template,
                   request, url_for)
from flask_login import (LoginManager, current_user, login_required,
                         login_user, logout_user)
from flask_wtf.csrf import CSRFProtect
from markupsafe import Markup, escape
from sqlalchemy import func

import ai
from content import (ASSESSMENTS, HELPLINES, MOOD_EMOJI, MOOD_LABELS,
                     MOOD_TAGS, SEED_ARTICLES, SEED_PROFESSIONALS,
                     score_assessment)
from models import (Appointment, Article, Assessment, ChatMessage, MoodEntry,
                    Professional, User, db)

load_dotenv()

# ---------------------------------------------------------------------------
# App configuration
# ---------------------------------------------------------------------------
app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or "dev-only-change-me"

ON_VERCEL = bool(os.environ.get("VERCEL"))

# Database: DATABASE_URL (or POSTGRES_URL, which Vercel/Neon integrations set) wins.
# Otherwise SQLite: in instance/ locally, or in /tmp on Vercel (temporary, demo only:
# Vercel's disk is read-only and /tmp is wiped often, so use Postgres in production).
db_url = (os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL") or "").strip()
if not db_url:
    sqlite_dir = "/tmp" if ON_VERCEL else app.instance_path
    db_url = "sqlite:///" + os.path.join(sqlite_dir, "mindcare.db")
    if ON_VERCEL:
        app.logger.warning("No DATABASE_URL set on Vercel: using temporary SQLite in /tmp. Data WILL be lost.")
if db_url.startswith("postgres://"):  # Render/Heroku/Neon style URL
    db_url = db_url.replace("postgres://", "postgresql://", 1)
if db_url.startswith("mysql://"):
    db_url = db_url.replace("mysql://", "mysql+pymysql://", 1)
app.config["SQLALCHEMY_DATABASE_URI"] = db_url
if ON_VERCEL:
    # Serverless: don't keep connections open between requests.
    from sqlalchemy.pool import NullPool
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"poolclass": NullPool}
else:
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"
app.config["REMEMBER_COOKIE_SECURE"] = app.config["SESSION_COOKIE_SECURE"]

if not ON_VERCEL:
    os.makedirs(app.instance_path, exist_ok=True)
db.init_app(app)
csrf = CSRFProtect(app)

login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Please log in to use this feature."
login_manager.login_message_category = "info"

SITE_NAME = os.environ.get("SITE_NAME") or "MindCare"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)
    return wrapper


@app.context_processor
def inject_globals():
    return {"SITE_NAME": SITE_NAME, "HELPLINES": HELPLINES, "now": datetime.utcnow(),
            "MOOD_EMOJI": MOOD_EMOJI, "MOOD_LABELS": MOOD_LABELS}


@app.after_request
def security_headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return resp


# ---------------------------------------------------------------------------
# Template filters
# ---------------------------------------------------------------------------
@app.template_filter("richtext")
def richtext(text):
    """Very small, safe formatter: '## ' headings, '- ' bullets, blank-line paragraphs, **bold**."""
    def inline(s):
        s = str(escape(s))
        return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)

    html, bullets = [], []

    def flush():
        if bullets:
            html.append("<ul>" + "".join(f"<li>{inline(b)}</li>" for b in bullets) + "</ul>")
            bullets.clear()

    for block in re.split(r"\n\s*\n", (text or "").strip()):
        lines = [l.rstrip() for l in block.splitlines() if l.strip()]
        para = []
        for line in lines:
            s = line.strip()
            if s.startswith("## "):
                flush()
                if para:
                    html.append("<p>" + "<br>".join(inline(p) for p in para) + "</p>")
                    para = []
                html.append(f"<h2>{inline(s[3:])}</h2>")
            elif s.startswith(("- ", "* ")):
                if para:
                    html.append("<p>" + "<br>".join(inline(p) for p in para) + "</p>")
                    para = []
                bullets.append(s[2:])
            else:
                flush()
                para.append(s)
        flush()
        if para:
            html.append("<p>" + "<br>".join(inline(p) for p in para) + "</p>")
    return Markup("\n".join(html))


@app.template_filter("youtube_embed")
def youtube_embed(url):
    m = re.search(r"(?:youtu\.be/|v=|embed/)([A-Za-z0-9_-]{11})", url or "")
    return f"https://www.youtube-nocookie.com/embed/{m.group(1)}" if m else ""


def slugify(text):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:150] or "article"


# ---------------------------------------------------------------------------
# Database setup / seed
# ---------------------------------------------------------------------------
def init_db():
    db.create_all()
    if Article.query.count() == 0:
        for a in SEED_ARTICLES:
            db.session.add(Article(**a))
    if Professional.query.count() == 0:
        for p in SEED_PROFESSIONALS:
            db.session.add(Professional(**p))
    admin_email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
    admin_password = os.environ.get("ADMIN_PASSWORD", "")
    if admin_email and admin_password:
        admin = User.query.filter_by(email=admin_email).first()
        if not admin:
            admin = User(name="Administrator", email=admin_email, is_admin=True)
            admin.set_password(admin_password)
            db.session.add(admin)
        elif not admin.is_admin:
            admin.is_admin = True
    db.session.commit()


@app.cli.command("init-db")
def init_db_command():
    """Create tables and seed starter content."""
    init_db()
    print("Database initialised.")


@app.cli.command("create-admin")
def create_admin_command():
    """Create an admin user interactively."""
    import getpass
    email = input("Admin email: ").strip().lower()
    name = input("Name: ").strip() or "Administrator"
    pw = getpass.getpass("Password (min 8 chars): ")
    if len(pw) < 8:
        print("Password too short.")
        return
    user = User.query.filter_by(email=email).first() or User(email=email, name=name)
    user.is_admin = True
    user.set_password(pw)
    db.session.add(user)
    db.session.commit()
    print(f"Admin {email} ready.")


with app.app_context():
    try:
        init_db()
    except Exception:  # e.g. two workers seeding at once; the other one succeeds
        db.session.rollback()
        app.logger.warning("init_db skipped (probably already initialised by another worker)", exc_info=True)


# ---------------------------------------------------------------------------
# Public pages
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    articles = Article.query.filter_by(published=True).order_by(Article.created_at.desc()).limit(3).all()
    return render_template("index.html", articles=articles)


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/crisis")
def crisis():
    return render_template("crisis.html")


@app.route("/relax")
def relax():
    return render_template("relax.html")


@app.route("/learn")
def learn():
    category = request.args.get("category", "")
    q = request.args.get("q", "").strip()
    query = Article.query.filter_by(published=True)
    if category:
        query = query.filter_by(category=category)
    if q:
        like = f"%{q}%"
        query = query.filter((Article.title.ilike(like)) | (Article.summary.ilike(like)) | (Article.body.ilike(like)))
    articles = query.order_by(Article.created_at.desc()).all()
    categories = [c for (c,) in db.session.query(Article.category).filter(Article.published.is_(True))
                  .distinct().order_by(Article.category)]
    return render_template("learn.html", articles=articles, categories=categories, category=category, q=q)


@app.route("/learn/<slug>")
def article(slug):
    art = Article.query.filter_by(slug=slug).first_or_404()
    if not art.published and not (current_user.is_authenticated and current_user.is_admin):
        abort(404)
    related = (Article.query.filter(Article.published.is_(True), Article.id != art.id)
               .order_by((Article.category == art.category).desc(), Article.created_at.desc()).limit(3).all())
    return render_template("article.html", article=art, related=related)


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    form = {}
    if request.method == "POST":
        form = request.form
        name = form.get("name", "").strip()
        email = form.get("email", "").strip().lower()
        password = form.get("password", "")
        confirm = form.get("confirm", "")
        errors = []
        if len(name) < 2:
            errors.append("Please enter your name (or a nickname).")
        if not EMAIL_RE.match(email):
            errors.append("Please enter a valid email address.")
        if len(password) < 8:
            errors.append("Password must be at least 8 characters.")
        if password != confirm:
            errors.append("Passwords do not match.")
        if not form.get("agree"):
            errors.append("Please confirm you understand this site does not replace professional care.")
        if User.query.filter_by(email=email).first():
            errors.append("An account with this email already exists.")
        if errors:
            for e in errors:
                flash(e, "danger")
        else:
            user = User(name=name[:120], email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            login_user(user)
            flash(f"Welcome to {SITE_NAME}, {user.name}! 💙", "success")
            return redirect(url_for("dashboard"))
    return render_template("register.html", form=form)


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(request.form.get("password", "")):
            login_user(user, remember=bool(request.form.get("remember")))
            nxt = request.args.get("next", "")
            if not nxt.startswith("/") or nxt.startswith("//"):
                nxt = url_for("admin_home") if user.is_admin else url_for("dashboard")
            return redirect(nxt)
        flash("Incorrect email or password.", "danger")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("You have been logged out. Take care!", "info")
    return redirect(url_for("index"))


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        action = request.form.get("action")
        if action == "update":
            name = request.form.get("name", "").strip()
            if len(name) >= 2:
                current_user.name = name[:120]
            current_user.save_chat_history = bool(request.form.get("save_chat_history"))
            if not current_user.save_chat_history:
                ChatMessage.query.filter_by(user_id=current_user.id).delete()
            db.session.commit()
            flash("Profile updated.", "success")
        elif action == "password":
            if not current_user.check_password(request.form.get("current", "")):
                flash("Current password is incorrect.", "danger")
            elif len(request.form.get("new", "")) < 8:
                flash("New password must be at least 8 characters.", "danger")
            else:
                current_user.set_password(request.form["new"])
                db.session.commit()
                flash("Password changed.", "success")
        elif action == "delete":
            if current_user.check_password(request.form.get("confirm_password", "")):
                user = db.session.get(User, current_user.id)
                logout_user()
                db.session.delete(user)
                db.session.commit()
                flash("Your account and all your data have been deleted.", "info")
                return redirect(url_for("index"))
            flash("Password incorrect. Account not deleted.", "danger")
        return redirect(url_for("profile"))
    return render_template("profile.html")


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
@app.route("/dashboard")
@login_required
def dashboard():
    uid = current_user.id
    recent_moods = MoodEntry.query.filter_by(user_id=uid).order_by(MoodEntry.day.desc(), MoodEntry.id.desc()).limit(7).all()
    week_ago = date.today() - timedelta(days=6)
    avg_mood = db.session.query(func.avg(MoodEntry.mood)).filter(MoodEntry.user_id == uid, MoodEntry.day >= week_ago).scalar()
    avg_stress = db.session.query(func.avg(MoodEntry.stress)).filter(MoodEntry.user_id == uid, MoodEntry.day >= week_ago).scalar()
    logged_today = MoodEntry.query.filter_by(user_id=uid, day=date.today()).first() is not None
    last_assessments = {}
    for kind in ASSESSMENTS:
        a = Assessment.query.filter_by(user_id=uid, kind=kind).order_by(Assessment.created_at.desc()).first()
        if a:
            last_assessments[kind] = a
    upcoming = Appointment.query.filter(Appointment.user_id == uid, Appointment.status.in_(["pending", "confirmed"])) \
        .order_by(Appointment.preferred_date).limit(3).all()
    published = Article.query.filter_by(published=True).all()
    article = random.choice(published) if published else None
    # Gentle alert when recent mood is consistently low
    low_streak = len(recent_moods) >= 3 and all(m.mood <= 2 for m in recent_moods[:3])
    return render_template("dashboard.html", recent_moods=recent_moods, avg_mood=avg_mood, avg_stress=avg_stress,
                           logged_today=logged_today, last_assessments=last_assessments, assessments=ASSESSMENTS,
                           upcoming=upcoming, article=article, low_streak=low_streak)


# ---------------------------------------------------------------------------
# Mood tracking
# ---------------------------------------------------------------------------
@app.route("/mood", methods=["GET", "POST"])
@login_required
def mood():
    if request.method == "POST":
        try:
            m = int(request.form.get("mood", 0))
            s = int(request.form.get("stress", 0))
        except ValueError:
            m = s = 0
        if not (1 <= m <= 5 and 1 <= s <= 5):
            flash("Please choose your mood and stress level.", "danger")
            return redirect(url_for("mood"))
        sleep = request.form.get("sleep_hours", "").strip()
        try:
            sleep = min(max(float(sleep), 0), 24) if sleep else None
        except ValueError:
            sleep = None
        tags = ",".join(t for t in request.form.getlist("tags") if t in MOOD_TAGS)
        entry = MoodEntry(user_id=current_user.id, mood=m, stress=s, sleep_hours=sleep, tags=tags,
                          note=request.form.get("note", "").strip()[:2000])
        db.session.add(entry)
        db.session.commit()
        if m <= 2:
            flash("Thank you for checking in. It sounds like today is hard. Consider talking to the AI companion, "
                  "trying a breathing exercise, or reaching out to someone you trust.", "warning")
        else:
            flash("Mood saved. Great job checking in with yourself!", "success")
        return redirect(url_for("mood"))

    entries = MoodEntry.query.filter_by(user_id=current_user.id).order_by(MoodEntry.day.desc(), MoodEntry.id.desc()).limit(60).all()
    return render_template("mood.html", entries=entries, tags=MOOD_TAGS)


@app.route("/mood/<int:entry_id>/delete", methods=["POST"])
@login_required
def mood_delete(entry_id):
    entry = MoodEntry.query.filter_by(id=entry_id, user_id=current_user.id).first_or_404()
    db.session.delete(entry)
    db.session.commit()
    flash("Entry deleted.", "info")
    return redirect(url_for("mood"))


@app.route("/api/mood-data")
@login_required
def mood_data():
    days = min(max(request.args.get("days", 30, type=int), 7), 365)
    start = date.today() - timedelta(days=days - 1)
    rows = (db.session.query(MoodEntry.day, func.avg(MoodEntry.mood), func.avg(MoodEntry.stress), func.avg(MoodEntry.sleep_hours))
            .filter(MoodEntry.user_id == current_user.id, MoodEntry.day >= start)
            .group_by(MoodEntry.day).order_by(MoodEntry.day).all())
    tag_counts = {}
    for (tags,) in db.session.query(MoodEntry.tags).filter(MoodEntry.user_id == current_user.id, MoodEntry.day >= start):
        for t in (tags or "").split(","):
            if t:
                tag_counts[t] = tag_counts.get(t, 0) + 1
    return jsonify({
        "labels": [r[0].strftime("%d %b") for r in rows],
        "mood": [round(float(r[1]), 2) for r in rows],
        "stress": [round(float(r[2]), 2) for r in rows],
        "sleep": [round(float(r[3]), 1) if r[3] is not None else None for r in rows],
        "tags": sorted(tag_counts.items(), key=lambda kv: -kv[1]),
    })


# ---------------------------------------------------------------------------
# Self-assessments
# ---------------------------------------------------------------------------
@app.route("/assessments")
def assessments():
    history = []
    if current_user.is_authenticated:
        history = Assessment.query.filter_by(user_id=current_user.id).order_by(Assessment.created_at.desc()).limit(20).all()
    return render_template("assessments.html", assessments=ASSESSMENTS, history=history)


@app.route("/assessments/<kind>", methods=["GET", "POST"])
@login_required
def take_assessment(kind):
    spec = ASSESSMENTS.get(kind) or abort(404)
    if request.method == "POST":
        valid_values = {v for v, _ in spec["options"]}
        answers = []
        for i in range(len(spec["questions"])):
            try:
                v = int(request.form.get(f"q{i}", ""))
            except ValueError:
                v = None
            if v not in valid_values:
                flash("Please answer every question.", "danger")
                return render_template("assessment_take.html", kind=kind, spec=spec, prev=request.form)
            answers.append(v)
        score, band, color, message = score_assessment(kind, answers)
        result = Assessment(user_id=current_user.id, kind=kind, score=score, band=band,
                            answers=",".join(map(str, answers)))
        db.session.add(result)
        db.session.commit()
        risk = spec.get("risk_item") is not None and answers[spec["risk_item"]] > 0
        return render_template("assessment_result.html", spec=spec, kind=kind, score=score, band=band,
                               color=color, message=message, risk=risk)
    return render_template("assessment_take.html", kind=kind, spec=spec, prev={})


# ---------------------------------------------------------------------------
# AI chat
# ---------------------------------------------------------------------------
@app.route("/chat")
@login_required
def chat():
    history = []
    if current_user.save_chat_history:
        history = (ChatMessage.query.filter_by(user_id=current_user.id)
                   .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc()).limit(40).all())[::-1]
        history = [m for m in history if m.content != "[not saved]"]
    history_json = [{"role": m.role, "content": m.content} for m in history]
    return render_template("chat.html", history=history, history_json=history_json, ai_on=ai.ai_enabled())


@app.route("/api/chat", methods=["POST"])
@login_required
def api_chat():
    data = request.get_json(silent=True) or {}
    history = ai.clean_history(data.get("messages"))
    if not history or history[-1]["role"] != "user":
        return jsonify({"error": "Please type a message."}), 400

    reply, flagged, source = ai.get_reply(history, current_user.name)

    if current_user.save_chat_history:
        db.session.add(ChatMessage(user_id=current_user.id, role="user", content=history[-1]["content"], flagged=flagged))
        db.session.add(ChatMessage(user_id=current_user.id, role="assistant", content=reply))
    elif flagged:
        # Store only an anonymous flag (no content) so admins can see crisis volume.
        db.session.add(ChatMessage(user_id=current_user.id, role="user", content="[not saved]", flagged=True))
    db.session.commit()
    return jsonify({"reply": reply, "reply_html": str(richtext(reply)), "crisis": flagged, "source": source})


@app.route("/chat/clear", methods=["POST"])
@login_required
def chat_clear():
    ChatMessage.query.filter_by(user_id=current_user.id).delete()
    db.session.commit()
    flash("Chat history cleared.", "info")
    return redirect(url_for("chat"))


# ---------------------------------------------------------------------------
# Professional support & appointments
# ---------------------------------------------------------------------------
@app.route("/support")
def support():
    pros = Professional.query.filter_by(active=True).order_by(Professional.name).all()
    mine = []
    if current_user.is_authenticated:
        mine = Appointment.query.filter_by(user_id=current_user.id).order_by(Appointment.created_at.desc()).all()
    return render_template("support.html", pros=pros, mine=mine, today=date.today().isoformat())


@app.route("/support/request", methods=["POST"])
@login_required
def request_appointment():
    pro = Professional.query.filter_by(id=request.form.get("professional_id", type=int), active=True).first()
    try:
        pref_date = datetime.strptime(request.form.get("preferred_date", ""), "%Y-%m-%d").date()
    except ValueError:
        pref_date = None
    if not pro or not pref_date or pref_date < date.today():
        flash("Please choose a counsellor and a valid future date.", "danger")
        return redirect(url_for("support"))
    mode = request.form.get("mode", "online")
    if mode not in ("online", "in-person", "phone"):
        mode = "online"
    appt = Appointment(user_id=current_user.id, professional_id=pro.id, preferred_date=pref_date,
                       preferred_time=request.form.get("preferred_time", "")[:20], mode=mode,
                       reason=request.form.get("reason", "").strip()[:2000],
                       anonymous=bool(request.form.get("anonymous")))
    db.session.add(appt)
    db.session.commit()
    flash("Your request has been sent. You'll see its status update here once it is reviewed.", "success")
    return redirect(url_for("support") + "#my-requests")


@app.route("/support/<int:appt_id>/cancel", methods=["POST"])
@login_required
def cancel_appointment(appt_id):
    appt = Appointment.query.filter_by(id=appt_id, user_id=current_user.id).first_or_404()
    if appt.status in ("pending", "confirmed"):
        appt.status = "cancelled"
        db.session.commit()
        flash("Request cancelled.", "info")
    return redirect(url_for("support") + "#my-requests")


# ---------------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------------
@app.route("/admin")
@admin_required
def admin_home():
    week_ago = datetime.utcnow() - timedelta(days=7)
    stats = {
        "users": User.query.count(),
        "new_users": User.query.filter(User.created_at >= week_ago).count(),
        "articles": Article.query.count(),
        "moods": MoodEntry.query.count(),
        "chats": ChatMessage.query.filter_by(role="user").count(),
        "assessments": Assessment.query.count(),
        "pending": Appointment.query.filter_by(status="pending").count(),
        "flags_week": ChatMessage.query.filter(ChatMessage.flagged.is_(True), ChatMessage.created_at >= week_ago).count(),
    }
    # Aggregated, anonymous statistics only
    signups = []
    for i in range(13, -1, -1):
        d = date.today() - timedelta(days=i)
        start = datetime.combine(d, datetime.min.time())
        signups.append((d.strftime("%d %b"), User.query.filter(User.created_at >= start, User.created_at < start + timedelta(days=1)).count()))
    mood_dist = dict(db.session.query(MoodEntry.mood, func.count()).group_by(MoodEntry.mood).all())
    band_rows = db.session.query(Assessment.kind, Assessment.band, func.count()).group_by(Assessment.kind, Assessment.band).all()
    pending = Appointment.query.filter_by(status="pending").order_by(Appointment.created_at).limit(5).all()
    return render_template("admin/home.html", stats=stats, signups=signups,
                           mood_dist=[mood_dist.get(i, 0) for i in range(1, 6)],
                           band_rows=band_rows, pending=pending, assessments=ASSESSMENTS, ai_on=ai.ai_enabled())


@app.route("/admin/users")
@admin_required
def admin_users():
    q = request.args.get("q", "").strip()
    query = User.query
    if q:
        query = query.filter((User.name.ilike(f"%{q}%")) | (User.email.ilike(f"%{q}%")))
    users = query.order_by(User.created_at.desc()).all()
    return render_template("admin/users.html", users=users, q=q)


@app.route("/admin/users/<int:user_id>/<action>", methods=["POST"])
@admin_required
def admin_user_action(user_id, action):
    user = db.session.get(User, user_id) or abort(404)
    if user.id == current_user.id:
        flash("You cannot change your own admin account here.", "warning")
    elif action == "toggle-admin":
        user.is_admin = not user.is_admin
        db.session.commit()
        flash(f"{user.email} admin rights {'granted' if user.is_admin else 'removed'}.", "success")
    elif action == "delete":
        db.session.delete(user)
        db.session.commit()
        flash("User and their data deleted.", "info")
    return redirect(url_for("admin_users"))


@app.route("/admin/articles")
@admin_required
def admin_articles():
    return render_template("admin/articles.html", articles=Article.query.order_by(Article.created_at.desc()).all())


@app.route("/admin/articles/new", methods=["GET", "POST"])
@app.route("/admin/articles/<int:article_id>/edit", methods=["GET", "POST"])
@admin_required
def admin_article_edit(article_id=None):
    art = db.session.get(Article, article_id) if article_id else Article()
    if article_id and not art:
        abort(404)
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        body = request.form.get("body", "").strip()
        if not title or not body:
            flash("Title and body are required.", "danger")
            return render_template("admin/article_form.html", article=art)
        art.title = title[:200]
        art.category = (request.form.get("category", "").strip() or "General")[:60]
        art.summary = request.form.get("summary", "").strip()[:400]
        art.body = body
        art.video_url = request.form.get("video_url", "").strip()[:400]
        art.published = bool(request.form.get("published"))
        if not art.slug:
            base = slugify(title)
            slug, n = base, 2
            while Article.query.filter_by(slug=slug).first():
                slug, n = f"{base}-{n}", n + 1
            art.slug = slug
            db.session.add(art)
        db.session.commit()
        flash("Article saved.", "success")
        return redirect(url_for("admin_articles"))
    return render_template("admin/article_form.html", article=art)


@app.route("/admin/articles/<int:article_id>/delete", methods=["POST"])
@admin_required
def admin_article_delete(article_id):
    art = db.session.get(Article, article_id) or abort(404)
    db.session.delete(art)
    db.session.commit()
    flash("Article deleted.", "info")
    return redirect(url_for("admin_articles"))


@app.route("/admin/professionals", methods=["GET", "POST"])
@admin_required
def admin_professionals():
    if request.method == "POST":
        pid = request.form.get("id", type=int)
        pro = db.session.get(Professional, pid) if pid else Professional()
        if pid and not pro:
            abort(404)
        name = request.form.get("name", "").strip()
        if not name:
            flash("Name is required.", "danger")
            return redirect(url_for("admin_professionals"))
        pro.name = name[:160]
        for field, limit in (("title", 160), ("organization", 200), ("specialties", 300), ("location", 160), ("phone", 60), ("email", 190)):
            setattr(pro, field, request.form.get(field, "").strip()[:limit])
        pro.title = pro.title or "Counsellor"
        pro.online = bool(request.form.get("online"))
        pro.active = bool(request.form.get("active"))
        if not pid:
            db.session.add(pro)
        db.session.commit()
        flash("Professional saved.", "success")
        return redirect(url_for("admin_professionals"))
    edit = db.session.get(Professional, request.args.get("edit", type=int)) if request.args.get("edit") else None
    return render_template("admin/professionals.html", pros=Professional.query.order_by(Professional.name).all(), edit=edit)


@app.route("/admin/appointments", methods=["GET", "POST"])
@admin_required
def admin_appointments():
    if request.method == "POST":
        appt = db.session.get(Appointment, request.form.get("id", type=int)) or abort(404)
        status = request.form.get("status")
        if status in ("pending", "confirmed", "completed", "cancelled"):
            appt.status = status
        appt.admin_note = request.form.get("admin_note", "").strip()[:400]
        db.session.commit()
        flash("Appointment updated.", "success")
        return redirect(url_for("admin_appointments", status=request.args.get("status", "")))
    status = request.args.get("status", "")
    query = Appointment.query
    if status:
        query = query.filter_by(status=status)
    appts = query.order_by(Appointment.created_at.desc()).all()
    return render_template("admin/appointments.html", appts=appts, status=status)


# ---------------------------------------------------------------------------
# Errors & health
# ---------------------------------------------------------------------------
@app.route("/healthz")
def healthz():
    return {"status": "ok"}


@app.errorhandler(403)
def forbidden(e):
    return render_template("error.html", code=403, message="You don't have permission to view this page."), 403


@app.errorhandler(404)
def not_found(e):
    return render_template("error.html", code=404, message="We couldn't find that page."), 404


@app.errorhandler(500)
def server_error(e):
    db.session.rollback()
    return render_template("error.html", code=500, message="Something went wrong on our side. Please try again."), 500


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
