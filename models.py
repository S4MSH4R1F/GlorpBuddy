"""Database tables. Each class is a table, each attribute is a column."""
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(40), nullable=False, unique=True)
    color = db.Column(db.String(7), nullable=False)  # hex, like "#257de0"

    entries = db.relationship("Entry", back_populates="category")

    def to_dict(self):
        return {"id": self.id, "name": self.name, "color": self.color}


class Entry(db.Model):
    """One block of time on the calendar."""

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    # Stored as the user's local wall-clock time, with no timezone.
    start = db.Column(db.DateTime, nullable=False, index=True)
    end = db.Column(db.DateTime, nullable=False, index=True)
    category_id = db.Column(db.ForeignKey("category.id"), nullable=False)

    category = db.relationship("Category", back_populates="entries")

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "category_id": self.category_id,
            "color": self.category.color,
        }
