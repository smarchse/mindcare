"""Database models for MindCare.

Tables: users, articles, chat_messages, mood_entries, assessments,
professionals, appointments.
"""
from datetime import datetime, date

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(190), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    save_chat_history = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    moods = db.relationship("MoodEntry", backref="user", cascade="all, delete-orphan", lazy="dynamic")
    chats = db.relationship("ChatMessage", backref="user", cascade="all, delete-orphan", lazy="dynamic")
    assessments = db.relationship("Assessment", backref="user", cascade="all, delete-orphan", lazy="dynamic")
    appointments = db.relationship("Appointment", backref="user", cascade="all, delete-orphan", lazy="dynamic")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Article(db.Model):
    __tablename__ = "articles"
    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(160), unique=True, nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(60), nullable=False, default="General")
    summary = db.Column(db.String(400), nullable=False, default="")
    body = db.Column(db.Text, nullable=False)
    video_url = db.Column(db.String(400), default="")
    published = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    @property
    def read_minutes(self):
        return max(1, len(self.body.split()) // 200)


class ChatMessage(db.Model):
    __tablename__ = "chat_messages"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    role = db.Column(db.String(20), nullable=False)  # "user" or "assistant"
    content = db.Column(db.Text, nullable=False)
    flagged = db.Column(db.Boolean, default=False, nullable=False)  # crisis language detected
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class MoodEntry(db.Model):
    __tablename__ = "mood_entries"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    day = db.Column(db.Date, default=date.today, nullable=False)
    mood = db.Column(db.Integer, nullable=False)    # 1 (very low) .. 5 (very good)
    stress = db.Column(db.Integer, nullable=False)  # 1 (none) .. 5 (very high)
    sleep_hours = db.Column(db.Float)
    tags = db.Column(db.String(200), default="")
    note = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class Assessment(db.Model):
    __tablename__ = "assessments"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    kind = db.Column(db.String(20), nullable=False)  # phq9, gad7, who5
    score = db.Column(db.Integer, nullable=False)
    band = db.Column(db.String(60), nullable=False)
    answers = db.Column(db.String(200), nullable=False)  # comma-separated ints
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class Professional(db.Model):
    __tablename__ = "professionals"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    title = db.Column(db.String(160), nullable=False, default="Counsellor")
    organization = db.Column(db.String(200), default="")
    specialties = db.Column(db.String(300), default="")
    location = db.Column(db.String(160), default="")
    phone = db.Column(db.String(60), default="")
    email = db.Column(db.String(190), default="")
    online = db.Column(db.Boolean, default=True, nullable=False)
    active = db.Column(db.Boolean, default=True, nullable=False)

    appointments = db.relationship("Appointment", backref="professional", lazy="dynamic")


class Appointment(db.Model):
    __tablename__ = "appointments"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    professional_id = db.Column(db.Integer, db.ForeignKey("professionals.id"), nullable=False)
    preferred_date = db.Column(db.Date, nullable=False)
    preferred_time = db.Column(db.String(20), default="")
    mode = db.Column(db.String(20), default="online")  # online / in-person / phone
    reason = db.Column(db.Text, default="")
    anonymous = db.Column(db.Boolean, default=False, nullable=False)
    status = db.Column(db.String(20), default="pending", nullable=False)  # pending/confirmed/completed/cancelled
    admin_note = db.Column(db.String(400), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
