<<<<<<< Updated upstream
from flask import render_template, redirect, url_for, flash, request
from app.forms import ChangePasswordForm, RequestResetForm, ResetPasswordForm
from itsdangerous import URLSafeTimedSerializer

from flask import Blueprint, render_template, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from app.extensions import db
from app.models import User, Account, Category
from app.forms import RegisterForm, LoginForm, AccountForm
=======
from datetime import date

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required, login_user, logout_user
from itsdangerous import URLSafeTimedSerializer

from app.analytics import (
    get_category_expenses,
    get_dashboard_summary,
    get_monthly_summary,
)
from app.budgets import get_budgets_overview, upsert_budget_limit
from app.extensions import db
from app.finance_models import Transaction
from app.forms import (
    AccountForm,
    ChangePasswordForm,
    LoginForm,
    RegisterForm,
    RequestResetForm,
    ResetPasswordForm,
    TransactionForm,
)
from app.models import Account, Category, User
from app.transaction import (
    add_transaction,
    calculate_account_balance,
    delete_transaction as delete_transaction_service,
    get_transactions,
)

main_bp = Blueprint("main", __name__)

>>>>>>> Stashed changes

def _commit_or_rollback(error_message="Ошибка сохранения в базе данных."):
    try:
        db.session.commit()
        return True
    except Exception:
        db.session.rollback()
        flash(error_message, "danger")
        return False


@main_bp.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    return redirect(url_for("main.login"))


# --- РЕГИСТРАЦИЯ ---
@main_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form = RegisterForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        if User.query.filter_by(email=email).first():
            flash("Этот email уже занят", "danger")
            return redirect(url_for("main.register"))

        new_user = User(email=email)
        new_user.set_password(form.password.data)
        db.session.add(new_user)
        db.session.flush()

        defaults = [
            ("Еда", "expense"),
            ("Транспорт", "expense"),
            ("Зарплата", "income"),
        ]
        for name, kind in defaults:
            db.session.add(Category(user_id=new_user.id, name=name, kind=kind))

        if _commit_or_rollback("Не удалось завершить регистрацию."):
            flash("Регистрация успешна! Теперь войдите.", "success")
            return redirect(url_for("main.login"))

    return render_template("register.html", form=form)


# --- ВХОД ---
@main_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(form.password.data):
            login_user(user)
            return redirect(url_for("main.dashboard"))
        flash("Неверный email или пароль", "danger")

    return render_template("login.html", form=form)


# --- ВЫХОД ---
@main_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Вы вышли из системы", "info")
    return redirect(url_for("main.login"))


# --- ЛИЧНЫЙ КАБИНЕТ (Счета) ---
@main_bp.route("/dashboard")
@login_required
def dashboard():
    accounts = Account.query.filter_by(user_id=current_user.id).all()
    categories = Category.query.filter_by(user_id=current_user.id).all()

    accounts_view = []
    for account in accounts:
        try:
            current_balance = calculate_account_balance(current_user.id, account.id)
        except ValueError:
            current_balance = account.initial_balance or 0
        accounts_view.append({
            "id": account.id,
            "name": account.name,
            "type": account.type,
            "currency": getattr(account, "currency", None) or "₽",
            "initial_balance": current_balance,
        })

    return render_template(
        "dashboard.html",
        accounts=accounts_view,
        categories=categories,
    )


<<<<<<< Updated upstream
=======
# --- ОПЕРАЦИИ ---
@main_bp.route("/transactions")
@login_required
def transactions():
    page = request.args.get("page", 1, type=int)

    transactions_page = get_transactions(
        user_id=current_user.id,
        page=page,
    )

    categories = Category.query.filter_by(user_id=current_user.id).all()
    categories_by_id = {category.id: category.name for category in categories}

    return render_template(
        "transactions.html",
        transactions=transactions_page.items,
        pagination=transactions_page,
        categories_by_id=categories_by_id,
    )


