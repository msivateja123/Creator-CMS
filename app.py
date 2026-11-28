import os
from datetime import datetime
from pathlib import Path
from flask import Flask, render_template, redirect, url_for, request, flash, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from dotenv import load_dotenv

load_dotenv()
BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "static" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "change-this-secret-before-deployment")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + str(BASE_DIR / "instance" / "creator_cms.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = str(UPLOAD_DIR)
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024

Path(BASE_DIR / "instance").mkdir(exist_ok=True)
db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp", "pdf"}

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Content(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    slug = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False, default="")
    status = db.Column(db.String(20), default="Draft", nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

class Media(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)
    original_name = db.Column(db.String(255), nullable=False)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

@app.errorhandler(413)
def too_large(_):
    flash("File is too large. Maximum upload size is 8 MB.", "error")
    return redirect(url_for("media_library"))

@app.route("/")
def index():
    return redirect(url_for("dashboard") if current_user.is_authenticated else url_for("login"))

@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not username or not email or len(password) < 8:
            flash("Enter all fields. Password must be at least 8 characters.", "error")
        elif User.query.filter((User.username == username) | (User.email == email)).first():
            flash("Username or email already exists.", "error")
        else:
            user = User(username=username, email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            login_user(user)
            flash("Account created. Welcome to Creator CMS!", "success")
            return redirect(url_for("dashboard"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        identity = request.form.get("identity", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter((User.email == identity.lower()) | (User.username == identity)).first()
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for("dashboard"))
        flash("Invalid username/email or password.", "error")
    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    contents = Content.query.filter_by(user_id=current_user.id).order_by(Content.updated_at.desc()).limit(6).all()
    total = Content.query.filter_by(user_id=current_user.id).count()
    published = Content.query.filter_by(user_id=current_user.id, status="Published").count()
    drafts = Content.query.filter_by(user_id=current_user.id, status="Draft").count()
    media_count = Media.query.filter_by(user_id=current_user.id).count()
    return render_template("dashboard.html", contents=contents, total=total, published=published, drafts=drafts, media_count=media_count)

@app.route("/content")
@login_required
def content_list():
    items = Content.query.filter_by(user_id=current_user.id).order_by(Content.updated_at.desc()).all()
    return render_template("content_list.html", items=items)

@app.route("/content/new", methods=["GET", "POST"])
@login_required
def content_new():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        body = request.form.get("body", "").strip()
        status = request.form.get("status", "Draft")
        if not title:
            flash("Title is required.", "error")
        else:
            slug = "-".join(title.lower().split())[:190]
            item = Content(title=title, slug=slug, body=body, status=status if status in {"Draft", "Published"} else "Draft", user_id=current_user.id)
            db.session.add(item)
            db.session.commit()
            flash("Content saved.", "success")
            return redirect(url_for("content_list"))
    return render_template("content_form.html", item=None)

@app.route("/content/<int:item_id>/edit", methods=["GET", "POST"])
@login_required
def content_edit(item_id):
    item = Content.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    if request.method == "POST":
        item.title = request.form.get("title", "").strip()
        item.slug = "-".join(item.title.lower().split())[:190]
        item.body = request.form.get("body", "").strip()
        status = request.form.get("status", "Draft")
        item.status = status if status in {"Draft", "Published"} else "Draft"
        if not item.title:
            flash("Title is required.", "error")
        else:
            db.session.commit()
            flash("Content updated.", "success")
            return redirect(url_for("content_list"))
    return render_template("content_form.html", item=item)

@app.route("/content/<int:item_id>/delete", methods=["POST"])
@login_required
def content_delete(item_id):
    item = Content.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    db.session.delete(item)
    db.session.commit()
    flash("Content deleted.", "success")
    return redirect(url_for("content_list"))

@app.route("/media", methods=["GET", "POST"])
@login_required
def media_library():
    if request.method == "POST":
        file = request.files.get("file")
        if not file or not file.filename:
            flash("Choose a file first.", "error")
        elif not allowed_file(file.filename):
            flash("Allowed formats: PNG, JPG, JPEG, GIF, WEBP, PDF.", "error")
        else:
            original = secure_filename(file.filename)
            stored = f"{current_user.id}_{int(datetime.utcnow().timestamp())}_{original}"
            file.save(UPLOAD_DIR / stored)
            db.session.add(Media(filename=stored, original_name=original, user_id=current_user.id))
            db.session.commit()
            flash("File uploaded.", "success")
            return redirect(url_for("media_library"))
    items = Media.query.filter_by(user_id=current_user.id).order_by(Media.uploaded_at.desc()).all()
    return render_template("media.html", items=items)

@app.route("/youtube")
@login_required
def youtube():
    api_key = os.getenv("YOUTUBE_API_KEY")
    channel_id = os.getenv("YOUTUBE_CHANNEL_ID")
    videos, error = [], None
    if not api_key or not channel_id:
        error = "Add YOUTUBE_API_KEY and YOUTUBE_CHANNEL_ID to your .env file to enable public channel video listing."
    else:
        try:
            from googleapiclient.discovery import build
            yt = build("youtube", "v3", developerKey=api_key)
            channel = yt.channels().list(part="contentDetails,snippet", id=channel_id).execute()
            if not channel.get("items"):
                error = "Channel not found. Check your YOUTUBE_CHANNEL_ID."
            else:
                uploads_id = channel["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
                response = yt.playlistItems().list(part="snippet", playlistId=uploads_id, maxResults=12).execute()
                videos = [{
                    "title": v["snippet"]["title"],
                    "description": v["snippet"].get("description", ""),
                    "thumbnail": v["snippet"]["thumbnails"].get("medium", {}).get("url", ""),
                    "video_id": v["snippet"]["resourceId"]["videoId"],
                    "published": v["snippet"].get("publishedAt", "")[:10]
                } for v in response.get("items", [])]
        except Exception as exc:
            error = f"YouTube API error: {exc}"
    return render_template("youtube.html", videos=videos, error=error)

@app.route("/preview/<int:item_id>")
@login_required
def preview(item_id):
    item = Content.query.filter_by(id=item_id, user_id=current_user.id).first_or_404()
    return render_template("preview.html", item=item)

with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True)
