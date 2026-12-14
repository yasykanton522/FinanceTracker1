from flask import render_template, redirect, url_for, flash, request
from app.forms import ChangePasswordForm, RequestResetForm, ResetPasswordForm
from itsdangerous import URLSafeTimedSerializer
from app.transaction import get_transactions
from flask import Blueprint, render_template, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from app.extensions import db
from app.models import User, Account, Category
from app.forms import RegisterForm, LoginForm, AccountForm, TransactionForm
from app.budgets import get_budgets, get_budget_status
from app.analytics import (
    get_monthly_summary,
    get_category_expenses,
    get_dashboard_summary
)
from datetime import date
from app.transaction import add_transaction, get_transactions
from app.models import Account, Category
from app.finance_models import Transaction


main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    return redirect(url_for('main.login'))

# --- РЕГИСТРАЦИЯ ---
@main_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    
    form = RegisterForm()
    if form.validate_on_submit():
        if User.query.filter_by(email=form.email.data).first():
            flash('Этот email уже занят', 'danger')
            return redirect(url_for('main.register'))
        
        new_user = User(email=form.email.data)
        new_user.set_password(form.password.data)
        db.session.add(new_user)
        db.session.commit()
        
        # Автосоздание базовых категорий
        defaults = [('Еда', 'expense'), ('Транспорт', 'expense'), ('Зарплата', 'income')]
        for name, kind in defaults:
            db.session.add(Category(user_id=new_user.id, name=name, kind=kind))
        db.session.commit()
        
        flash('Регистрация успешна! Теперь войдите.', 'success')
        return redirect(url_for('main.login'))
        
    return render_template('register.html', form=form)

# --- ВХОД ---
@main_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
        
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and user.check_password(form.password.data):
            login_user(user)
            return redirect(url_for('main.dashboard'))
        else:
            flash('Неверный email или пароль', 'danger')
            
    return render_template('login.html', form=form)

# --- ВЫХОД ---
@main_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Вы вышли из системы', 'info')
    return redirect(url_for('main.login'))

# --- ЛИЧНЫЙ КАБИНЕТ (Счета) ---
@main_bp.route('/dashboard')
@login_required
def dashboard():
    accounts = Account.query.filter_by(user_id=current_user.id).all()
    categories = Category.query.filter_by(user_id=current_user.id).all()
    return render_template('dashboard.html', accounts=accounts, categories=categories)

# --- ОПЕРАЦИИ ---

@main_bp.route('/transactions')
@login_required
def transactions():
    page = request.args.get('page', 1, type=int)

    transactions_page = get_transactions(
        user_id=current_user.id,
        page=page
    )

    categories = Category.query.filter_by(
        user_id=current_user.id
    ).all()

    categories_by_id = {
        category.id: category.name
        for category in categories
    }

    return render_template(
        'transactions.html',
        transactions=transactions_page.items,
        pagination=transactions_page,
        categories_by_id=categories_by_id
    )


# --- ДОБАВЛЕНИЕ ОПЕРАЦИИ ---

@main_bp.route('/transactions/add', methods=['GET', 'POST'])
@login_required
def add_transaction_page():
    form = TransactionForm()

    accounts = Account.query.filter_by(
        user_id=current_user.id
    ).all()

    categories = Category.query.filter_by(
        user_id=current_user.id
    ).all()

    form.account_id.choices = [
        (account.id, account.name) for account in accounts
    ]

    form.category_id.choices = [
        (category.id, f"{category.name} ({'доход' if category.kind == 'income' else 'расход'})")
        for category in categories
    ]

    if not accounts:
        flash('Сначала создайте счёт.', 'warning')
        return redirect(url_for('main.create_account'))

    if form.validate_on_submit():
        try:
            add_transaction(
                user_id=current_user.id,
                account_id=form.account_id.data,
                category_id=form.category_id.data,
                amount=form.amount.data,
                kind=form.kind.data,
                date=form.date.data,
                comment=form.comment.data
            )

            flash('Операция успешно добавлена!', 'success')
            return redirect(url_for('main.transactions'))

        except ValueError as error:
            flash(str(error), 'danger')
            print("ОШИБКА ДОБАВЛЕНИЯ:", error)

    elif request.method == 'POST':
        print("ОШИБКИ ФОРМЫ:", form.errors)

    return render_template('transaction_form.html', form=form)