# --- ДОБАВЛЕНИЕ ОПЕРАЦИИ ---
@main_bp.route("/transactions/add", methods=["GET", "POST"])
@login_required
def add_transaction_page():
    form = TransactionForm()

    accounts = Account.query.filter_by(user_id=current_user.id).all()
    categories = Category.query.filter_by(user_id=current_user.id).all()

    if not accounts:
        flash("Сначала создайте счёт.", "warning")
        return redirect(url_for("main.create_account"))

    form.account_id.choices = [(account.id, account.name) for account in accounts]
    form.category_id.choices = [
        (
            category.id,
            f"{category.name} ({'доход' if category.kind == 'income' else 'расход'})",
        )
        for category in categories
    ]

    if form.validate_on_submit():
        try:
            add_transaction(
                user_id=current_user.id,
                account_id=form.account_id.data,
                category_id=form.category_id.data,
                amount=form.amount.data,
                kind=form.kind.data,
                date=form.date.data,
                comment=form.comment.data,
            )
            flash("Операция успешно добавлена!", "success")
            return redirect(url_for("main.transactions"))
        except ValueError as error:
            flash(str(error), "danger")

    return render_template("transaction_form.html", form=form)


# --- УДАЛЕНИЕ ОПЕРАЦИИ ---
@main_bp.route("/transactions/<int:transaction_id>/delete", methods=["POST"])
@login_required
def delete_transaction(transaction_id):
    try:
        delete_transaction_service(current_user.id, transaction_id)
        flash("Операция успешно удалена!", "success")
    except ValueError:
        flash("Операция не найдена.", "danger")
    return redirect(url_for("main.transactions"))


# --- БЮДЖЕТЫ ---
@main_bp.route("/budgets", methods=["GET", "POST"])
@login_required
def budgets():
    today = date.today()
    year = request.args.get("year", today.year, type=int)
    month = request.args.get("month", today.month, type=int)

    if request.method == "POST":
        post_year = request.form.get("year", year, type=int)
        post_month = request.form.get("month", month, type=int)
        raw_amount = (request.form.get("amount") or "").replace(",", ".").strip()
        raw_category_id = (request.form.get("category_id") or "").strip()

        if not raw_category_id.isdigit():
            flash("Выберите расходную категорию для лимита.", "danger")
            return redirect(url_for("main.budgets", year=post_year, month=post_month))

        try:
            upsert_budget_limit(
                user_id=current_user.id,
                category_id=int(raw_category_id),
                amount=raw_amount,
                month=post_month,
                year=post_year,
            )
            flash("Лимит бюджета сохранён.", "success")
        except ValueError as err:
            flash(str(err), "danger")
        except Exception:
            current_app.logger.exception("Failed to save budget limit")
            flash("Не удалось сохранить бюджет.", "danger")

        return redirect(url_for("main.budgets", year=post_year, month=post_month))

    categories = Category.query.filter_by(
        user_id=current_user.id,
        kind=Category.KIND_EXPENSE,
    ).order_by(Category.name).all()

    overview = get_budgets_overview(
        user_id=current_user.id,
        month=month,
        year=year,
    ) or {}

    return render_template(
        "budgets.html",
        year=year,
        month=month,
        categories=categories,
        total_budget=overview.get("total_budget", 0),
        spent_total=overview.get("spent_total", 0),
        remaining_total=overview.get("remaining_total", 0),
        category_budgets=overview.get("category_budgets", []),
    )


# --- АНАЛИТИКА ---
@main_bp.route("/analytics")
@login_required
def analytics():
    today = date.today()
    year = request.args.get("year", today.year, type=int)
    month = request.args.get("month", today.month, type=int)

    monthly_summary = {"labels": [], "income": [], "expenses": []}
    category_expenses = {"labels": [], "values": []}
    dashboard_summary = {
        "income": 0.0,
        "expenses": 0.0,
        "balance": 0.0,
        "transactions_count": 0,
    }

    try:
        raw_monthly = get_monthly_summary(current_user.id, year)
        if isinstance(raw_monthly, dict):
            monthly_summary = {
                "labels": list(raw_monthly.get("labels") or []),
                "income": [float(v or 0) for v in (raw_monthly.get("income") or [])],
                "expenses": [float(v or 0) for v in (raw_monthly.get("expenses") or [])],
            }

        raw_categories = get_category_expenses(current_user.id, year, month)
        if isinstance(raw_categories, dict):
            category_expenses = {
                "labels": list(raw_categories.get("labels") or []),
                "values": [float(v or 0) for v in (raw_categories.get("values") or [])],
            }

        summary = get_dashboard_summary(current_user.id, year, month) or {}
        dashboard_summary.update(summary)

        if dashboard_summary.get("transactions_count", 0) == 0:
            latest_tx = (
                Transaction.query.filter_by(user_id=current_user.id)
                .filter(Transaction.date.isnot(None))
                .order_by(Transaction.date.desc())
                .first()
            )
            if latest_tx:
                year = latest_tx.date.year
                month = latest_tx.date.month
                raw_categories = get_category_expenses(current_user.id, year, month)
                if isinstance(raw_categories, dict):
                    category_expenses = {
                        "labels": list(raw_categories.get("labels") or []),
                        "values": [
                            float(v or 0) for v in (raw_categories.get("values") or [])
                        ],
                    }
                summary = get_dashboard_summary(current_user.id, year, month) or {}
                dashboard_summary.update(summary)
    except Exception as err:
        current_app.logger.exception("Analytics error: %s", err)
        flash("Не удалось загрузить данные аналитики.", "danger")

    return render_template(
        "analytics.html",
        monthly_summary=monthly_summary,
        category_expenses=category_expenses,
        dashboard_summary=dashboard_summary,
    )


