from datetime import date
from typing import Dict, Any, List
from collections import defaultdict
from models import db
from models.life import Income, Expense, Budget


def get_finance_summary(user_id: int, month_year: str = "") -> Dict[str, Any]:
    if not month_year:
        month_year = date.today().strftime("%Y-%m")

    incomes = Income.query.filter_by(user_id=user_id).order_by(Income.income_date.desc()).all()
    expenses = Expense.query.filter_by(user_id=user_id).order_by(Expense.expense_date.desc()).all()
    budgets = Budget.query.filter_by(user_id=user_id, month_year=month_year).all()

    month_incomes = [i for i in incomes if i.income_date.strftime("%Y-%m") == month_year]
    month_expenses = [e for e in expenses if e.expense_date.strftime("%Y-%m") == month_year]

    total_income = sum(i.amount for i in month_incomes)
    total_expense = sum(e.amount for e in month_expenses)
    net_savings = total_income - total_expense

    by_category: Dict[str, float] = defaultdict(float)
    for e in month_expenses:
        by_category[e.category] += e.amount

    alerts: List[str] = []
    budget_status = []
    for b in budgets:
        spent = by_category.get(b.category, 0.0)
        pct = round((spent / b.monthly_limit) * 100, 1) if b.monthly_limit > 0 else 0.0
        status = "ok"
        if pct >= 100:
            status = "exceeded"
            alerts.append(f"Budget exceeded for {b.category}: spent {spent:.0f} / {b.monthly_limit:.0f}.")
        elif pct >= 80:
            status = "warning"
            alerts.append(f"Approaching {b.category} budget limit ({pct}% used).")
        budget_status.append({
            "id": b.id,
            "category": b.category,
            "monthly_limit": b.monthly_limit,
            "spent": round(spent, 2),
            "pct_used": pct,
            "savings_target": b.savings_target,
            "status": status,
        })

    # Practical suggestions based on top spending category
    suggestions: List[str] = []
    if by_category:
        top_cat, top_amt = max(by_category.items(), key=lambda x: x[1])
        suggestions.append(
            f"Your highest spending category this month is {top_cat} ({top_amt:.0f}). "
            f"Setting a weekly cap on {top_cat} can improve monthly savings."
        )
    if total_income > 0 and net_savings < 0:
        suggestions.append("Expenses exceed income this month — review discretionary categories first.")

    return {
        "month_year": month_year,
        "total_income": round(total_income, 2),
        "total_expense": round(total_expense, 2),
        "net_savings": round(net_savings, 2),
        "by_category": {k: round(v, 2) for k, v in by_category.items()},
        "budgets": budget_status,
        "alerts": alerts,
        "suggestions": suggestions,
        "recent_incomes": [i.to_dict() for i in incomes[:10]],
        "recent_expenses": [e.to_dict() for e in expenses[:15]],
    }
