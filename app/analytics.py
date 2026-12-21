from decimal import Decimal, InvalidOperation

from .extensions import db
from .finance_models import Transaction
from .models import Category

MONTH_LABELS = [
    "Январь", "Февраль", "Март", "Апрель",
    "Май", "Июнь", "Июль", "Август",
    "Сентябрь", "Октябрь", "Ноябрь", "Декабрь",
]


def _to_decimal(value) -> Decimal:
    if value is None:
        return Decimal("0")
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return Decimal("0")


def get_monthly_summary(user_id: int, year: int) -> dict:
    income_data = [Decimal("0") for _ in range(12)]
    expense_data = [Decimal("0") for _ in range(12)]

    transactions = (
        Transaction.query.filter(
            Transaction.user_id == user_id,
            Transaction.date.isnot(None),
            db.extract("year", Transaction.date) == year,
        )
        .all()
    )

    for transaction in transactions:
        tx_date = getattr(transaction, "date", None)
        if tx_date is None:
            continue

        month_index = tx_date.month - 1
        if not 0 <= month_index <= 11:
            continue

        amount = _to_decimal(transaction.amount)
        if transaction.kind == "income":
            income_data[month_index] += amount
        elif transaction.kind == "expense":
            expense_data[month_index] += amount

    return {
        "labels": list(MONTH_LABELS),
        "income": [float(value) for value in income_data],
        "expenses": [float(value) for value in expense_data],
    }


def get_category_expenses(user_id: int, year: int, month: int) -> dict:
    results = (
        db.session.query(
            Category.name,
            db.func.coalesce(db.func.sum(Transaction.amount), 0),
        )
        .join(
            Transaction,
            Transaction.category_id == Category.id,
        )
        .filter(
            Transaction.user_id == user_id,
            Transaction.kind == "expense",
            Transaction.category_id.isnot(None),
            Category.user_id == user_id,
            db.extract("year", Transaction.date) == year,
            db.extract("month", Transaction.date) == month,
        )
        .group_by(
            Category.id,
            Category.name,
        )
        .all()
    )

    labels = []
    values = []
    for name, total in results:
        labels.append(str(name) if name is not None else "Без категории")
        values.append(float(_to_decimal(total)))

    return {
        "labels": labels,
        "values": values,
    }


def get_dashboard_summary(user_id: int, year: int, month: int) -> dict:
    transactions = (
        Transaction.query.filter(
            Transaction.user_id == user_id,
            Transaction.date.isnot(None),
            db.extract("year", Transaction.date) == year,
            db.extract("month", Transaction.date) == month,
        )
        .all()
    )

    income = Decimal("0")
    expenses = Decimal("0")

    for transaction in transactions:
        amount = _to_decimal(transaction.amount)
        if transaction.kind == "income":
            income += amount
        elif transaction.kind == "expense":
            expenses += amount

    return {
        "income": float(income),
        "expenses": float(expenses),
        "balance": float(income - expenses),
        "transactions_count": len(transactions),
    }