>>>>>>> Stashed changes
# --- СОЗДАНИЕ СЧЕТА ---
@main_bp.route("/account/create", methods=["GET", "POST"])
@login_required
def create_account():
    form = AccountForm()
    if form.validate_on_submit():
        new_acc = Account(
            user_id=current_user.id,
            name=form.name.data.strip(),
            type=form.type.data,
            initial_balance=form.initial_balance.data,
        )
        db.session.add(new_acc)
        if _commit_or_rollback("Не удалось создать счёт."):
            flash("Счет успешно создан!", "success")
            return redirect(url_for("main.dashboard"))

    return render_template("create_account.html", form=form)


<<<<<<< Updated upstream
=======
# --- НАСТРОЙКИ ---
@main_bp.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    if request.method == "POST":
        action = request.form.get("action")
        if action == "profile":
            username = (request.form.get("username") or "").strip()
            email = (request.form.get("email") or "").strip().lower()
            if hasattr(current_user, "username"):
                current_user.username = username or None
            if email and email != current_user.email:
                if User.query.filter_by(email=email).first():
                    flash("Этот email уже занят.", "danger")
                    return redirect(url_for("main.settings"))
                current_user.email = email
            if _commit_or_rollback("Не удалось сохранить профиль."):
                flash("Профиль обновлён.", "success")
        elif action == "preferences":
            flash("Настройки отображения приняты.", "success")
        return redirect(url_for("main.settings"))

    return render_template("settings.html")


>>>>>>> Stashed changes
# --- СМЕНА ПАРОЛЯ ---
@main_bp.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    form = ChangePasswordForm()
    if form.validate_on_submit():
        if current_user.check_password(form.old_password.data):
            current_user.set_password(form.new_password.data)
            if _commit_or_rollback("Не удалось сменить пароль."):
                flash("Пароль успешно изменен!", "success")
                return redirect(url_for("main.dashboard"))
        else:
            flash("Неверный старый пароль.", "danger")
    return render_template("change_password.html", form=form)


# --- СБРОС ПАРОЛЯ ---
def _serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"])


def get_reset_token(user_email):
    return _serializer().dumps(user_email, salt="password-reset-salt")


@main_bp.route("/reset-password", methods=["GET", "POST"])
def reset_request():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    form = RequestResetForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email).first()
        if user:
            token = get_reset_token(user.email)
            reset_url = url_for("main.reset_token", token=token, _external=True)
            print(
                f"\n=== ССЫЛКА ДЛЯ СБРОСА ПАРОЛЯ ===\n{reset_url}\n=================================\n"
            )
            flash("Ссылка для сброса пароля отправлена в консоль терминала!", "info")
        else:
            flash("Пользователь с таким email не найден.", "danger")
    return render_template("reset_request.html", form=form)


@main_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_token(token):
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    try:
        email = _serializer().loads(token, salt="password-reset-salt", max_age=1800)
    except Exception:
        flash("Ссылка недействительна или устарела.", "danger")
        return redirect(url_for("main.reset_request"))

    form = ResetPasswordForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=email).first()
        if user:
            user.set_password(form.new_password.data)
            if _commit_or_rollback("Не удалось обновить пароль."):
                flash("Ваш пароль был обновлен! Теперь вы можете войти.", "success")
                return redirect(url_for("main.login"))

    return render_template("reset_token.html", form=form)