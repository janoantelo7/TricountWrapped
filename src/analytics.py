"""Analytics engine for transforming Tricount data into a Wrapped report."""

from __future__ import annotations

import calendar
import json
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any, Literal

from src.models import (
    SKIP_REASON_INVALID_AMOUNT,
    SKIP_REASON_INVALID_DATE,
    SKIP_REASON_MALFORMED_ENTRY,
    SKIP_REASON_MISSING_AMOUNT,
    SKIP_REASON_MISSING_DATE,
    Expense,
    Participant,
    TricountData,
)

REPORT_SCHEMA_VERSION = "1.2"

TWO_DECIMALS = Decimal("0.01")
ZERO = Decimal("0.00")
HUNDRED = Decimal("100")

_REIMBURSEMENT_ENTRY_TYPES = frozenset({"BALANCE", "REIMBURSEMENT", "SETTLEMENT"})
_INCOME_ENTRY_TYPES = frozenset({"INCOME"})
_EXCLUDED_ENTRY_TYPES = _REIMBURSEMENT_ENTRY_TYPES | _INCOME_ENTRY_TYPES

EXCLUSION_REASON_INACTIVE_STATUS = "inactive_status"
EXCLUSION_REASON_INCOME = "income"
EXCLUSION_REASON_REIMBURSEMENT = "reimbursement"
EXCLUSION_REASON_ZERO_AMOUNT = "zero_amount"
EXCLUSION_REASON_POSITIVE_AMOUNT = "positive_amount"
EXCLUSION_REASON_OUTSIDE_PERIOD = "outside_period"

EXCLUSION_REASON_LABELS: dict[str, str] = {
    SKIP_REASON_MALFORMED_ENTRY: "Entradas malformadas al parsear",
    SKIP_REASON_MISSING_AMOUNT: "Entradas sin importe (amount.value)",
    SKIP_REASON_INVALID_AMOUNT: "Entradas con importe inválido (amount.value)",
    SKIP_REASON_MISSING_DATE: "Entradas sin fecha (date)",
    SKIP_REASON_INVALID_DATE: "Entradas con fecha inválida (date)",
    EXCLUSION_REASON_INACTIVE_STATUS: "Entradas eliminadas o inactivas (status != ACTIVE)",
    EXCLUSION_REASON_INCOME: "Ingresos (INCOME)",
    EXCLUSION_REASON_REIMBURSEMENT: "Reembolsos / liquidaciones (BALANCE)",
    EXCLUSION_REASON_ZERO_AMOUNT: "Entradas con importe cero",
    EXCLUSION_REASON_POSITIVE_AMOUNT: (
        "Importe positivo no marcado como INCOME/BALANCE (posible reembolso)"
    ),
    EXCLUSION_REASON_OUTSIDE_PERIOD: "Gastos válidos fuera del año seleccionado",
}

_GENERIC_OTHER_CATEGORIES = frozenset({"OTHER", "GENERAL", "UNCATEGORIZED", ""})

_CATEGORY_LABELS: dict[str, str] = {
    "FOOD_AND_DRINK": "Restaurantes y bares",
    "FOOD": "Restaurantes y bares",
    "RESTAURANTS": "Restaurantes y bares",
    "GROCERIES": "Supermercado",
    "TRANSPORT": "Transporte",
    "TRAVEL": "Alojamiento",
    "ENTERTAINMENT": "Entretenimiento",
    "SHOPPING": "Compras",
    "ACCOMMODATION": "Alojamiento",
    "HOUSING": "Alquiler y cargos",
    "HOME": "Alquiler y cargos",
    "RENT": "Alquiler y cargos",
    "UTILITIES": "Alquiler y cargos",
    "BILLS": "Alquiler y cargos",
    "BILLING": "Alquiler y cargos",
    "HEALTH": "Asistencia sanitaria",
    "HEALTHCARE": "Asistencia sanitaria",
    "PHARMACY": "Asistencia sanitaria",
    "SPORTS": "Deporte",
    "GIFTS": "Regalos",
    "SUBSCRIPTIONS": "Suscripciones",
    "EDUCATION": "Educación",
    "PETS": "Mascotas",
    "PERSONAL_CARE": "Asistencia sanitaria",
    "FINANCE": "Seguros",
    "INSURANCE": "Seguros",
    "ADMINISTRATION": "Seguros",
    "TAXES": "Impuestos",
    "CHILDCARE": "Familia",
    "SERVICES": "Servicios",
    "ELECTRONICS": "Electrónica",
    "CLOTHING": "Ropa",
    "FUEL": "Combustible",
    "CULTURE": "Entretenimiento",
    "OTHER": "Otro",
    "GENERAL": "Otro",
    "UNCATEGORIZED": "Otro",
}

_CURRENCY_SYMBOLS: dict[str, str] = {
    "EUR": "€",
    "USD": "$",
    "GBP": "£",
}

_MONTH_LABELS: dict[int, tuple[str, str]] = {
    1: ("Ene", "Enero"),
    2: ("Feb", "Febrero"),
    3: ("Mar", "Marzo"),
    4: ("Abr", "Abril"),
    5: ("May", "Mayo"),
    6: ("Jun", "Junio"),
    7: ("Jul", "Julio"),
    8: ("Ago", "Agosto"),
    9: ("Sep", "Septiembre"),
    10: ("Oct", "Octubre"),
    11: ("Nov", "Noviembre"),
    12: ("Dic", "Diciembre"),
}

_WEEKDAY_LABELS: dict[int, tuple[str, str]] = {
    0: ("L", "Lunes"),
    1: ("M", "Martes"),
    2: ("X", "Miércoles"),
    3: ("J", "Jueves"),
    4: ("V", "Viernes"),
    5: ("S", "Sábado"),
    6: ("D", "Domingo"),
}


class EmptyPeriodError(ValueError):
    """Raised when no valid expenses exist for the requested reporting period."""

    def __init__(
        self,
        message: str,
        *,
        exclusions: ExclusionsSummary | None = None,
    ) -> None:
        super().__init__(message)
        self.exclusions = exclusions


@dataclass(frozen=True)
class FunComparison:
    """Relatable item count equivalent to the total amount spent."""

    label: str
    count: int
    unit_price: Decimal

    def to_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "count": self.count,
            "unit_price": float(self.unit_price),
        }


@dataclass(frozen=True)
class ReportMeta:
    """Metadata describing the Tricount and reporting period."""

    title: str
    emoji: str | None
    period_label: str
    is_all_time: bool
    year: int | None
    currency: str
    currency_symbol: str
    participants: tuple[str, ...]
    generated_at: str
    schema_version: str = REPORT_SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "title": self.title,
            "emoji": self.emoji,
            "period_label": self.period_label,
            "is_all_time": self.is_all_time,
            "year": self.year,
            "currency": self.currency,
            "currency_symbol": self.currency_symbol,
            "participants": list(self.participants),
            "generated_at": self.generated_at,
        }


@dataclass(frozen=True)
class ReportTotals:
    """Aggregate spending totals for the period."""

    total_spent: Decimal
    total_spent_formatted: str
    expense_count: int
    average_ticket: Decimal
    average_ticket_formatted: str
    fun_comparison: FunComparison

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_spent": float(self.total_spent),
            "total_spent_formatted": self.total_spent_formatted,
            "expense_count": self.expense_count,
            "average_ticket": float(self.average_ticket),
            "average_ticket_formatted": self.average_ticket_formatted,
            "fun_comparison": self.fun_comparison.to_dict(),
        }


@dataclass(frozen=True)
class PayerStat:
    """Per-payer spending breakdown."""

    id: str
    name: str
    count: int
    count_pct: Decimal
    total: Decimal
    total_formatted: str
    total_pct: Decimal
    avg_ticket: Decimal
    avg_ticket_formatted: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "count": self.count,
            "count_pct": float(self.count_pct),
            "total": float(self.total),
            "total_formatted": self.total_formatted,
            "total_pct": float(self.total_pct),
            "avg_ticket": float(self.avg_ticket),
            "avg_ticket_formatted": self.avg_ticket_formatted,
        }


@dataclass(frozen=True)
class RivalryReport:
    """Comparison of how often and how much each participant paid."""

    payers: tuple[PayerStat, ...]
    top_by_count_name: str
    top_by_amount_name: str
    tagline: str
    top_by_count_id: str | None = None
    top_by_amount_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "payers": [payer.to_dict() for payer in self.payers],
            "top_by_count_id": self.top_by_count_id,
            "top_by_count_name": self.top_by_count_name,
            "top_by_amount_id": self.top_by_amount_id,
            "top_by_amount_name": self.top_by_amount_name,
            "tagline": self.tagline,
        }


@dataclass(frozen=True)
class MonthStat:
    """Spending totals for a single calendar month or year-month bucket."""

    month: int
    short_label: str
    label: str
    total: Decimal
    total_formatted: str
    count: int
    year: int | None = None
    key: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "month": self.month,
            "year": self.year,
            "key": self.key,
            "short_label": self.short_label,
            "label": self.label,
            "total": float(self.total),
            "total_formatted": self.total_formatted,
            "count": self.count,
        }


@dataclass(frozen=True)
class MonthlyReport:
    """Monthly spending distribution and extremes (12 months for single-year, YYYY-MM for multi-year)."""

    months: tuple[MonthStat, ...]
    peak_month: MonthStat
    quietest_month: MonthStat
    quietest_active_month: MonthStat | None
    is_multi_year: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "months": [item.to_dict() for item in self.months],
            "peak_month": self.peak_month.to_dict(),
            "quietest_month": self.quietest_month.to_dict(),
            "quietest_active_month": (
                self.quietest_active_month.to_dict()
                if self.quietest_active_month is not None
                else None
            ),
            "is_multi_year": self.is_multi_year,
        }


@dataclass(frozen=True)
class CategoryItem:
    """Aggregated expense category metrics."""

    key: str
    display_label: str
    count: int
    count_pct: Decimal
    total: Decimal
    total_formatted: str
    total_pct: Decimal

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "display_label": self.display_label,
            "count": self.count,
            "count_pct": float(self.count_pct),
            "total": float(self.total),
            "total_formatted": self.total_formatted,
            "total_pct": float(self.total_pct),
        }


@dataclass(frozen=True)
class CategoriesReport:
    """Expense categories ranked by total amount and by frequency (top 5 and full lists)."""

    by_amount: tuple[CategoryItem, ...]
    by_frequency: tuple[CategoryItem, ...]
    all_by_amount: tuple[CategoryItem, ...] = ()
    all_by_count: tuple[CategoryItem, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "by_amount": [item.to_dict() for item in self.by_amount],
            "by_frequency": [item.to_dict() for item in self.by_frequency],
            "all_by_amount": [item.to_dict() for item in self.all_by_amount],
            "all_by_count": [item.to_dict() for item in self.all_by_count],
        }


