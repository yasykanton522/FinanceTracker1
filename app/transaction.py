from decimal import Decimal, InvalidOperation
from datetime import datetime, time, timezone

from .extensions import db
from .finance_models import Transaction
from .models import Account, Category


def validate_transaction(user_id, account_id, category_id, amount, kind):
    if kind not in ("income", "expense"):
        raise ValueError("Неверный тип операции")

    try:
        amount = Decimal(str(amount))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("Некорректная сумма")

    if not amount.is_finite() or amount <= 0:
        raise ValueError("Сумма должна быть положительной")

    account = Account.query.filter_by(
        id=account_id,
        user_id=user_id
    ).first()

    if account is None:
        raise ValueError("Счёт не найден")

    category = Category.query.filter_by(
        id=category_id,
        user_id=user_id
    ).first()

    if category is None:
        raise ValueError("Категория не найдена")

    if category.kind != kind:
        raise ValueError("Тип категории не соответствует операции")

    return amount


def _normalize_comment(comment):
    if comment is None:
        return None
    cleaned = str(comment).strip()
    return cleaned or None


def _normalize_date_bound(value, is_end=False):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    bound_time = time.max if is_end else time.min
    return datetime.combine(value, bound_time, tzinfo=timezone.utc)


def add_transaction(user_id, account_id, category_id,
                    amount, kind, date=None, comment=None):
    amount = validate_transaction(
        user_id, account_id, category_id, amount, kind
    )

    transaction = Transaction(
        user_id=user_id,
        account_id=account_id,
        category_id=category_id,
        amount=amount,
        kind=kind,
        date=date or datetime.now(timezone.utc),
        comment=_normalize_comment(comment)
    )

    db.session.add(transaction)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return transaction


def get_transactions(user_id, page=1, per_page=10,
                     search=None, category_id=None,
                     account_id=None, date_from=None,
                     date_to=None):
    query = Transaction.query.filter_by(user_id=user_id)

    if search and search.strip():
        query = query.filter(Transaction.comment.ilike(f"%{search.strip()}%"))

    if category_id is not None:
        query = query.filter_by(category_id=category_id)

    if account_id is not None:
        query = query.filter_by(account_id=account_id)

    start_dt = _normalize_date_bound(date_from, is_end=False)
    if start_dt is not None:
        query = query.filter(Transaction.date >= start_dt)

    end_dt = _normalize_date_bound(date_to, is_end=True)
    if end_dt is not None:
        query = query.filter(Transaction.date <= end_dt)

    return query.order_by(
        Transaction.date.desc()
    ).paginate(
        page=page,
        per_page=per_page,
        error_out=False
    )


def update_transaction(user_id, transaction_id, **changes):
    transaction = Transaction.query.filter_by(
        id=transaction_id,
        user_id=user_id
    ).first()

    if transaction is None:
        raise ValueError("Транзакция не найдена")

    account_id = changes.get("account_id", transaction.account_id)
    category_id = changes.get("category_id", transaction.category_id)
    amount = changes.get("amount", transaction.amount)
    kind = changes.get("kind", transaction.kind)

    amount = validate_transaction(
        user_id, account_id, category_id, amount, kind
    )

    transaction.account_id = account_id
    transaction.category_id = category_id
    transaction.amount = amount
    transaction.kind = kind

    if "date" in changes and changes["date"] is not None:
        transaction.date = changes["date"]

    if "comment" in changes:
        transaction.comment = _normalize_comment(changes["comment"])

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return transaction


def delete_transaction(user_id, transaction_id):
    transaction = Transaction.query.filter_by(
        id=transaction_id,
        user_id=user_id
    ).first()

    if transaction is None:
        raise ValueError("Транзакция не найдена")

    db.session.delete(transaction)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise


def calculate_account_balance(user_id, account_id):
    account = Account.query.filter_by(
        id=account_id,
        user_id=user_id
    ).first()

    if account is None:
        raise ValueError("Счёт не найден")

    income = db.session.query(
        db.func.coalesce(db.func.sum(Transaction.amount), 0)
    ).filter_by(
        user_id=user_id,
        account_id=account_id,
        kind="income"
    ).scalar()

    expense = db.session.query(
        db.func.coalesce(db.func.sum(Transaction.amount), 0)
    ).filter_by(
        user_id=user_id,
        account_id=account_id,
        kind="expense"
    ).scalar()

    initial = Decimal(str(account.initial_balance or 0))
    return initial + Decimal(str(income or 0)) - Decimal(str(expense or 0))


def get_accounts_with_balances(user_id):
    accounts = Account.query.filter_by(user_id=user_id).all()
    result = []
    for account in accounts:
        balance = calculate_account_balance(user_id, account.id)
        result.append({
            "account": account,
            "balance": balance,
        })
    return result