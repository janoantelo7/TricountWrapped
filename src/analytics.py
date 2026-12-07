"""Analytics engine for transforming Tricount data into a Wrapped report."""

from __future__ import annotations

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

REPORT_SCHEMA_VERSION = "1.1"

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
    )