@dataclass(frozen=True)
class EpicExpense:
    """Top individual high-value expense entry."""

    rank: int
    description: str
    amount: Decimal
    amount_formatted: str
    date: str
    date_formatted: str
    payer_name: str
    category: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "rank": self.rank,
            "description": self.description,
            "amount": float(self.amount),
            "amount_formatted": self.amount_formatted,
            "date": self.date,
            "date_formatted": self.date_formatted,
            "payer_name": self.payer_name,
            "category": self.category,
        }


@dataclass(frozen=True)
class SmallestExpense:
    """Lowest individual valid expense entry."""

    description: str
    amount: Decimal
    amount_formatted: str
    date: str
    date_formatted: str
    payer_name: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "description": self.description,
            "amount": float(self.amount),
            "amount_formatted": self.amount_formatted,
            "date": self.date,
            "date_formatted": self.date_formatted,
            "payer_name": self.payer_name,
        }


@dataclass(frozen=True)
class WeekdayStat:
    """Spending totals for a single day of the week (0=Monday .. 6=Sunday)."""

    weekday: int
    short_label: str
    label: str
    total: Decimal
    total_formatted: str
    count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "weekday": self.weekday,
            "short_label": self.short_label,
            "label": self.label,
            "total": float(self.total),
            "total_formatted": self.total_formatted,
            "count": self.count,
        }


@dataclass(frozen=True)
class SpendingStreak:
    """Longest sequence of consecutive calendar days with at least one expense."""

    days: int
    start_date: str
    end_date: str
    range_formatted: str
    expense_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "days": self.days,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "range_formatted": self.range_formatted,
            "expense_count": self.expense_count,
        }


@dataclass(frozen=True)
class HabitsReport:
    """Weekday spending distribution and streak habits."""

    weekdays: tuple[WeekdayStat, ...]
    favorite_weekday: WeekdayStat
    longest_streak: SpendingStreak

    def to_dict(self) -> dict[str, Any]:
        return {
            "weekdays": [item.to_dict() for item in self.weekdays],
            "favorite_weekday": self.favorite_weekday.to_dict(),
            "longest_streak": self.longest_streak.to_dict(),
        }


@dataclass(frozen=True)
class HighlightItem:
    """Single key-value highlight for the final summary card."""

    label: str
    value: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "value": self.value,
        }


@dataclass(frozen=True)
class SummaryReport:
    """Couple archetype and key highlights for the final receipt slide."""

    archetype_title: str
    archetype_subtitle: str
    highlights: tuple[HighlightItem, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "archetype_title": self.archetype_title,
            "archetype_subtitle": self.archetype_subtitle,
            "highlights": [item.to_dict() for item in self.highlights],
        }


@dataclass(frozen=True)
class ExclusionReasonStat:
    """Count of excluded entries grouped under a single reason."""

    reason: str
    label: str
    count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "reason": self.reason,
            "label": self.label,
            "count": self.count,
        }


@dataclass(frozen=True)
class ExclusionsSummary:
    """Summary of raw and parsed entries excluded from analytics."""

    total_excluded: int
    parse_skipped: int
    filtered_invalid: int
    outside_period: int
    by_reason: tuple[ExclusionReasonStat, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_excluded": self.total_excluded,
            "parse_skipped": self.parse_skipped,
            "filtered_invalid": self.filtered_invalid,
            "outside_period": self.outside_period,
            "by_reason": [item.to_dict() for item in self.by_reason],
        }


@dataclass(frozen=True)
class ParticipantBalance:
    """Real expense balance for a single participant derived from Allocations."""

    id: str
    name: str
    paid: Decimal
    paid_formatted: str
    owed: Decimal
    owed_formatted: str
    net_balance: Decimal
    net_balance_formatted: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "paid": float(self.paid),
            "paid_formatted": self.paid_formatted,
            "owed": float(self.owed),
            "owed_formatted": self.owed_formatted,
            "net_balance": float(self.net_balance),
            "net_balance_formatted": self.net_balance_formatted,
        }


@dataclass(frozen=True)
class SettlementTransfer:
    """Suggested settlement transfer from a debtor to a creditor."""

    from_id: str
    from_name: str
    to_id: str
    to_name: str
    amount: Decimal
    amount_formatted: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "from_id": self.from_id,
            "from_name": self.from_name,
            "to_id": self.to_id,
            "to_name": self.to_name,
            "amount": float(self.amount),
            "amount_formatted": self.amount_formatted,
        }


@dataclass(frozen=True)
class BalancesReport:
    """Real participant balances and simplified who-owes-whom settlements."""

    has_allocations: bool
    covered_expense_count: int
    total_expense_count: int
    participants: tuple[ParticipantBalance, ...]
    settlements: tuple[SettlementTransfer, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "has_allocations": self.has_allocations,
            "covered_expense_count": self.covered_expense_count,
            "total_expense_count": self.total_expense_count,
            "participants": [item.to_dict() for item in self.participants],
            "settlements": [item.to_dict() for item in self.settlements],
        }


_EMPTY_BALANCES = BalancesReport(
    has_allocations=False,
    covered_expense_count=0,
    total_expense_count=0,
    participants=(),
    settlements=(),
)


_EMPTY_EXCLUSIONS = ExclusionsSummary(
    total_excluded=0,
    parse_skipped=0,
    filtered_invalid=0,
    outside_period=0,
    by_reason=(),
)


@dataclass(frozen=True)
class FirstExpense:
    """Chronologically first valid expense in the reporting period."""

    description: str
    amount: Decimal
    amount_formatted: str
    currency: str
    date: str
    date_formatted: str
    date_long_formatted: str
    payer_id: str
    payer_name: str
    participants: tuple[str, ...]
    participant_count: int
    category: str
    category_key: str
    days_into_year: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "description": self.description,
            "amount": float(self.amount),
            "amount_formatted": self.amount_formatted,
            "currency": self.currency,
            "date": self.date,
            "date_formatted": self.date_formatted,
            "date_long_formatted": self.date_long_formatted,
            "payer_id": self.payer_id,
            "payer_name": self.payer_name,
            "participants": list(self.participants),
            "participant_count": self.participant_count,
            "category": self.category,
            "category_key": self.category_key,
            "days_into_year": self.days_into_year,
        }


@dataclass(frozen=True)
class CalendarDay:
    """Spending summary and heat intensity for a single active calendar day."""

    date: str
    date_formatted: str
    count: int
    total: Decimal
    total_formatted: str
    intensity: int
    in_longest_streak: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "date": self.date,
            "date_formatted": self.date_formatted,
            "count": self.count,
            "total": float(self.total),
            "total_formatted": self.total_formatted,
            "intensity": self.intensity,
            "in_longest_streak": self.in_longest_streak,
        }


@dataclass(frozen=True)
class CalendarMonth:
    """Precomputed calendar grid metadata and summary for one month (1..12)."""

    year: int
    month: int
    key: str
    short_label: str
    label: str
    days_in_month: int
    first_weekday: int
    active_days: int
    expense_count: int
    total: Decimal
    total_formatted: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "year": self.year,
            "month": self.month,
            "key": self.key,
            "short_label": self.short_label,
            "label": self.label,
            "days_in_month": self.days_in_month,
            "first_weekday": self.first_weekday,
            "active_days": self.active_days,
            "expense_count": self.expense_count,
            "total": float(self.total),
            "total_formatted": self.total_formatted,
        }


@dataclass(frozen=True)
class CalendarReport:
    """Daily spending heatmap and 12-month mini-calendar grid metadata."""

    display_year: int
    is_multi_year: bool
    years: tuple[int, ...]
    months: tuple[CalendarMonth, ...]
    days: dict[str, CalendarDay]
    active_days: int
    display_year_active_days: int
    days_in_display_year: int
    active_days_pct: Decimal
    busiest_day: CalendarDay | None
    longest_streak: SpendingStreak

    def to_dict(self) -> dict[str, Any]:
        return {
            "display_year": self.display_year,
            "is_multi_year": self.is_multi_year,
            "years": list(self.years),
            "months": [item.to_dict() for item in self.months],
            "days": {iso_day: item.to_dict() for iso_day, item in self.days.items()},
            "active_days": self.active_days,
            "display_year_active_days": self.display_year_active_days,
            "days_in_display_year": self.days_in_display_year,
            "active_days_pct": float(self.active_days_pct),
            "busiest_day": self.busiest_day.to_dict() if self.busiest_day is not None else None,
            "longest_streak": self.longest_streak.to_dict(),
        }


@dataclass(frozen=True)
class PersonalityCodeLetter:
    """Single letter in the 4-letter financial MBTI personality code."""

    letter: str
    axis: str
    label: str
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "letter": self.letter,
            "axis": self.axis,
            "label": self.label,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class PersonalityTrait:
    """Bipolar financial personality axis with integer 0..100 percentages."""

    key: str
    label: str
    left_letter: str
    left_label: str
    left_pct: int
    right_letter: str
    right_label: str
    right_pct: int
    score: int
    dominant_side: str
    dominant_pct: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "label": self.label,
            "left_letter": self.left_letter,
            "left_label": self.left_label,
            "left_pct": self.left_pct,
            "right_letter": self.right_letter,
            "right_label": self.right_label,
            "right_pct": self.right_pct,
            "score": self.score,
            "dominant_side": self.dominant_side,
            "dominant_pct": self.dominant_pct,
        }


@dataclass(frozen=True)
class PersonalityReport:
    """Deterministic 4-letter Spanish financial personality profile and aura palette."""

    code: str
    archetype_key: str
    title: str
    tagline: str
    description: str
    aura_colors: tuple[str, str]
    legend: tuple[PersonalityCodeLetter, ...]
    traits: tuple[PersonalityTrait, ...]
    is_solo: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "archetype_key": self.archetype_key,
            "title": self.title,
            "tagline": self.tagline,
            "description": self.description,
            "aura_colors": list(self.aura_colors),
            "legend": [item.to_dict() for item in self.legend],
            "traits": [item.to_dict() for item in self.traits],
            "is_solo": self.is_solo,
        }


