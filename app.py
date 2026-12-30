"""GlorpBuddy: a calendar that tracks where your time goes.

Run with:  python app.py   then open http://127.0.0.1:5000
"""
import re
from datetime import datetime, timedelta

from flask import Flask, abort, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from models import Category, Entry, db

DEFAULT_CATEGORIES = [
    ("Studying", "#257de0"),
    ("Social", "#f47230"),
    ("Exercise", "#00b894"),
    ("Work", "#f2a600"),
]
MAX_ENTRY_LENGTH = timedelta(hours=24)


def create_app(database_uri="sqlite:///glorpbuddy.db"):
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = database_uri
    db.init_app(app)

    with app.app_context():
        db.create_all()
        if not Category.query.first():
            db.session.add_all(Category(name=n, color=c) for n, c in DEFAULT_CATEGORIES)
            db.session.commit()

    register_routes(app)
    return app


# ---------- helpers ----------

def get_json():
    data = request.get_json()
    if not isinstance(data, dict):
        abort(400, "Expected a JSON object.")
    return data


def parse_datetime(value, field):
    """Turn '2027-01-27T14:00' into a datetime, or reply with a 400 error."""
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        abort(400, f"'{field}' must be a date and time like 2027-01-27T14:00.")
    if parsed.tzinfo is not None:
        abort(400, f"'{field}' must be local time, without a timezone.")
    return parsed


def parse_text(value, field, max_length):
    text = value.strip() if isinstance(value, str) else ""
    if not text or len(text) > max_length:
        abort(400, f"'{field}' must be 1 to {max_length} characters.")
    return text


def requested_range():
    return (
        parse_datetime(request.args.get("start"), "start"),
        parse_datetime(request.args.get("end"), "end"),
    )


def entries_between(start, end):
    """Every entry that overlaps the range, even if only partly."""
    return Entry.query.filter(Entry.start < end, Entry.end > start).order_by(Entry.start)


def update_entry(entry, data):
    """Copy the submitted fields onto an entry and check that they make sense."""
    if "title" in data:
        entry.title = parse_text(data["title"], "title", 100)
    if "start" in data:
        entry.start = parse_datetime(data["start"], "start")
    if "end" in data:
        entry.end = parse_datetime(data["end"], "end")
    if "category_id" in data:
        category_id = data["category_id"]
        category = db.session.get(Category, category_id) if isinstance(category_id, int) else None
        if category is None:
            abort(400, "That category doesn't exist.")
        entry.category = category
    if not timedelta(0) < entry.end - entry.start <= MAX_ENTRY_LENGTH:
        abort(400, "An entry must be longer than 0 and at most 24 hours.")


# ---------- routes ----------

def register_routes(app):
    @app.errorhandler(HTTPException)
    def show_error(error):
        # Undo half-finished changes, and send errors as JSON so the page can show them.
        db.session.rollback()
        return jsonify(error=error.description), error.code

    @app.get("/")
    def index():
        return render_template("index.html")

    # --- categories ---

    @app.get("/api/categories")
    def list_categories():
        return jsonify([c.to_dict() for c in Category.query.order_by(Category.id)])

    @app.post("/api/categories")
    def create_category():
        data = get_json()
        name = parse_text(data.get("name"), "name", 40)
        color = data.get("color")
        if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
            abort(400, "'color' must be a hex color like #257de0.")
        if Category.query.filter(db.func.lower(Category.name) == name.lower()).first():
            abort(409, f"You already have a category called {name}.")
        category = Category(name=name, color=color)
        db.session.add(category)
        db.session.commit()
        return jsonify(category.to_dict()), 201

    @app.delete("/api/categories/<int:category_id>")
    def delete_category(category_id):
        category = db.get_or_404(Category, category_id)
        if category.entries:
            abort(409, f"{category.name} still has entries. Move or delete them first.")
        db.session.delete(category)
        db.session.commit()
        return "", 204

    # --- calendar entries ---

    @app.get("/api/entries")
    def list_entries():
        return jsonify([e.to_dict() for e in entries_between(*requested_range())])

    @app.post("/api/entries")
    def create_entry():
        data = get_json()
        for field in ("title", "start", "end", "category_id"):
            if field not in data:
                abort(400, f"'{field}' is required.")
        entry = Entry()
        update_entry(entry, data)
        db.session.add(entry)
        db.session.commit()
        return jsonify(entry.to_dict()), 201

    @app.patch("/api/entries/<int:entry_id>")
    def edit_entry(entry_id):
        entry = db.get_or_404(Entry, entry_id)
        with db.session.no_autoflush:
            update_entry(entry, get_json())
        db.session.commit()
        return jsonify(entry.to_dict())

    @app.delete("/api/entries/<int:entry_id>")
    def delete_entry(entry_id):
        db.session.delete(db.get_or_404(Entry, entry_id))
        db.session.commit()
        return "", 204

    # --- stats (this will also power the yearly wrapped) ---

    @app.get("/api/stats")
    def stats():
        """Total hours per category inside a date range."""
        start, end = requested_range()
        seconds = {}
        for entry in entries_between(start, end):
            # Only count the part inside the range, so a sleep entry that
            # crosses midnight is split correctly between the two days.
            inside = min(entry.end, end) - max(entry.start, start)
            seconds[entry.category_id] = (
                seconds.get(entry.category_id, 0) + inside.total_seconds()
            )
        return jsonify([
            {**c.to_dict(), "hours": round(seconds.get(c.id, 0) / 3600, 2)}
            for c in Category.query.order_by(Category.id)
        ])


if __name__ == "__main__":
    create_app().run(debug=True)
