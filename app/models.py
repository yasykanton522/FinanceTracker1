from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from .extensions import db, login_manager


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    accounts = db.relationship(
        "Account", back_populates="owner", cascade="all, delete-orphan"
    )
    categories = db.relationship(
        "Category", back_populates="owner", cascade="all, delete-orphan"
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<User {self.email}>"


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


class Account(db.Model):
    __tablename__ = "accounts"

    TYPE_CARD = "card"
    TYPE_CASH = "cash"
    TYPES = (TYPE_CARD, TYPE_CASH)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    name = db.Column(db.String(80), nullable=False)
    type = db.Column(db.String(20), nullable=False, default=TYPE_CARD)
    initial_balance = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    currency = db.Column(db.String(3), nullable=False, default="RUB")

    owner = db.relationship("User", back_populates="accounts")

    def __repr__(self):
        return f"<Account {self.name}>"


class Category(db.Model):
    __tablename__ = "categories"

    KIND_INCOME = "income"
    KIND_EXPENSE = "expense"
    KINDS = (KIND_INCOME, KIND_EXPENSE)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    name = db.Column(db.String(80), nullable=False)
    kind = db.Column(db.String(10), nullable=False)

    owner = db.relationship("User", back_populates="categories")

    __table_args__ = (
        db.UniqueConstraint("user_id", "name", "kind", name="uq_category_user_name_kind"),
    )

    def __repr__(self):
        return f"<Category {self.name} ({self.kind})>"