@dataclass(frozen=True)
class WrappedReport:
    """Complete Tricount Wrapped analytics payload."""

    meta: ReportMeta
    totals: ReportTotals
    rivalry: RivalryReport
    monthly: MonthlyReport
    categories: CategoriesReport
    epic_expenses: tuple[EpicExpense, ...]
    smallest_expense: SmallestExpense
    habits: HabitsReport
    summary: SummaryReport
    exclusions: ExclusionsSummary = _EMPTY_EXCLUSIONS
    balances: BalancesReport = _EMPTY_BALANCES
    first_expense: FirstExpense | None = None
    calendar: CalendarReport | None = None
    personality: PersonalityReport | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize the complete report into a JSON-compatible dictionary."""
        return {
            "meta": self.meta.to_dict(),
            "totals": self.totals.to_dict(),
            "rivalry": self.rivalry.to_dict(),
            "monthly": self.monthly.to_dict(),
            "categories": self.categories.to_dict(),
            "epic_expenses": [item.to_dict() for item in self.epic_expenses],
            "smallest_expense": self.smallest_expense.to_dict(),
            "habits": self.habits.to_dict(),
            "summary": self.summary.to_dict(),
            "exclusions": self.exclusions.to_dict(),
            "balances": self.balances.to_dict(),
            "first_expense": self.first_expense.to_dict() if self.first_expense is not None else None,
            "calendar": self.calendar.to_dict() if self.calendar is not None else None,
            "personality": self.personality.to_dict() if self.personality is not None else None,
        }


def _quantize(value: Decimal) -> Decimal:
    """Quantize a Decimal amount to two decimal places using ROUND_HALF_UP."""
    quantized = value.quantize(TWO_DECIMALS, rounding=ROUND_HALF_UP)
    return ZERO if quantized == ZERO else quantized


def _get_currency_symbol(currency: str) -> str:
    """Resolve display symbol for an ISO currency code."""
    code = (currency or "EUR").strip().upper() or "EUR"
    return _CURRENCY_SYMBOLS.get(code, code)


def normalize_description(text: str) -> str:
    """Normalize an expense description by removing accents, lowercasing, and collapsing whitespace."""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped_accents = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(stripped_accents.lower().split())


def load_aliases(path: Path | None) -> dict[str, dict[str, str]]:
    """Load concept aliases from JSON, supporting both structured and flat schemas."""
    if path is None:
        return {"exact": {}, "contains": {}}

    file_path = Path(path)
    raw_content = file_path.read_text(encoding="utf-8")
    parsed = json.loads(raw_content)

    if not isinstance(parsed, dict):
        raise ValueError("Aliases JSON must be an object mapping variants to canonical names.")

    is_structured = (
        ("exact" in parsed and isinstance(parsed["exact"], dict))
        or ("contains" in parsed and isinstance(parsed["contains"], dict))
        or (len(parsed) > 0 and set(parsed.keys()).issubset({"exact", "contains"}))
    )

    exact_raw: dict[str, Any]
    contains_raw: dict[str, Any]

    if is_structured:
        exact_candidate = parsed.get("exact", {})
        contains_candidate = parsed.get("contains", {})
        if not isinstance(exact_candidate, dict) or not isinstance(contains_candidate, dict):
            raise ValueError("Structured aliases must map 'exact' and 'contains' to JSON objects.")
        exact_raw = exact_candidate
        contains_raw = contains_candidate
    else:
        exact_raw = parsed
        contains_raw = {}

    return {
        "exact": _normalize_alias_section(exact_raw, "exact"),
        "contains": _normalize_alias_section(contains_raw, "contains"),
    }


def _normalize_alias_section(mapping: dict[str, Any], section_name: str) -> dict[str, str]:
    """Validate and normalize keys in a single alias mapping section."""
    normalized_map: dict[str, str] = {}
    for key, value in mapping.items():
        if not isinstance(key, str) or not isinstance(value, str):
            raise ValueError(f"Alias entries in '{section_name}' must map strings to strings.")
        norm_key = normalize_description(key)
        canonical = " ".join(value.split())
        if norm_key and canonical:
            normalized_map[norm_key] = canonical
    return normalized_map


def apply_aliases(normalized: str, aliases: dict[str, dict[str, str]] | None) -> str:
    """Resolve a normalized description against exact and substring alias rules."""
    if not aliases:
        return normalized

    exact = aliases.get("exact", {})
    if normalized in exact:
        return exact[normalized]

    contains = aliases.get("contains", {})
    for pattern, canonical in sorted(
        contains.items(), key=lambda item: len(item[0]), reverse=True
    ):
        if pattern and pattern in normalized:
            return canonical

    return normalized


def get_expense_exclusion_reason(expense: Expense) -> str | None:
    """Return the exclusion reason key for an expense, or None if it is a valid shared outflow."""
    status = (expense.status or "").strip().upper()
    if status != "ACTIVE":
        return EXCLUSION_REASON_INACTIVE_STATUS

    tx_type = (expense.transaction_type or "").strip().upper()
    entry_type = (expense.entry_type or "").strip().upper()

    if tx_type in _INCOME_ENTRY_TYPES or entry_type in _INCOME_ENTRY_TYPES:
        return EXCLUSION_REASON_INCOME

    if (
        tx_type in _REIMBURSEMENT_ENTRY_TYPES
        or entry_type in _REIMBURSEMENT_ENTRY_TYPES
    ):
        return EXCLUSION_REASON_REIMBURSEMENT

    if expense.raw_amount == ZERO or expense.amount <= ZERO:
        return EXCLUSION_REASON_ZERO_AMOUNT

    if expense.raw_amount > ZERO:
        return EXCLUSION_REASON_POSITIVE_AMOUNT

    return None


def is_valid_expense(expense: Expense) -> bool:
    """Return True if an expense represents an active shared outflow (not settlement/income)."""
    return get_expense_exclusion_reason(expense) is None


def format_currency(amount: Decimal, currency: str) -> str:
    """Format a Decimal monetary amount using Spanish separators ('.' thousands, ',' decimal)."""
    quantized = _quantize(amount)
    sign = "-" if quantized < ZERO else ""
    abs_val = abs(quantized)
    us_formatted = f"{abs_val:,.2f}"
    es_formatted = us_formatted.replace(",", "_").replace(".", ",").replace("_", ".")
    symbol = _get_currency_symbol(currency)
    return f"{sign}{es_formatted} {symbol}"


def format_signed_currency(amount: Decimal, currency: str) -> str:
    """Format a Decimal monetary balance with explicit '+' for positive amounts."""
    quantized = _quantize(amount)
    formatted = format_currency(quantized, currency)
    if quantized > ZERO:
        return f"+{formatted}"
    return formatted


def _format_short_date(target_date: date) -> str:
    """Format a date as a compact Spanish label such as '4 ago 2026'."""
    short_month = _MONTH_LABELS[target_date.month][0].lower()
    return f"{target_date.day} {short_month} {target_date.year}"


def _format_long_date(target_date: date) -> str:
    """Format a date in full Spanish such as '3 de enero de 2026'."""
    full_month = _MONTH_LABELS[target_date.month][1].lower()
    return f"{target_date.day} de {full_month} de {target_date.year}"


def _format_date_range(start_date: date, end_date: date) -> str:
    """Format an inclusive date range in natural Spanish."""
    if start_date == end_date:
        return _format_short_date(start_date)
    if start_date.year == end_date.year and start_date.month == end_date.month:
        short_month = _MONTH_LABELS[end_date.month][0].lower()
        return f"{start_date.day}–{end_date.day} {short_month} {end_date.year}"
    if start_date.year == end_date.year:
        start_month = _MONTH_LABELS[start_date.month][0].lower()
        end_month = _MONTH_LABELS[end_date.month][0].lower()
        return f"{start_date.day} {start_month} – {end_date.day} {end_month} {end_date.year}"
    return f"{_format_short_date(start_date)} – {_format_short_date(end_date)}"


def _capitalize_readable(text: str) -> str:
    """Produce a readable display label while preserving intentional mixed casing."""
    cleaned = " ".join(text.split())
    if not cleaned:
        return "Sin concepto"
    if cleaned == cleaned.lower() or cleaned == cleaned.upper():
        return cleaned[0].upper() + cleaned[1:].lower()
    return cleaned


def _resolve_year_filter(year: int | Literal["all"] | None) -> int | None:
    """Normalize the year filter parameter into an integer year or None for all-time."""
    if year is None:
        return None
    if isinstance(year, bool):
        raise ValueError(f"Invalid year filter: {year!r}")
    if isinstance(year, int):
        return year
    if isinstance(year, str):
        cleaned = year.strip()
        if cleaned.lower() == "all":
            return None
        try:
            return int(cleaned)
        except ValueError as exc:
            raise ValueError(f"Invalid year filter: {year!r}") from exc
    raise ValueError(f"Invalid year filter: {year!r}")


# =============================================================================
# Pure financial & statistical aggregation helpers
# =============================================================================


def _build_participants_list(
    participants: tuple[Participant, ...],
    expenses: list[Expense],
) -> tuple[str, ...]:
    """Return ordered participant display names relevant to the Tricount."""
    referenced_ids: set[str] = {exp.payer_id for exp in expenses if exp.payer_id}
    for exp in expenses:
        for alloc in exp.allocations:
            if alloc.participant_id:
                referenced_ids.add(alloc.participant_id)

    names: list[str] = []
    seen_ids: set[str] = set()

    for participant in participants:
        if participant.id in seen_ids:
            continue
        if participant.status.strip().upper() == "ACTIVE" or participant.id in referenced_ids:
            names.append(participant.name.strip() or "Participante")
            seen_ids.add(participant.id)

    for expense in expenses:
        if expense.payer_id not in seen_ids:
            names.append(expense.payer_name.strip() or "Participante")
            seen_ids.add(expense.payer_id)

    return tuple(names)


def _build_rivalry(
    expenses: list[Expense],
    participants: tuple[Participant, ...],
    total_spent: Decimal,
    currency: str,
) -> RivalryReport:
    """Build payer comparison statistics and N-participant rivalry report."""
    participant_names: dict[str, str] = {
        p.id: (p.name.strip() or "Participante") for p in participants
    }
    counts: dict[str, int] = defaultdict(int)
    totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
    names: dict[str, str] = {}

    for expense in expenses:
        pid = expense.payer_id
        counts[pid] += 1
        totals[pid] = _quantize(totals[pid] + _quantize(expense.amount))
        if pid not in names:
            names[pid] = participant_names.get(pid) or expense.payer_name.strip() or "Participante"

    # Include all active participants (and anyone referenced in allocations) even with 0 payments.
    allocation_ids = {
        alloc.participant_id
        for expense in expenses
        for alloc in expense.allocations
        if alloc.participant_id
    }
    for participant in participants:
        if participant.id in names:
            continue
        if (
            participant.status.strip().upper() == "ACTIVE"
            or participant.id in allocation_ids
        ):
            names[participant.id] = participant.name.strip() or "Participante"
            counts[participant.id] = 0
            totals[participant.id] = ZERO

    total_count = len(expenses)
    payer_stats: list[PayerStat] = []
    for pid, name in names.items():
        count = counts[pid]
        payer_total = _quantize(totals[pid])
        count_pct = (
            _quantize((Decimal(count) / Decimal(total_count)) * HUNDRED)
            if total_count > 0
            else ZERO
        )
        total_pct = (
            _quantize((payer_total / total_spent) * HUNDRED)
            if total_spent > ZERO
            else ZERO
        )
        avg_ticket = _quantize(payer_total / Decimal(count)) if count > 0 else ZERO

        payer_stats.append(
            PayerStat(
                id=pid,
                name=name,
                count=count,
                count_pct=count_pct,
                total=payer_total,
                total_formatted=format_currency(payer_total, currency),
                total_pct=total_pct,
                avg_ticket=avg_ticket,
                avg_ticket_formatted=format_currency(avg_ticket, currency),
            )
        )

    payers_sorted = tuple(
        sorted(payer_stats, key=lambda p: (-p.total, -p.count, p.name.lower()))
    )
    top_by_amount = payers_sorted[0]
    top_by_count = max(payer_stats, key=lambda p: (p.count, p.total, -len(p.name)))
    tagline = _build_rivalry_tagline(payers_sorted, top_by_count, top_by_amount)

    return RivalryReport(
        payers=payers_sorted,
        top_by_count_name=top_by_count.name,
        top_by_amount_name=top_by_amount.name,
        tagline=tagline,
        top_by_count_id=top_by_count.id,
        top_by_amount_id=top_by_amount.id,
    )


def _resolve_expense_allocation_shares(expense: Expense) -> dict[str, Decimal] | None:
    """Resolve per-participant owed amounts for a single expense using Decimal math."""
    if not expense.allocations:
        return None

    valid_allocs = [alloc for alloc in expense.allocations if alloc.participant_id]
    if not valid_allocs:
        return None

    amount_shares: dict[str, Decimal] = defaultdict(lambda: ZERO)
    explicit_sum = ZERO
    for alloc in valid_allocs:
        share = _quantize(abs(alloc.amount))
        amount_shares[alloc.participant_id] = _quantize(
            amount_shares[alloc.participant_id] + share
        )
        explicit_sum = _quantize(explicit_sum + share)

    if explicit_sum > ZERO:
        return dict(amount_shares)

    # Fallback when allocations specify share_ratio without explicit amount values.
    ratio_items = [
        (alloc.participant_id, alloc.share_ratio)
        for alloc in valid_allocs
        if alloc.share_ratio is not None and alloc.share_ratio > 0
    ]
    total_ratio = sum(ratio for _, ratio in ratio_items)
    if total_ratio <= 0:
        return None

    total_cents = int(
        (_quantize(expense.amount) * HUNDRED).to_integral_value(rounding=ROUND_HALF_UP)
    )
    base_cents_list: list[int] = []
    remainders: list[tuple[int, int]] = []
    for idx, (_pid, ratio) in enumerate(ratio_items):
        numerator = total_cents * ratio
        base_cents_list.append(numerator // total_ratio)
        remainders.append((numerator % total_ratio, -idx))

    leftover = total_cents - sum(base_cents_list)
    order = sorted(range(len(ratio_items)), key=lambda i: remainders[i], reverse=True)
    for i in order[:leftover]:
        base_cents_list[i] += 1

    ratio_shares: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for (pid, _ratio), cents in zip(ratio_items, base_cents_list, strict=True):
        ratio_shares[pid] = _quantize(
            ratio_shares[pid] + (Decimal(cents) / HUNDRED)
        )
    return dict(ratio_shares)


def _compute_settlements(
    balances: list[ParticipantBalance],
    currency: str,
) -> tuple[SettlementTransfer, ...]:
    """Compute simplified minimal who-owes-whom transfers from participant net balances."""
    creditors: list[list[Any]] = [
        [item.id, item.name, item.net_balance]
        for item in sorted(
            (b for b in balances if b.net_balance > ZERO),
            key=lambda b: (-b.net_balance, b.name.lower(), b.id),
        )
    ]
    debtors: list[list[Any]] = [
        [item.id, item.name, _quantize(-item.net_balance)]
        for item in sorted(
            (b for b in balances if b.net_balance < ZERO),
            key=lambda b: (b.net_balance, b.name.lower(), b.id),
        )
    ]

    transfers: list[SettlementTransfer] = []
    c_idx = 0
    d_idx = 0
    while c_idx < len(creditors) and d_idx < len(debtors):
        cred_id, cred_name, cred_rem = creditors[c_idx]
        debt_id, debt_name, debt_rem = debtors[d_idx]
        transfer_amount = _quantize(min(cred_rem, debt_rem))
        if transfer_amount > ZERO:
            transfers.append(
                SettlementTransfer(
                    from_id=debt_id,
                    from_name=debt_name,
                    to_id=cred_id,
                    to_name=cred_name,
                    amount=transfer_amount,
                    amount_formatted=format_currency(transfer_amount, currency),
                )
            )
        creditors[c_idx][2] = _quantize(cred_rem - transfer_amount)
        debtors[d_idx][2] = _quantize(debt_rem - transfer_amount)
        if creditors[c_idx][2] <= ZERO:
            c_idx += 1
        if debtors[d_idx][2] <= ZERO:
            d_idx += 1

    return tuple(transfers)


def _build_balances(
    expenses: list[Expense],
    participants: tuple[Participant, ...],
    currency: str,
) -> BalancesReport:
    """Compute real paid vs. owed balances per participant using Expense.allocations."""
    total_expense_count = len(expenses)
    participant_names: dict[str, str] = {
        p.id: (p.name.strip() or "Participante") for p in participants
    }
    paid_by_id: dict[str, Decimal] = defaultdict(lambda: ZERO)
    owed_by_id: dict[str, Decimal] = defaultdict(lambda: ZERO)
    names: dict[str, str] = {}
    covered_expense_count = 0

    for expense in expenses:
        shares = _resolve_expense_allocation_shares(expense)
        if not shares:
            continue
        covered_expense_count += 1

        payer_id = expense.payer_id
        if payer_id:
            paid_by_id[payer_id] = _quantize(
                paid_by_id[payer_id] + _quantize(expense.amount)
            )
            if payer_id not in names:
                names[payer_id] = (
                    participant_names.get(payer_id)
                    or expense.payer_name.strip()
                    or "Participante"
                )

        for pid, share in shares.items():
            owed_by_id[pid] = _quantize(owed_by_id[pid] + share)
            if pid not in names:
                names[pid] = participant_names.get(pid) or "Participante"

    if covered_expense_count == 0:
        return BalancesReport(
            has_allocations=False,
            covered_expense_count=0,
            total_expense_count=total_expense_count,
            participants=(),
            settlements=(),
        )

    for participant in participants:
        if (
            participant.id not in names
            and participant.status.strip().upper() == "ACTIVE"
        ):
            names[participant.id] = participant.name.strip() or "Participante"

    participant_balances: list[ParticipantBalance] = []
    for pid, name in names.items():
        paid = _quantize(paid_by_id[pid])
        owed = _quantize(owed_by_id[pid])
        net_balance = _quantize(paid - owed)
        participant_balances.append(
            ParticipantBalance(
                id=pid,
                name=name,
                paid=paid,
                paid_formatted=format_currency(paid, currency),
                owed=owed,
                owed_formatted=format_currency(owed, currency),
                net_balance=net_balance,
                net_balance_formatted=format_signed_currency(net_balance, currency),
            )
        )

    sorted_balances = sorted(
        participant_balances,
        key=lambda b: (-b.net_balance, -b.paid, b.name.lower(), b.id),
    )
    settlements = _compute_settlements(sorted_balances, currency)

    return BalancesReport(
        has_allocations=True,
        covered_expense_count=covered_expense_count,
        total_expense_count=total_expense_count,
        participants=tuple(sorted_balances),
        settlements=settlements,
    )


def _iter_year_months(
    start: tuple[int, int],
    end: tuple[int, int],
) -> list[tuple[int, int]]:
    """Return inclusive chronological (year, month) pairs from start to end."""
    start_idx = start[0] * 12 + (start[1] - 1)
    end_idx = end[0] * 12 + (end[1] - 1)
    return [(idx // 12, (idx % 12) + 1) for idx in range(start_idx, end_idx + 1)]


def _build_monthly(
    expenses: list[Expense],
    currency: str,
    *,
    target_year: int | None = None,
) -> MonthlyReport:
    """Build monthly spending totals (12 calendar months for single-year, YYYY-MM for multi-year)."""
    ym_totals: dict[tuple[int, int], Decimal] = defaultdict(lambda: ZERO)
    ym_counts: dict[tuple[int, int], int] = defaultdict(int)

    for expense in expenses:
        ym = (expense.date.year, expense.date.month)
        ym_totals[ym] = _quantize(ym_totals[ym] + _quantize(expense.amount))
        ym_counts[ym] += 1

    distinct_years = sorted({y for y, _m in ym_totals})

    if not expenses:
        is_multi_year = False
        bucket_keys: list[tuple[int | None, int]] = [(target_year, m) for m in range(1, 13)]
    elif target_year is not None or len(distinct_years) == 1:
        is_multi_year = False
        single_year = target_year if target_year is not None else distinct_years[0]
        bucket_keys = [(single_year, m) for m in range(1, 13)]
    else:
        is_multi_year = True
        min_ym = min(ym_totals)
        max_ym = max(ym_totals)
        bucket_keys = [(y, m) for y, m in _iter_year_months(min_ym, max_ym)]

    month_stats: list[MonthStat] = []
    for y, m in bucket_keys:
        total = ym_totals.get((y, m), ZERO) if y is not None else ZERO
        count = ym_counts.get((y, m), 0) if y is not None else 0
        key = f"{y:04d}-{m:02d}" if y is not None else f"{m:02d}"
        if is_multi_year and y is not None:
            short_label = f"{_MONTH_LABELS[m][0]} {y % 100:02d}"
            label = f"{_MONTH_LABELS[m][1]} {y}"
        else:
            short_label = _MONTH_LABELS[m][0]
            label = _MONTH_LABELS[m][1]

        month_stats.append(
            MonthStat(
                month=m,
                year=y,
                key=key,
                short_label=short_label,
                label=label,
                total=total,
                total_formatted=format_currency(total, currency),
                count=count,
            )
        )

    months = tuple(month_stats)
    peak_month = max(
        months,
        key=lambda item: (item.total, item.count, -(item.year or 0), -item.month),
    )
    quietest_month = min(
        months,
        key=lambda item: (item.total, item.count, item.year or 0, item.month),
    )
    active_months = [item for item in months if item.count > 0]
    quietest_active_month = (
        min(
            active_months,
            key=lambda item: (item.total, item.count, item.year or 0, item.month),
        )
        if active_months
        else None
    )

    return MonthlyReport(
        months=months,
        peak_month=peak_month,
        quietest_month=quietest_month,
        quietest_active_month=quietest_active_month,
        is_multi_year=is_multi_year,
    )


def resolve_expense_category(
    expense: Expense,
    aliases: dict[str, dict[str, str]] | None = None,
) -> tuple[str, str, bool]:
    """Resolve an expense into (bucket_key, display_label, is_generic_other)."""
    raw_custom = " ".join((expense.category_custom or "").split())
    if raw_custom:
        norm = normalize_description(raw_custom)
        aliased = apply_aliases(norm, aliases)
        alias_matched = aliased != norm or norm in (aliases or {}).get("exact", {})
        if alias_matched:
            display_label = _capitalize_readable(aliased)
            bucket_key = normalize_description(aliased) or norm
        else:
            display_label = _capitalize_readable(raw_custom)
            bucket_key = norm or "otro"
        return bucket_key, display_label, False

    raw_cat = " ".join((expense.category or "").split())
    upper_cat = raw_cat.upper()
    if upper_cat in _GENERIC_OTHER_CATEGORIES:
        return "__generic_other__", "Otro", True

    if upper_cat in _CATEGORY_LABELS:
        label = _CATEGORY_LABELS[upper_cat]
        return normalize_description(label), label, False

    label = _capitalize_readable(raw_cat.replace("_", " "))
    return normalize_description(label) or "otro", label, False


def _build_categories(
    expenses: list[Expense],
    total_spent: Decimal,
    aliases: dict[str, dict[str, str]] | None,
    currency: str,
) -> CategoriesReport:
    """Group expenses by category and return top 5 by amount and by frequency."""
    counts: dict[str, int] = defaultdict(int)
    totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
    label_counts: dict[str, Counter[str]] = defaultdict(Counter)

    for expense in expenses:
        bucket_key, display_label, _is_generic = resolve_expense_category(expense, aliases)
        counts[bucket_key] += 1
        totals[bucket_key] = _quantize(totals[bucket_key] + _quantize(expense.amount))
        label_counts[bucket_key][display_label] += 1

    has_specific_category = any(key != "__generic_other__" for key in counts)
    total_count = len(expenses)

    items: list[CategoryItem] = []
    for bucket_key, count in counts.items():
        if has_specific_category and bucket_key == "__generic_other__":
            continue

        if bucket_key == "__generic_other__":
            resolved_key = "otro"
            display_label = "Otro"
        else:
            resolved_key = bucket_key
            display_label = label_counts[bucket_key].most_common(1)[0][0]

        cat_total = _quantize(totals[bucket_key])
        total_pct = (
            _quantize((cat_total / total_spent) * HUNDRED)
            if total_spent > ZERO
            else ZERO
        )
        count_pct = (
            _quantize((Decimal(count) / Decimal(total_count)) * HUNDRED)
            if total_count > 0
            else ZERO
        )

        items.append(
            CategoryItem(
                key=resolved_key,
                display_label=display_label,
                count=count,
                count_pct=count_pct,
                total=cat_total,
                total_formatted=format_currency(cat_total, currency),
                total_pct=total_pct,
            )
        )

    all_by_amount = tuple(
        sorted(items, key=lambda item: (-item.total, -item.count, item.key))
    )
    all_by_count = tuple(
        sorted(items, key=lambda item: (-item.count, -item.total, item.key))
    )
    by_amount = all_by_amount[:5]
    by_frequency = all_by_count[:5]

    return CategoriesReport(
        by_amount=by_amount,
        by_frequency=by_frequency,
        all_by_amount=all_by_amount,
        all_by_count=all_by_count,
    )


def _build_epic_and_smallest(
    expenses: list[Expense],
    default_currency: str,
    aliases: dict[str, dict[str, str]] | None = None,
) -> tuple[tuple[EpicExpense, ...], SmallestExpense]:
    """Extract the top 3 largest expenses and the single smallest expense."""
    by_desc = sorted(
        expenses,
        key=lambda exp: (-_quantize(exp.amount), -exp.date.timestamp(), exp.id),
    )

    epic_list: list[EpicExpense] = []
    for idx, exp in enumerate(by_desc[:3], start=1):
        amount = _quantize(exp.amount)
        exp_currency = (exp.currency or default_currency).strip().upper() or default_currency
        _key, category, _is_generic = resolve_expense_category(exp, aliases)
        epic_list.append(
            EpicExpense(
                rank=idx,
                description=" ".join(exp.description.split()) or "Sin descripción",
                amount=amount,
                amount_formatted=format_currency(amount, exp_currency),
                date=exp.date.strftime("%Y-%m-%d"),
                date_formatted=_format_short_date(exp.date.date()),
                payer_name=exp.payer_name.strip() or "Participante",
                category=category,
            )
        )

    lowest = min(
        expenses,
        key=lambda exp: (_quantize(exp.amount), -exp.date.timestamp(), exp.id),
    )
    lowest_amount = _quantize(lowest.amount)
    lowest_currency = (lowest.currency or default_currency).strip().upper() or default_currency
    smallest = SmallestExpense(
        description=" ".join(lowest.description.split()) or "Sin descripción",
        amount=lowest_amount,
        amount_formatted=format_currency(lowest_amount, lowest_currency),
        date=lowest.date.strftime("%Y-%m-%d"),
        date_formatted=_format_short_date(lowest.date.date()),
        payer_name=lowest.payer_name.strip() or "Participante",
    )

    return tuple(epic_list), smallest


def _build_habits(expenses: list[Expense], currency: str) -> HabitsReport:
    """Compute weekday spending totals and the longest consecutive-day spending streak."""
    weekday_totals: dict[int, Decimal] = {d: ZERO for d in range(7)}
    weekday_counts: dict[int, int] = {d: 0 for d in range(7)}
    day_expense_counts: dict[date, int] = defaultdict(int)

    for expense in expenses:
        wd = expense.date.weekday()
        weekday_totals[wd] = _quantize(weekday_totals[wd] + _quantize(expense.amount))
        weekday_counts[wd] += 1
        day_expense_counts[expense.date.date()] += 1

    weekdays = tuple(
        WeekdayStat(
            weekday=wd,
            short_label=_WEEKDAY_LABELS[wd][0],
            label=_WEEKDAY_LABELS[wd][1],
            total=weekday_totals[wd],
            total_formatted=format_currency(weekday_totals[wd], currency),
            count=weekday_counts[wd],
        )
        for wd in range(7)
    )

    favorite_weekday = max(
        weekdays,
        key=lambda item: (item.total, item.count, -item.weekday),
    )

    sorted_days = sorted(day_expense_counts.keys())
    best_streak = _find_longest_streak(sorted_days, day_expense_counts)

    return HabitsReport(
        weekdays=weekdays,
        favorite_weekday=favorite_weekday,
        longest_streak=best_streak,
    )


def _find_longest_streak(
    sorted_days: list[date],
    day_expense_counts: dict[date, int],
) -> SpendingStreak:
    """Identify the longest consecutive calendar-day run with recorded expenses."""
    run_start = sorted_days[0]
    run_end = sorted_days[0]
    run_expenses = day_expense_counts[sorted_days[0]]

    best_start = run_start
    best_end = run_end
    best_days = 1
    best_expenses = run_expenses

    for current_day in sorted_days[1:]:
        if current_day == run_end + timedelta(days=1):
            run_end = current_day
            run_expenses += day_expense_counts[current_day]
        else:
            run_start = current_day
            run_end = current_day
            run_expenses = day_expense_counts[current_day]

        run_days = (run_end - run_start).days + 1
        if (run_days, run_expenses, run_start) > (best_days, best_expenses, best_start):
            best_days = run_days
            best_expenses = run_expenses
            best_start = run_start
            best_end = run_end

    return SpendingStreak(
        days=best_days,
        start_date=best_start.isoformat(),
        end_date=best_end.isoformat(),
        range_formatted=_format_date_range(best_start, best_end),
        expense_count=best_expenses,
    )


def _build_exclusions_summary(
    reason_counts: Counter[str],
    *,
    parse_skipped: int,
    filtered_invalid: int,
    outside_period: int,
) -> ExclusionsSummary:
    """Assemble an ordered ExclusionsSummary from per-reason counters."""
    stats: list[ExclusionReasonStat] = []
    seen: set[str] = set()
    for reason, label in EXCLUSION_REASON_LABELS.items():
        count = reason_counts.get(reason, 0)
        if count > 0:
            stats.append(ExclusionReasonStat(reason=reason, label=label, count=count))
            seen.add(reason)

    for reason in sorted(reason_counts):
        if reason in seen:
            continue
        count = reason_counts[reason]
        if count > 0:
            stats.append(
                ExclusionReasonStat(
                    reason=reason,
                    label=EXCLUSION_REASON_LABELS.get(reason, reason),
                    count=count,
                )
            )

    return ExclusionsSummary(
        total_excluded=parse_skipped + filtered_invalid + outside_period,
        parse_skipped=parse_skipped,
        filtered_invalid=filtered_invalid,
        outside_period=outside_period,
        by_reason=tuple(stats),
    )


def _build_first_expense(
    expenses: list[Expense],
    participants: tuple[Participant, ...],
    default_currency: str,
    aliases: dict[str, dict[str, str]] | None = None,
) -> FirstExpense | None:
    """Extract the chronologically earliest valid expense in the reporting period."""
    if not expenses:
        return None

    first = min(
        expenses,
        key=lambda exp: (exp.date.timestamp(), exp.id, exp.uuid),
    )
    amount = _quantize(first.amount)
    exp_currency = (first.currency or default_currency).strip().upper() or default_currency
    raw_category_key, category, _is_generic = resolve_expense_category(first, aliases)
    category_key = "otro" if raw_category_key == "__generic_other__" else raw_category_key

    participant_names: dict[str, str] = {
        p.id: (p.name.strip() or "Participante") for p in participants
    }
    payer_name = (
        participant_names.get(first.payer_id)
        or first.payer_name.strip()
        or "Participante"
    )

    split_participants: list[str] = []
    seen_ids: set[str] = set()
    for alloc in first.allocations:
        if not alloc.participant_id or alloc.participant_id in seen_ids:
            continue
        has_positive_share = abs(alloc.amount) > ZERO or (
            alloc.share_ratio is not None and alloc.share_ratio > 0
        )
        if has_positive_share:
            seen_ids.add(alloc.participant_id)
            split_participants.append(
                participant_names.get(alloc.participant_id) or "Participante"
            )

    exp_date = first.date.date()
    days_into_year = (exp_date - date(exp_date.year, 1, 1)).days + 1

    return FirstExpense(
        description=" ".join(first.description.split()) or "Sin descripción",
        amount=amount,
        amount_formatted=format_currency(amount, exp_currency),
        currency=exp_currency,
        date=exp_date.isoformat(),
        date_formatted=_format_short_date(exp_date),
        date_long_formatted=_format_long_date(exp_date),
        payer_id=first.payer_id,
        payer_name=payer_name,
        participants=tuple(split_participants),
        participant_count=len(split_participants),
        category=category,
        category_key=category_key,
        days_into_year=days_into_year,
    )


def _build_calendar(
    expenses: list[Expense],
    longest_streak: SpendingStreak,
    currency: str,
    *,
    target_year: int | None = None,
) -> CalendarReport:
    """Build 12-month mini-calendar grid metadata and pure-Decimal quantile heat levels."""
    day_totals: dict[date, Decimal] = defaultdict(lambda: ZERO)
    day_counts: dict[date, int] = defaultdict(int)

    for expense in expenses:
        exp_day = expense.date.date()
        day_totals[exp_day] = _quantize(day_totals[exp_day] + _quantize(expense.amount))
        day_counts[exp_day] += 1

    years = tuple(sorted({d.year for d in day_totals}))
    is_multi_year = len(years) >= 2

    if target_year is not None:
        display_year = target_year
    elif len(years) == 1:
        display_year = years[0]
    elif years:
        year_active_days: dict[int, int] = defaultdict(int)
        year_counts: dict[int, int] = defaultdict(int)
        year_totals: dict[int, Decimal] = defaultdict(lambda: ZERO)
        for exp_day, total in day_totals.items():
            yr = exp_day.year
            year_active_days[yr] += 1
            year_counts[yr] += day_counts[exp_day]
            year_totals[yr] = _quantize(year_totals[yr] + total)
        display_year = max(
            years,
            key=lambda yr: (year_active_days[yr], year_counts[yr], year_totals[yr], yr),
        )
    else:
        display_year = date.today().year

    display_vals = sorted(day_totals[d] for d in day_totals if d.year == display_year)
    if not display_vals:
        display_vals = sorted(day_totals.values())

    n_vals = len(display_vals)
    q1 = display_vals[(25 * (n_vals - 1)) // 100] if n_vals > 0 else ZERO
    q2 = display_vals[(50 * (n_vals - 1)) // 100] if n_vals > 0 else ZERO
    q3 = display_vals[(80 * (n_vals - 1)) // 100] if n_vals > 0 else ZERO

    def _compute_intensity(total: Decimal) -> int:
        if n_vals == 0:
            return 1
        if display_vals[0] == display_vals[-1]:
            return 3
        if total >= display_vals[-1]:
            return 4
        if total <= q1:
            return 1
        if total <= q2:
            return 2
        if total <= q3:
            return 3
        return 4

    streak_start = date.fromisoformat(longest_streak.start_date)
    streak_end = date.fromisoformat(longest_streak.end_date)

    days: dict[str, CalendarDay] = {}
    for exp_day in sorted(day_totals.keys()):
        day_total = _quantize(day_totals[exp_day])
        iso_day = exp_day.isoformat()
        days[iso_day] = CalendarDay(
            date=iso_day,
            date_formatted=_format_short_date(exp_day),
            count=day_counts[exp_day],
            total=day_total,
            total_formatted=format_currency(day_total, currency),
            intensity=_compute_intensity(day_total),
            in_longest_streak=(streak_start <= exp_day <= streak_end),
        )

    month_items: list[CalendarMonth] = []
    for month_num in range(1, 13):
        first_weekday, days_in_month = calendar.monthrange(display_year, month_num)
        month_dates = [
            d for d in day_totals if d.year == display_year and d.month == month_num
        ]
        month_total = _quantize(sum((day_totals[d] for d in month_dates), ZERO))
        month_count = sum(day_counts[d] for d in month_dates)
        month_items.append(
            CalendarMonth(
                year=display_year,
                month=month_num,
                key=f"{display_year:04d}-{month_num:02d}",
                short_label=_MONTH_LABELS[month_num][0],
                label=_MONTH_LABELS[month_num][1],
                days_in_month=days_in_month,
                first_weekday=first_weekday,
                active_days=len(month_dates),
                expense_count=month_count,
                total=month_total,
                total_formatted=format_currency(month_total, currency),
            )
        )

    days_in_display_year = 366 if calendar.isleap(display_year) else 365
    active_days = len(days)
    display_year_active_days = sum(1 for d in day_totals if d.year == display_year)
    active_days_pct = _quantize(
        (Decimal(display_year_active_days) / Decimal(days_in_display_year)) * HUNDRED
    )
    busiest_day = (
        max(
            days.values(),
            key=lambda item: (item.total, item.count, -date.fromisoformat(item.date).toordinal()),
        )
        if days
        else None
    )

    return CalendarReport(
        display_year=display_year,
        is_multi_year=is_multi_year,
        years=years,
        months=tuple(month_items),
        days=days,
        active_days=active_days,
        display_year_active_days=display_year_active_days,
        days_in_display_year=days_in_display_year,
        active_days_pct=active_days_pct,
        busiest_day=busiest_day,
        longest_streak=longest_streak,
    )


_MAJOR_TICKET_CURRENCIES = frozenset({"EUR", "USD", "GBP", "CHF"})


def _clamp_int_pct(raw_pct: Decimal) -> int:
    """Round a Decimal percentage with ROUND_HALF_UP and clamp to [0, 100]."""
    rounded = int(raw_pct.to_integral_value(rounding=ROUND_HALF_UP))
    return max(0, min(100, rounded))


def _compute_personality_axes(
    expenses: list[Expense],
    totals: ReportTotals,
    rivalry: RivalryReport,
    monthly: MonthlyReport,
    habits: HabitsReport,
    currency: str,
) -> dict[str, Any]:
    """Compute pure-Decimal 0..100 scores and letters for the 4 financial personality axes."""
    total_spent = totals.total_spent
    payers = rivalry.payers
    participant_count = len(payers)
    is_solo = participant_count <= 1

    # Axis 1: balance — E (Equilibrado, >= 70) vs C (Capitán, < 70)
    if is_solo:
        balance_score = 0
    else:
        n_dec = Decimal(participant_count)
        uniform = Decimal("1") / n_dec
        shares = (
            [payer.total / total_spent for payer in payers]
            if total_spent > ZERO
            else [uniform for _ in payers]
        )
        l1_deviation = sum((abs(share - uniform) for share in shares), ZERO)
        max_deviation = (Decimal("2") * Decimal(participant_count - 1)) / n_dec
        balance_ratio = (
            Decimal("1") - (l1_deviation / max_deviation)
            if max_deviation > ZERO
            else Decimal("1")
        )
        balance_score = _clamp_int_pct(balance_ratio * HUNDRED)
    balance_letter = "E" if balance_score >= 70 else "C"

    # Axis 2: weekend — F (Finde, >= 45) vs D (Diario, < 45)
    weekend_total = sum(
        (day.total for day in habits.weekdays if day.weekday in (4, 5, 6)),
        ZERO,
    )
    weekend_score = (
        _clamp_int_pct((weekend_total / total_spent) * HUNDRED)
        if total_spent > ZERO
        else 0
    )
    weekend_letter = "F" if weekend_score >= 45 else "D"

    # Axis 3: consistency — R (Regular, >= 55) vs P (Picos, < 55)
    total_months = max(1, len(monthly.months))
    active_months = sum(1 for item in monthly.months if item.count > 0)
    coverage = Decimal(active_months) / Decimal(total_months)
    peak_share = (
        monthly.peak_month.total / total_spent if total_spent > ZERO else Decimal("1")
    )
    spread = max(ZERO, Decimal("1") - peak_share)
    consistency_score = _clamp_int_pct(
        (Decimal("0.55") * coverage + Decimal("0.45") * spread) * HUNDRED
    )
    consistency_letter = "R" if consistency_score >= 55 else "P"

    # Axis 4: ticket — G (Gran Plan, >= 50) vs M (Micro-Goteo, < 50)
    normalized_currency = (currency or "EUR").strip().upper() or "EUR"
    if normalized_currency in _MAJOR_TICKET_CURRENCIES:
        ticket_score = _clamp_int_pct(
            (totals.average_ticket / Decimal("60.00")) * HUNDRED
        )
    elif len(expenses) < 2 or total_spent <= ZERO:
        ticket_score = 50
    else:
        sorted_amounts = sorted((_quantize(exp.amount) for exp in expenses), reverse=True)
        top_k = max(1, (len(sorted_amounts) + 4) // 5)
        top_share = sum(sorted_amounts[:top_k], ZERO) / total_spent
        normalized_share = (top_share - Decimal("0.20")) / Decimal("0.80")
        ticket_score = _clamp_int_pct(normalized_share * HUNDRED)
    ticket_letter = "G" if ticket_score >= 50 else "M"

    code = f"{balance_letter}{weekend_letter}{consistency_letter}{ticket_letter}"
    return {
        "code": code,
        "is_solo": is_solo,
        "balance_score": balance_score,
        "balance_letter": balance_letter,
        "weekend_score": weekend_score,
        "weekend_letter": weekend_letter,
        "consistency_score": consistency_score,
        "consistency_letter": consistency_letter,
        "ticket_score": ticket_score,
        "ticket_letter": ticket_letter,
        "active_months": active_months,
        "total_months": total_months,
    }


# =============================================================================
# Default editorial presentation & metaphor builders
# =============================================================================


def _compute_fun_comparison(total_spent: Decimal) -> FunComparison:
    """Compute a playful unit-based comparison for the total spent."""
    if total_spent >= Decimal("7.00"):
        label = "cafés de especialidad"
        unit_price = Decimal("3.50")
    elif total_spent >= Decimal("3.00"):
        label = "cafés solos"
        unit_price = Decimal("1.50")
    else:
        label = "chicles de menta"
        unit_price = Decimal("0.20")

    count = max(1, int((total_spent / unit_price).to_integral_value(rounding=ROUND_HALF_UP)))
    return FunComparison(label=label, count=count, unit_price=unit_price)


def _build_rivalry_tagline(
    payers_sorted: tuple[PayerStat, ...],
    top_by_count: PayerStat,
    top_by_amount: PayerStat,
) -> str:
    """Generate the default Spanish editorial tagline describing payer rivalry."""
    active_payers = [p for p in payers_sorted if p.count > 0]
    total_pct_spread = (
        max(p.total_pct for p in payers_sorted) - min(p.total_pct for p in payers_sorted)
        if len(payers_sorted) >= 2
        else ZERO
    )
    count_pct_spread = (
        max(p.count_pct for p in payers_sorted) - min(p.count_pct for p in payers_sorted)
        if len(payers_sorted) >= 2
        else ZERO
    )

    if len(active_payers) <= 1:
        if len(payers_sorted) <= 1:
            return f"{top_by_amount.name} asumió todos los tickets de este periodo."
        return (
            f"{top_by_amount.name} ha tirado del carro en solitario este periodo. "
            "¡Habrá que compensarlo!"
        )
    if (
        len(payers_sorted) >= 2
        and total_pct_spread <= Decimal("2.00")
        and count_pct_spread <= Decimal("2.00")
    ):
        if len(payers_sorted) > 2:
            return (
                f"Empate técnico entre los {len(payers_sorted)}: "
                "ni un Bizum de más ni un ticket de menos."
            )
        return "Empate técnico de manual: ni un Bizum de más ni un ticket de menos."
    if top_by_count.id == top_by_amount.id:
        return (
            f"{top_by_amount.name} domina el marcador en todo: más tickets y más dinero adelantado. "
            "El resto toca devolverlo en cenas."
        )
    return (
        f"{top_by_count.name} pasa la tarjeta a todas horas, pero {top_by_amount.name} "
        "aparece cuando toca soltar la artillería pesada."
    )


def _build_summary(
    totals: ReportTotals,
    rivalry: RivalryReport,
    monthly: MonthlyReport,
    categories: CategoriesReport,
    habits: HabitsReport,
) -> SummaryReport:
    """Compute a group archetype and four concise highlights for the receipt card."""
    top_category = categories.by_frequency[0]
    payers = rivalry.payers
    participant_count = len(payers)
    total_pct_spread = (
        max(p.total_pct for p in payers) - min(p.total_pct for p in payers)
        if participant_count >= 2
        else ZERO
    )
    different_leaders = (
        rivalry.top_by_count_id != rivalry.top_by_amount_id
        if rivalry.top_by_count_id is not None and rivalry.top_by_amount_id is not None
        else rivalry.top_by_count_name != rivalry.top_by_amount_name
    )

    if participant_count >= 2 and total_pct_spread <= Decimal("5.00"):
        if participant_count == 2:
            archetype_title = "Equipo 50/50 de Manual"
            archetype_subtitle = (
                f"Os repartís la cuenta casi al milímetro ({payers[0].total_pct:.0f}% / "
                f"{payers[1].total_pct:.0f}%) con «{top_category.display_label}» en lo más alto."
            )
        else:
            archetype_title = "Reparto Equilibrado de Manual"
            if participant_count <= 4:
                pcts_label = " / ".join(f"{p.total_pct:.0f}%" for p in payers)
                split_detail = f"({pcts_label})"
            else:
                split_detail = f"entre los {participant_count}"
            archetype_subtitle = (
                f"Os repartís la cuenta casi al milímetro {split_detail} "
                f"con «{top_category.display_label}» en lo más alto."
            )
    elif participant_count >= 2 and different_leaders:
        archetype_title = "Estratega y Metralleta"
        archetype_subtitle = (
            f"{rivalry.top_by_count_name} dispara en los pagos del día a día y "
            f"{rivalry.top_by_amount_name} remata en los tickets grandes."
        )
    elif habits.favorite_weekday.weekday in (4, 5, 6) and totals.average_ticket >= Decimal("30.00"):
        archetype_title = "Los Disfrutones del Finde"
        archetype_subtitle = (
            f"Los {habits.favorite_weekday.label.lower()} mandan en el calendario: "
            f"ticket medio de {totals.average_ticket_formatted} y «{top_category.display_label}» en cabeza."
        )
    elif habits.longest_streak.days >= 5:
        archetype_title = "Imparables en Racha"
        streak_scope = (
            f"{totals.expense_count} tickets acumulados."
            if participant_count <= 1
            else f"{totals.expense_count} tickets acumulados juntos."
        )
        archetype_subtitle = (
            f"{habits.longest_streak.days} días seguidos registrando gastos sin tregua y "
            f"{streak_scope}"
        )
    elif totals.expense_count >= 120:
        archetype_title = "Coleccionistas de Tickets"
        archetype_subtitle = (
            f"{totals.expense_count} gastos compartidos con «{top_category.display_label}» "
            "liderando el presupuesto. No se escapa ni una."
        )
    else:
        archetype_title = (
            "Los Foodies Inversores"
            if top_category.key in {"restaurantes y bares", "comestibles", "comida y bebida", "supermercado"}
            else "Socios de Planes"
        )
        archetype_subtitle = (
            f"{totals.expense_count} momentos compartidos, {totals.total_spent_formatted} en juego "
            f"y «{top_category.display_label}» como gran protagonista."
        )

    streak_unit = "día" if habits.longest_streak.days == 1 else "días"
    highlights = (
        HighlightItem(label="Total compartido", value=totals.total_spent_formatted),
        HighlightItem(
            label="Mes récord",
            value=f"{monthly.peak_month.label} ({monthly.peak_month.total_formatted})",
        ),
        HighlightItem(
            label="Categoría top",
            value=f"{top_category.display_label} ({top_category.count}x)",
        ),
        HighlightItem(
            label="Racha máxima",
            value=f"{habits.longest_streak.days} {streak_unit} ({habits.longest_streak.expense_count} gastos)",
        ),
    )

    return SummaryReport(
        archetype_title=archetype_title,
        archetype_subtitle=archetype_subtitle,
        highlights=highlights,
    )


_PERSONALITY_ARCHETYPES: dict[str, dict[str, Any]] = {
    "EFRG": {
        "key": "reyes_del_finde",
        "title": "Los Reyes del Finde",
        "tagline": "Cuentas al milímetro y planazos cada viernes.",
        "description": (
            "Repartís los pagos con precisión de relojero y reserváis los tickets potentes "
            "para disfrutar el fin de semana durante todo el año."
        ),
        "solo_description": (
            "Llevas el control total en solitario y sabes cuándo invertir en buenos planazos "
            "de fin de semana de principio a fin del año."
        ),
        "aura_colors": ("#FF5E3A", "#FFD166"),
    },
    "EFRM": {
        "key": "maestros_del_vermut",
        "title": "Maestros del Vermut",
        "tagline": "Mil detallitos de finde repartidos en perfecta sintonía.",
        "description": (
            "Vuestro superpoder es compartir cada café, tapa y paseo de viernes a domingo "
            "con un ritmo constante y unas cuentas impecables."
        ),
        "solo_description": (
            "Disfrutas de los pequeños placeres del fin de semana con un ritmo constante "
            "y cada ticket bien apuntado."
        ),
        "aura_colors": ("#FF7A59", "#00C2A8"),
    },
    "EFPG": {
        "key": "escapistas_de_lujo",
        "title": "Escapistas de Lujo",
        "tagline": "Pocas veces, pero cuando toca escapada vais a lo grande.",
        "description": (
            "Concentráis vuestros gastos en grandes momentos de fin de semana y viajes "
            "memorables, siempre a partes iguales."
        ),
        "solo_description": (
            "Ahorras cartuchos para escapadas y planazos memorables de fin de semana "
            "concentrados en fechas señaladas."
        ),
        "aura_colors": ("#6C4BFF", "#FF6B9D"),
    },
    "EFPM": {
        "key": "chispa_de_sabado",
        "title": "Chispa de Sábado",
        "tagline": "Ráfagas espontáneas de planes sencillos en buena compañía.",
        "description": (
            "Cuando os juntáis el finde saltan los tickets ligeros y las rondas rápidas, "
            "sin que nadie se quede atrás al pasar la tarjeta."
        ),
        "solo_description": (
            "Alternas semanas tranquilas con fines de semana llenos de pequeños caprichos "
            "y planes improvisados."
        ),
        "aura_colors": ("#FF4D79", "#FFB703"),
    },
    "EDRG": {
        "key": "tandem_de_precision",
        "title": "Tándem de Precisión",
        "tagline": "Organización de diez y grandes proyectos compartidos todo el año.",
        "description": (
            "Equilibráis las cuentas mes a mes entre semana sin despeinaros, combinando "
            "constancia y tickets de peso."
        ),
        "solo_description": (
            "Mantienes una cadencia firme todo el año, apostando por compras de calidad "
            "en tu rutina diaria."
        ),
        "aura_colors": ("#00C2A8", "#8585E8"),
    },
    "EDRM": {
        "key": "metronomo_del_cafe",
        "title": "Metrónomo del Café",
        "tagline": "El día a día compartido al céntimo, sin perder el compás.",
        "description": (
            "Sois la definición de constancia: compras cotidianas, cafés y recados "
            "repartidos con equilibrio de manual durante todo el calendario."
        ),
        "solo_description": (
            "Tu calendario brilla por la regularidad: pequeños gastos cotidianos registrados "
            "con disciplina de metrónomo."
        ),
        "aura_colors": ("#10B981", "#38BDF8"),
    },
    "EDPG": {
        "key": "arquitectos_de_hitos",
        "title": "Arquitectos de Hitos",
        "tagline": "Calma entre semana y movimientos maestros cuando toca.",
        "description": (
            "No hace falta apuntar todos los días: elegís momentos clave para inversiones "
            "compartidas grandes y muy bien repartidas."
        ),
        "solo_description": (
            "Concentras el presupuesto en hitos concretos del año, apostando por compras "
            "importantes antes que por el goteo diario."
        ),
        "aura_colors": ("#4F46E5", "#06D6A0"),
    },
    "EDPM": {
        "key": "minimalistas_en_sincronia",
        "title": "Minimalistas en Sincronía",
        "tagline": "Gastos justos, ligeros y repartidos con guante blanco.",
        "description": (
            "Solo sacáis el Tricount cuando toca, con tickets comedidos en días laborables "
            "y un reparto tan limpio que apenas deja cuentas pendientes."
        ),
        "solo_description": (
            "Minimalismo puro: registras gastos ligeros en momentos puntuales sin complicaciones."
        ),
        "aura_colors": ("#2EC4B6", "#A78BFA"),
    },
    "CFRG": {
        "key": "capitan_de_planazos",
        "title": "Capitán de Planazos",
        "tagline": "Tarjeta valiente y fines de semana legendarios todo el año.",
        "description": (
            "Alguien desenfunda la tarjeta primero casi siempre para que los planazos "
            "de viernes a domingo no paren en ningún mes."
        ),
        "solo_description": (
            "Llevas el timón de tus finanzas en solitario con un calendario constante "
            "de buenos planes de fin de semana."
        ),
        "aura_colors": ("#FF3D71", "#FF9F1C"),
    },
    "CFRM": {
        "key": "anfitrion_de_rondas",
        "title": "Anfitrión de Rondas",
        "tagline": "Siempre listo para invitar la siguiente ronda del finde.",
        "description": (
            "Hay una cartera protagonista que dispara tickets pequeños cada fin de semana "
            "para mantener el ritmo social a tope."
        ),
        "solo_description": (
            "Eres fiel a tus rituales de fin de semana: muchos pequeños planes repartidos "
            "con constancia durante el año."
        ),
        "aura_colors": ("#F97316", "#EC4899"),
    },
    "CFPG": {
        "key": "comandante_de_escapadas",
        "title": "Comandante de Escapadas",
        "tagline": "Reservas al instante y viajes de finde por todo lo alto.",
        "description": (
            "Cuando surge una gran escapada de fin de semana, alguien toma el mando de la "
            "logística y adelanta los grandes tickets sin dudarlo."
        ),
        "solo_description": (
            "Tu año se define por picos memorables: grandes escapadas y planes potentes "
            "concentrados en fechas clave."
        ),
        "aura_colors": ("#7C3AED", "#F43F5E"),
    },
    "CFPM": {
        "key": "espiritu_improvisado",
        "title": "Espíritu Improvisado",
        "tagline": "Planes relámpago de finde con una tarjeta al rescate.",
        "description": (
            "Las mejores tardes no se planean: concentráis vuestros gastos en ráfagas "
            "de fin de semana con tickets ágiles y alguien tirando del carro."
        ),
        "solo_description": (
            "Te mueves por impulsos de fin de semana: ráfagas espontáneas de planes ligeros "
            "cuando apetece salir."
        ),
        "aura_colors": ("#EC4899", "#FACC15"),
    },
    "CDRG": {
        "key": "motor_del_dia_a_dia",
        "title": "Motor del Día a Día",
        "tagline": "Constancia imparable y grandes compras bajo control.",
        "description": (
            "Un perfil protagonista lleva la batuta de las compras fuertes entre semana "
            "mientras el calendario no pierde el pulso en todo el año."
        ),
        "solo_description": (
            "Llevas el timón en solitario con una cadencia muy constante y apuestas fuertes "
            "en tus compras del día a día."
        ),
        "aura_colors": ("#3B82F6", "#F97316"),
    },
    "CDRM": {
        "key": "coleccionistas_de_tickets",
        "title": "Coleccionistas de Tickets",
        "tagline": "Ni un café ni un recado se escapa del radar.",
        "description": (
            "Alguien tiene el dedo más rápido en Tricount: goteo diario constante "
            "de tickets pequeños durante casi todos los meses."
        ),
        "solo_description": (
            "No se te escapa un solo ticket: constancia diaria y precisión en los pequeños "
            "gastos de todo el año."
        ),
        "aura_colors": ("#0EA5E9", "#A855F7"),
    },
    "CDPG": {
        "key": "estrategas_de_golpe_maestro",
        "title": "Estrategas de Golpe Maestro",
        "tagline": "Pocas apariciones, impacto máximo en el marcador.",
        "description": (
            "Dejáis respirar la app durante semanas y, cuando aparece un gasto gordo "
            "entre semana, alguien asume la vanguardia sin pestañear."
        ),
        "solo_description": (
            "Prefieres los movimientos grandes y puntuales: pocas entradas en el calendario, "
            "pero cada una cuenta."
        ),
        "aura_colors": ("#6366F1", "#FF5E3A"),
    },
    "CDPM": {
        "key": "exploradores_ligeros",
        "title": "Exploradores Ligeros",
        "tagline": "Ligero de equipaje, directo a lo esencial.",
        "description": (
            "Gastos puntuales entre semana, importes ligeros y una tarjeta dispuesta "
            "a resolver sobre la marcha sin darle vueltas."
        ),
        "solo_description": (
            "Un año ágil y sin excesos: pequeños gastos puntuales registrados justo cuando "
            "hacen falta."
        ),
        "aura_colors": ("#14B8A6", "#F59E0B"),
    },
}


def _build_personality(
    expenses: list[Expense],
    totals: ReportTotals,
    rivalry: RivalryReport,
    monthly: MonthlyReport,
    habits: HabitsReport,
    currency: str,
) -> PersonalityReport:
    """Build the deterministic 4-letter financial personality report with Spanish copy."""
    axes = _compute_personality_axes(expenses, totals, rivalry, monthly, habits, currency)
    code: str = axes["code"]
    is_solo: bool = axes["is_solo"]
    balance_score: int = axes["balance_score"]
    weekend_score: int = axes["weekend_score"]
    consistency_score: int = axes["consistency_score"]
    ticket_score: int = axes["ticket_score"]

    profile = _PERSONALITY_ARCHETYPES[code]
    description = profile["solo_description"] if is_solo else profile["description"]

    if is_solo:
        balance_detail = "Modo solitario: un único protagonista asume el 100% de los tickets."
    elif axes["balance_letter"] == "E":
        balance_detail = f"Índice de reparto equilibrado del {balance_score}% entre participantes."
    else:
        balance_detail = (
            f"{rivalry.top_by_amount_name} lleva la delantera en pagos (equilibrio {balance_score}%)."
        )

    weekend_detail = (
        f"El {weekend_score}% del gasto sucede de viernes a domingo."
        if axes["weekend_letter"] == "F"
        else f"El {100 - weekend_score}% del gasto ocurre de lunes a jueves."
    )
    consistency_detail = (
        f"Actividad repartida en {axes['active_months']} de {axes['total_months']} meses."
        if axes["consistency_letter"] == "R"
        else f"Picos concentrados con {monthly.peak_month.label} marcando el ritmo."
    )
    ticket_detail = (
        f"Ticket medio de {totals.average_ticket_formatted}, orientado a grandes planes."
        if axes["ticket_letter"] == "G"
        else f"Ticket medio ágil de {totals.average_ticket_formatted} en gastos frecuentes."
    )

    legend = (
        PersonalityCodeLetter(
            letter=axes["balance_letter"],
            axis="balance",
            label="Equilibrado" if axes["balance_letter"] == "E" else ("Solitario" if is_solo else "Capitán"),
            detail=balance_detail,
        ),
        PersonalityCodeLetter(
            letter=axes["weekend_letter"],
            axis="weekend",
            label="Finde" if axes["weekend_letter"] == "F" else "Diario",
            detail=weekend_detail,
        ),
        PersonalityCodeLetter(
            letter=axes["consistency_letter"],
            axis="consistency",
            label="Regular" if axes["consistency_letter"] == "R" else "Picos",
            detail=consistency_detail,
        ),
        PersonalityCodeLetter(
            letter=axes["ticket_letter"],
            axis="ticket",
            label="Gran Plan" if axes["ticket_letter"] == "G" else "Micro-Goteo",
            detail=ticket_detail,
        ),
    )

    def _make_trait(
        key: str,
        label: str,
        left_letter: str,
        left_label: str,
        right_letter: str,
        right_label: str,
        score: int,
        chosen_letter: str,
    ) -> PersonalityTrait:
        right_pct = score
        left_pct = 100 - score
        dominant_side = "right" if chosen_letter == right_letter else "left"
        dominant_pct = right_pct if dominant_side == "right" else left_pct
        return PersonalityTrait(
            key=key,
            label=label,
            left_letter=left_letter,
            left_label=left_label,
            left_pct=left_pct,
            right_letter=right_letter,
            right_label=right_label,
            right_pct=right_pct,
            score=score,
            dominant_side=dominant_side,
            dominant_pct=dominant_pct,
        )

    traits = (
        _make_trait(
            "balance",
            "Reparto",
            "C",
            "Solitario" if is_solo else "Capitán",
            "E",
            "Equilibrado",
            balance_score,
            axes["balance_letter"],
        ),
        _make_trait(
            "weekend",
            "Ritmo semanal",
            "D",
            "Diario",
            "F",
            "Finde",
            weekend_score,
            axes["weekend_letter"],
        ),
        _make_trait(
            "consistency",
            "Cadencia anual",
            "P",
            "Picos",
            "R",
            "Regular",
            consistency_score,
            axes["consistency_letter"],
        ),
        _make_trait(
            "ticket",
            "Perfil de ticket",
            "M",
            "Micro-Goteo",
            "G",
            "Gran Plan",
            ticket_score,
            axes["ticket_letter"],
        ),
    )

    return PersonalityReport(
        code=code,
        archetype_key=profile["key"],
        title=profile["title"],
        tagline=profile["tagline"],
        description=description,
        aura_colors=profile["aura_colors"],
        legend=legend,
        traits=traits,
        is_solo=is_solo,
    )


# =============================================================================
# Top-level report assembly
# =============================================================================


def build_wrapped_report(
    data: TricountData,
    year: int | Literal["all"] | None = None,
    aliases: dict[str, dict[str, str]] | None = None,
) -> WrappedReport:
    """Filter valid Tricount expenses for a period and compute the full WrappedReport."""
    resolved_year = _resolve_year_filter(year)

    reason_counts: Counter[str] = Counter()
    for skipped in data.skipped_entries:
        reason_counts[skipped.reason] += 1

    all_valid: list[Expense] = []
    filtered_invalid_count = 0
    for expense in data.expenses:
        reason = get_expense_exclusion_reason(expense)
        if reason is None:
            all_valid.append(expense)
        else:
            reason_counts[reason] += 1
            filtered_invalid_count += 1

    if not all_valid:
        exclusions = _build_exclusions_summary(
            reason_counts,
            parse_skipped=len(data.skipped_entries),
            filtered_invalid=filtered_invalid_count,
            outside_period=0,
        )
        raise EmptyPeriodError(
            "No valid expenses found in this Tricount.",
            exclusions=exclusions,
        )

    outside_period_count = 0
    if resolved_year is None:
        filtered = all_valid
        is_all_time = True
        period_label = "Todo el histórico"
    else:
        filtered = []
        for exp in all_valid:
            if exp.date.year == resolved_year:
                filtered.append(exp)
            else:
                outside_period_count += 1
        if outside_period_count > 0:
            reason_counts[EXCLUSION_REASON_OUTSIDE_PERIOD] += outside_period_count
        is_all_time = False
        period_label = str(resolved_year)

    exclusions = _build_exclusions_summary(
        reason_counts,
        parse_skipped=len(data.skipped_entries),
        filtered_invalid=filtered_invalid_count,
        outside_period=outside_period_count,
    )

    if not filtered:
        available_years = sorted({exp.date.year for exp in all_valid})
        years_text = ", ".join(str(y) for y in available_years)
        raise EmptyPeriodError(
            f"No valid expenses found for year {resolved_year}. "
            f"Available years: {years_text}.",
            exclusions=exclusions,
        )

    currency = (data.currency or "EUR").strip().upper() or "EUR"
    total_spent = _quantize(
        sum((_quantize(exp.amount) for exp in filtered), ZERO)
    )
    expense_count = len(filtered)
    average_ticket = _quantize(total_spent / Decimal(expense_count))

    meta = ReportMeta(
        title=data.title.strip() or "Tricount",
        emoji=data.emoji,
        period_label=period_label,
        is_all_time=is_all_time,
        year=resolved_year,
        currency=currency,
        currency_symbol=_get_currency_symbol(currency),
        participants=_build_participants_list(data.participants, filtered),
        generated_at=date.today().isoformat(),
    )

    totals = ReportTotals(
        total_spent=total_spent,
        total_spent_formatted=format_currency(total_spent, currency),
        expense_count=expense_count,
        average_ticket=average_ticket,
        average_ticket_formatted=format_currency(average_ticket, currency),
        fun_comparison=_compute_fun_comparison(total_spent),
    )

    rivalry = _build_rivalry(filtered, data.participants, total_spent, currency)
    balances = _build_balances(filtered, data.participants, currency)
    monthly = _build_monthly(filtered, currency, target_year=resolved_year)
    categories = _build_categories(filtered, total_spent, aliases, currency)
    epic_expenses, smallest_expense = _build_epic_and_smallest(filtered, currency, aliases)
    habits = _build_habits(filtered, currency)
    summary = _build_summary(totals, rivalry, monthly, categories, habits)
    first_expense = _build_first_expense(filtered, data.participants, currency, aliases)
    calendar_report = _build_calendar(
        filtered,
        habits.longest_streak,
        currency,
        target_year=resolved_year,
    )
    personality = _build_personality(filtered, totals, rivalry, monthly, habits, currency)

    return WrappedReport(
        meta=meta,
        totals=totals,
        rivalry=rivalry,
        monthly=monthly,
        categories=categories,
        epic_expenses=epic_expenses,
        smallest_expense=smallest_expense,
        habits=habits,
        summary=summary,
        exclusions=exclusions,
        balances=balances,
        first_expense=first_expense,
        calendar=calendar_report,
        personality=personality,
    )
