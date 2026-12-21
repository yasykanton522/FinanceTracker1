from decimal import Decimal, InvalidOperation

from .extensions import db
from .finance_models import BudgetLimit, Transaction
from .models import Category


def _parse_int_strict(value, label):
    if isinstance(value, bool) or value is None:
        raise ValueError(f"Некорректное значение: {label}")
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValueError(f"Некорректное значение: {label}")


def validate_budget(user_id, category_id, amount, month, year):
    try:
        amount = Decimal(str(amount))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("Некорректная сумма лимита")

    if not amount.is_finite() or amount <= 0:
        raise ValueError("Лимит должен быть положительным")

    month = _parse_int_strict(month, "месяц")
    year = _parse_int_strict(year, "год")

    if not 1 <= month <= 12:
        raise ValueError("Месяц должен быть от 1 до 12")

    if not 2000 <= year <= 2100:
        raise ValueError("Некорректный год")

    category = Category.query.filter_by(
        id=category_id,
        user_id=user_id
    ).first()

    if category is None:
        raise ValueError("Категория не найдена")

    if category.kind != "expense":
        raise ValueError("Лимит можно установить только для расходов")

    return amount, month, year


def add_budget(user_id, category_id, amount, month, year):
    amount, month, year = validate_budget(
        user_id, category_id, amount, month, year
    )

    existing = BudgetLimit.query.filter_by(
        user_id=user_id,
        category_id=category_id,
        month=month,
        year=year
    ).first()

    if existing:
        raise ValueError("Лимит для этой категории уже существует")

    budget = BudgetLimit(
        user_id=user_id,
        category_id=category_id,
        amount=amount,
        month=month,
        year=year
    )

    db.session.add(budget)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return budget


def upsert_budget_limit(user_id, category_id, amount, month, year):
    amount, month, year = validate_budget(
        user_id, category_id, amount, month, year
    )

    budget = BudgetLimit.query.filter_by(
        user_id=user_id,
        category_id=category_id,
        month=month,
        year=year
    ).first()

    if budget is None:
        budget = BudgetLimit(
            user_id=user_id,
            category_id=category_id,
            amount=amount,
            month=month,
            year=year
        )
        db.session.add(budget)
    else:
        budget.amount = amount

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return budget


def get_budgets(user_id, month=None, year=None):
    query = BudgetLimit.query.filter_by(user_id=user_id)

    if month is not None:
        query = query.filter_by(month=_parse_int_strict(month, "месяц"))

    if year is not None:
        query = query.filter_by(year=_parse_int_strict(year, "год"))

    return query.order_by(
        BudgetLimit.year.desc(),
        BudgetLimit.month.desc()
    ).all()


def update_budget(user_id, budget_id, **changes):
    budget = BudgetLimit.query.filter_by(
        id=budget_id,
        user_id=user_id
    ).first()

    if budget is None:
        raise ValueError("Лимит не найден")

    category_id = changes.get("category_id", budget.category_id)
    amount = changes.get("amount", budget.amount)
    month = changes.get("month", budget.month)
    year = changes.get("year", budget.year)

    amount, month, year = validate_budget(
        user_id, category_id, amount, month, year
    )

    duplicate = BudgetLimit.query.filter(
        BudgetLimit.user_id == user_id,
        BudgetLimit.category_id == category_id,
        BudgetLimit.month == month,
        BudgetLimit.year == year,
        BudgetLimit.id != budget_id
    ).first()

    if duplicate:
        raise ValueError("Такой лимит уже существует")

    budget.category_id = category_id
    budget.amount = amount
    budget.month = month
    budget.year = year

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return budget


def delete_budget(user_id, budget_id):
    budget = BudgetLimit.query.filter_by(
        id=budget_id,
        user_id=user_id
    ).first()

    if budget is None:
        raise ValueError("Лимит не найден")

    db.session.delete(budget)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise


def get_budget_status(user_id, budget_id):
    budget = BudgetLimit.query.filter_by(
        id=budget_id,
        user_id=user_id
    ).first()

    if budget is None:
        raise ValueError("Лимит не найден")

    spent = db.session.query(
        db.func.coalesce(db.func.sum(Transaction.amount), 0)
    ).filter(
        Transaction.user_id == user_id,
        Transaction.category_id == budget.category_id,
        Transaction.kind == "expense",
        db.extract("month", Transaction.date) == budget.month,
        db.extract("year", Transaction.date) == budget.year
    ).scalar()

    spent = Decimal(str(spent or 0))
    limit = Decimal(str(budget.amount or 0))
    remaining = limit - spent
    percent = float(spent / limit * 100) if limit > 0 else 0.0

    return {
        "budget": limit,
        "spent": spent,
        "remaining": remaining,
        "percent": round(percent, 2),
        "exceeded": spent > limit
    }


def get_budgets_overview(user_id, month, year):
    budgets = get_budgets(user_id, month=month, year=year)
    categories = {
        c.id: c.name
        for c in Category.query.filter_by(user_id=user_id).all()
    }

    total_budget = Decimal("0")
    spent_total = Decimal("0")
    items = []

    for budget in budgets:
        status = get_budget_status(user_id, budget.id)
        total_budget += status["budget"]
        spent_total += status["spent"]
        items.append({
            "id": budget.id,
            "category_id": budget.category_id,
            "name": categories.get(budget.category_id, "Без категории"),
            "limit": status["budget"],
            "spent": status["spent"],
            "remaining": status["remaining"],
            "percent": status["percent"],
            "exceeded": status["exceeded"],
        })

    return {
        "total_budget": total_budget,
        "spent_total": spent_total,
        "remaining_total": total_budget - spent_total,
        "category_budgets": items,
    }