# --- УДАЛЕНИЕ ОПЕРАЦИИ ---

@main_bp.route('/transactions/<int:transaction_id>/delete', methods=['POST'])
@login_required
def delete_transaction(transaction_id):
    transaction = Transaction.query.filter_by(
        id=transaction_id,
        user_id=current_user.id
    ).first_or_404()

    db.session.delete(transaction)
    db.session.commit()

    flash('Операция успешно удалена!', 'success')
    return redirect(url_for('main.transactions'))

# --- БЮДЖЕТЫ ---
@main_bp.route('/budgets')
@login_required
def budgets():
    today = date.today()

    budgets_list = get_budgets(
        user_id=current_user.id,
        month=today.month,
        year=today.year
    )

    budgets_data = []

    for budget in budgets_list:
        status = get_budget_status(current_user.id, budget.id)

        budgets_data.append({
            "budget": budget,
            "status": status
        })

    return render_template(
        'budgets.html',
        budgets=budgets_data
    )


# --- АНАЛИТИКА ---
@main_bp.route('/analytics')
@login_required
def analytics():
    today = date.today()

    monthly_summary = get_monthly_summary(
        current_user.id,
        today.year
    )

    category_expenses = get_category_expenses(
        current_user.id,
        today.year,
        today.month
    )

    dashboard_summary = get_dashboard_summary(
        current_user.id,
        today.year,
        today.month
    )

    return render_template(
        'analytics.html',
        monthly_summary=monthly_summary,
        category_expenses=category_expenses,
        dashboard_summary=dashboard_summary
    )

# --- СОЗДАНИЕ СЧЕТА ---
@main_bp.route('/account/create', methods=['GET', 'POST'])
@login_required
def create_account():
    form = AccountForm()
    if form.validate_on_submit():
        new_acc = Account(
            user_id=current_user.id,
            name=form.name.data,
            type=form.type.data,
            initial_balance=form.initial_balance.data
        )
        db.session.add(new_acc)
        db.session.commit()
        flash('Счет успешно создан!', 'success')
        return redirect(url_for('main.dashboard'))
        
    return render_template('create_account.html', form=form)

# --- НАСТРОЙКИ ---
@main_bp.route('/settings')
@login_required
def settings():
    return render_template('settings.html')

# --- СМЕНА ПАРОЛЯ ---
@main_bp.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    form = ChangePasswordForm()
    if form.validate_on_submit():
        if current_user.check_password(form.old_password.data):
            current_user.set_password(form.new_password.data)
            db.session.commit()
            flash('Пароль успешно изменен!', 'success')
            return redirect(url_for('main.dashboard'))
        else:
            flash('Неверный старый пароль.', 'danger')
    return render_template('change_password.html', form=form)


# --- СБРОС ПАРОЛЯ (Генерация токена) ---
def get_reset_token(user_email, expires_sec=1800):
    s = URLSafeTimedSerializer('SECRET_KEY') # В реальном проекте берем из config
    return s.dumps(user_email, salt='password-reset-salt')

@main_bp.route('/reset-password', methods=['GET', 'POST'])
def reset_request():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    form = RequestResetForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user:
            token = get_reset_token(user.email)
            # В реальном проекте тут отправка на email. 
            # Для теста мы просто выведем ссылку в терминал!
            reset_url = url_for('main.reset_token', token=token, _external=True)
            print(f"\n=== ССЫЛКА ДЛЯ СБРОСА ПАРОЛЯ ===\n{reset_url}\n=================================\n")
            flash('Ссылка для сброса пароля отправлена в консоль терминала!', 'info')
        else:
            flash('Пользователь с таким email не найден.', 'danger')
    return render_template('reset_request.html', form=form)

@main_bp.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_token(token):
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    
    s = URLSafeTimedSerializer('SECRET_KEY')
    try:
        email = s.loads(token, salt='password-reset-salt', max_age=1800) # Живёт 30 минут
    except:
        flash('Ссылка недействительна или устарела.', 'danger')
        return redirect(url_for('main.reset_request'))

    form = ResetPasswordForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=email).first()
        if user:
            user.set_password(form.new_password.data)
            db.session.commit()
            flash('Ваш пароль был обновлен! Теперь вы можете войти.', 'success')
            return redirect(url_for('main.login'))
            
    return render_template('reset_token.html', form=form)