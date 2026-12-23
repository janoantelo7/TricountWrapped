"""Deterministic realistic Tricount mock data generator supporting 1..N participants."""

from __future__ import annotations

import random
import uuid
from collections.abc import Sequence
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

from src.i18n import DEFAULT_LANG, Language, normalize_lang
from src.models import Allocation, Expense, Participant, TricountData

_CENT = Decimal("0.01")
_HUNDRED = Decimal("100")

_MOCK_PARTICIPANT_NAMES_BY_LANG: dict[Language, tuple[str, ...]] = {
    "es": (
        "Alex",
        "Lucía",
        "Marcos",
        "Elena",
        "Sofía",
        "Diego",
        "Paula",
        "Hugo",
    ),
    "en": (
        "Alex",
        "Lucy",
        "Mark",
        "Emma",
        "Sophia",
        "Daniel",
        "Paula",
        "Hugo",
    ),
}
_MOCK_PARTICIPANT_NAMES: tuple[str, ...] = _MOCK_PARTICIPANT_NAMES_BY_LANG["es"]

_PARTICIPANT_FALLBACK_LABEL: dict[Language, str] = {
    "es": "Participante",
    "en": "Participant",
}

_MOCK_TITLES_BY_LANG: dict[Language, tuple[str, str, str]] = {
    "es": ("Mis Gastos", "Piso y Escapadas", "Viaje y Planes en Grupo"),
    "en": ("My Expenses", "Flat & Getaways", "Group Trip & Plans"),
}

_MONTH_MAX_DAY: dict[int, int] = {
    1: 31,
    2: 28,
    3: 31,
    4: 30,
    5: 31,
    6: 30,
    7: 31,
    8: 31,
    9: 30,
    10: 31,
    11: 30,
    12: 31,
}

# Monthly counts sum to 150 valid expenses, with a clear August peak,
# an empty February, and a quiet November.
_MONTH_TARGET_COUNTS: dict[int, int] = {
    1: 11,
    2: 0,
    3: 12,
    4: 13,
    5: 14,
    6: 13,
    7: 15,
    8: 28,
    9: 13,
    10: 12,
    11: 4,
    12: 15,
}

# (description, category, min_eur, max_eur, weight)
_RECURRING_POOL: tuple[tuple[str, str, float, float, int], ...] = (
    ("Café de especialidad", "FOOD_AND_DRINK", 3.50, 8.20, 14),
    ("Compra Mercadona", "GROCERIES", 32.00, 78.00, 11),
    ("Mercadona semanal", "GROCERIES", 44.00, 89.00, 7),
    ("Gasolina", "TRANSPORT", 42.00, 68.00, 8),
    ("Cena sushi", "FOOD_AND_DRINK", 34.00, 64.00, 7),
    ("Panadería artesanal", "FOOD_AND_DRINK", 4.20, 11.50, 6),
    ("Frutería del barrio", "GROCERIES", 12.00, 26.00, 6),
    ("Tapas viernes", "FOOD_AND_DRINK", 22.00, 48.00, 6),
    ("Vermut domingo", "FOOD_AND_DRINK", 14.00, 32.00, 5),
    ("Cine y palomitas", "ENTERTAINMENT", 18.00, 29.00, 4),
    ("Uber vuelta a casa", "TRANSPORT", 9.50, 24.00, 5),
    ("Farmacia", "OTHER", 8.50, 34.00, 4),
    ("Brunch domingo", "FOOD_AND_DRINK", 24.00, 42.00, 4),
    ("Ikea cosas piso", "SHOPPING", 19.00, 65.00, 3),
    ("Helado paseo", "FOOD_AND_DRINK", 6.00, 11.00, 4),
    ("Pizza noche peli", "FOOD_AND_DRINK", 18.00, 32.00, 4),
    ("Ferretería piso", "SHOPPING", 7.50, 28.00, 3),
    ("Entradas teatro", "ENTERTAINMENT", 36.00, 74.00, 2),
)

_RECURRING_POOL_EN: tuple[tuple[str, str, float, float, int], ...] = (
    ("Specialty coffee", "FOOD_AND_DRINK", 3.50, 8.20, 14),
    ("Grocery run", "GROCERIES", 32.00, 78.00, 11),
    ("Weekly groceries", "GROCERIES", 44.00, 89.00, 7),
    ("Gas", "TRANSPORT", 42.00, 68.00, 8),
    ("Sushi dinner", "FOOD_AND_DRINK", 34.00, 64.00, 7),
    ("Artisan bakery", "FOOD_AND_DRINK", 4.20, 11.50, 6),
    ("Corner produce market", "GROCERIES", 12.00, 26.00, 6),
    ("Friday tapas", "FOOD_AND_DRINK", 22.00, 48.00, 6),
    ("Sunday drinks", "FOOD_AND_DRINK", 14.00, 32.00, 5),
    ("Movies & popcorn", "ENTERTAINMENT", 18.00, 29.00, 4),
    ("Uber ride home", "TRANSPORT", 9.50, 24.00, 5),
    ("Pharmacy", "OTHER", 8.50, 34.00, 4),
    ("Sunday brunch", "FOOD_AND_DRINK", 24.00, 42.00, 4),
    ("Ikea home essentials", "SHOPPING", 19.00, 65.00, 3),
    ("Gelato stroll", "FOOD_AND_DRINK", 6.00, 11.00, 4),
    ("Movie night pizza", "FOOD_AND_DRINK", 18.00, 32.00, 4),
    ("Hardware store supplies", "SHOPPING", 7.50, 28.00, 3),
    ("Theater tickets", "ENTERTAINMENT", 36.00, 74.00, 2),
)

_RECURRING_POOL_BY_LANG: dict[Language, tuple[tuple[str, str, float, float, int], ...]] = {
    "es": _RECURRING_POOL,
    "en": _RECURRING_POOL_EN,
}

_MOCK_COPY_BY_LANG: dict[Language, dict[str, str]] = {
    "es": {
        "sofa": "Sofá cama salón",
        "menorca": "Vuelos y apartamento Menorca",
        "coffee": "Café de especialidad",
        "groceries": "Compra Mercadona",
        "weekly_groceries": "Mercadona semanal",
        "kayaks": "Alquiler kayaks cala",
        "sushi": "Cena sushi",
        "gas": "Gasolina",
        "gelato": "Helado paseo marítimo",
        "bag": "Bolsa reutilizable súper",
        "spa": "Escapada spa Pirineos",
        "ctrl_balance_june": "Bizum ajuste gastos junio",
        "ctrl_balance_sep": "Liquidación tras vacaciones",
        "ctrl_income_jul": "Devolución fianza festival",
        "ctrl_deleted_aug": "Reserva duplicada hotel (borrada)",
    },
    "en": {
        "sofa": "Living room sofa bed",
        "menorca": "Flights & apartment Menorca",
        "coffee": "Specialty coffee",
        "groceries": "Grocery run",
        "weekly_groceries": "Weekly groceries",
        "kayaks": "Cove kayak rental",
        "sushi": "Sushi dinner",
        "gas": "Gas",
        "gelato": "Boardwalk gelato",
        "bag": "Reusable grocery bag",
        "spa": "Pyrenees spa getaway",
        "ctrl_balance_june": "Transfer June expenses adjustment",
        "ctrl_balance_sep": "Post-vacation settlement",
        "ctrl_income_jul": "Festival deposit refund",
        "ctrl_deleted_aug": "Duplicate hotel booking (deleted)",
    },
}


def _quantize(value: Decimal) -> Decimal:
    """Round a Decimal value to 2 decimal places using ROUND_HALF_UP."""
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


def _make_split_allocations(
    amount: Decimal,
    participant_ids: Sequence[str],
) -> tuple[Allocation, ...]:
    """Create an equal-ratio allocation tuple whose parts sum exactly to amount."""
    count = len(participant_ids)
    if count == 0:
        return ()
    total_cents = int((_quantize(amount) * _HUNDRED).to_integral_value(rounding=ROUND_HALF_UP))
    base_cents, remainder_cents = divmod(total_cents, count)
    allocations: list[Allocation] = []
    for idx, pid in enumerate(participant_ids):
        share_cents = base_cents + (1 if idx < remainder_cents else 0)
        allocations.append(
            Allocation(
                participant_id=pid,
                amount=Decimal(share_cents) / _HUNDRED,
                allocation_type="RATIO",
                share_ratio=1,
            )
        )
    return tuple(allocations)


def _build_mock_participants(
    participants_count: int,
    lang: str | None = DEFAULT_LANG,
) -> tuple[Participant, ...]:
    """Build deterministic active mock participants for the requested count."""
    if participants_count < 1:
        raise ValueError("participants_count must be at least 1.")

    resolved_lang = normalize_lang(lang)
    base_names = _MOCK_PARTICIPANT_NAMES_BY_LANG["es"]
    localized_names = _MOCK_PARTICIPANT_NAMES_BY_LANG[resolved_lang]
    fallback_label = _PARTICIPANT_FALLBACK_LABEL[resolved_lang]

    items: list[Participant] = []
    for idx in range(participants_count):
        if idx < len(localized_names):
            name = localized_names[idx]
            # Keep participant IDs canonical across languages for exact parity.
            slug = base_names[idx].lower().replace("í", "i").replace("ó", "o")
        else:
            name = f"{fallback_label} {idx + 1}"
            slug = f"p{idx + 1}"
        items.append(
            Participant(
                id=f"mock-participant-{slug}",
                name=name,
                status="ACTIVE",
            )
        )
    return tuple(items)


def _safe_days_for_month(month: int) -> list[int]:
    """Return candidate day numbers that prevent accidental 6+ day streaks."""
    max_day = _MONTH_MAX_DAY[month]
    if month == 8:
        # Reserve Aug 9 and Aug 16 as gap guards around the Aug 10..15 streak.
        return [
            d
            for d in range(1, max_day + 1)
            if d not in (9, 10, 11, 12, 13, 14, 15, 16) and d % 5 != 0
        ]
    return [d for d in range(1, max_day + 1) if d % 5 != 0]


def generate_mock_tricount(
    year: int | None = None,
    seed: int = 42,
    participants_count: int = 2,
    lang: str | None = DEFAULT_LANG,
) -> TricountData:
    """Generate a deterministic mock Tricount dataset for 1..N participants."""
    resolved_lang = normalize_lang(lang)
    target_year = date.today().year if year is None else year
    rng = random.Random(seed)

    participants = _build_mock_participants(participants_count, lang=resolved_lang)
    alex = participants[0]
    lucia = participants[1] if participants_count >= 2 else participants[0]
    third = participants[2] if participants_count >= 3 else lucia

    copy = _MOCK_COPY_BY_LANG[resolved_lang]
    pool = _RECURRING_POOL_BY_LANG[resolved_lang]

    # Pre-build weighted pool for random expense selection.
    descriptions = [item[0] for item in pool]
    categories = [item[1] for item in pool]
    ranges = [(item[2], item[3]) for item in pool]
    weights = [item[4] for item in pool]

    draft_specs: list[dict[str, object]] = []

    # 1. Fixed anchor expenses guaranteeing key Wrapped highlights:
    #    - 3 epic expenses (clearly highest in the year)
    #    - 1 micro-expense of exactly 0.85 EUR
    #    - 6-day consecutive spending streak in August (Aug 10..15)
    fixed_by_month: dict[int, list[dict[str, object]]] = {
        5: [
            {
                "day": 18,
                "description": copy["sofa"],
                "category": "SHOPPING",
                "amount": Decimal("489.00"),
                "payer": alex,
            },
        ],
        8: [
            {
                "day": 4,
                "description": copy["menorca"],
                "category": "TRAVEL",
                "amount": Decimal("648.50"),
                "payer": alex,
            },
            # 6-day consecutive streak: Aug 10..15
            {
                "day": 10,
                "description": copy["coffee"],
                "category": "FOOD_AND_DRINK",
                "amount": Decimal("6.80"),
                "payer": lucia,
            },
            {
                "day": 11,
                "description": copy["groceries"],
                "category": "GROCERIES",
                "amount": Decimal("58.40"),
                "payer": lucia,
            },
            {
                "day": 12,
                "description": copy["kayaks"],
                "category": "ENTERTAINMENT",
                "amount": Decimal("46.00"),
                "payer": alex,
            },
            {
                "day": 13,
                "description": copy["sushi"],
                "category": "FOOD_AND_DRINK",
                "amount": Decimal("54.20"),
                "payer": alex,
            },
            {
                "day": 14,
                "description": copy["gas"],
                "category": "TRANSPORT",
                "amount": Decimal("51.75"),
                "payer": lucia,
            },
            {
                "day": 15,
                "description": copy["gelato"],
                "category": "FOOD_AND_DRINK",
                "amount": Decimal("7.60"),
                "payer": lucia,
            },
        ],
        10: [
            {
                "day": 12,
                "description": copy["bag"],
                "category": "GROCERIES",
                "amount": Decimal("0.85"),
                "payer": lucia,
            },
        ],
        12: [
            {
                "day": 21,
                "description": copy["spa"],
                "category": "TRAVEL",
                "amount": Decimal("375.00"),
                "payer": lucia,
            },
        ],
    }

    # Ensure each core concept appears multiple times with exact phrasing.
    guaranteed_concepts: list[tuple[int, str, str, Decimal]] = [
        (1, copy["groceries"], "GROCERIES", Decimal("52.30")),
        (3, copy["weekly_groceries"], "GROCERIES", Decimal("67.90")),
        (4, copy["sushi"], "FOOD_AND_DRINK", Decimal("48.50")),
        (6, copy["gas"], "TRANSPORT", Decimal("57.40")),
        (7, copy["coffee"], "FOOD_AND_DRINK", Decimal("7.20")),
        (8, copy["weekly_groceries"], "GROCERIES", Decimal("74.10")),
        (9, copy["groceries"], "GROCERIES", Decimal("46.80")),
        (12, copy["sushi"], "FOOD_AND_DRINK", Decimal("59.00")),
    ]
    for month, desc, cat, amt in guaranteed_concepts:
        safe_days = _safe_days_for_month(month)
        fixed_by_month.setdefault(month, []).append(
            {
                "day": rng.choice(safe_days),
                "description": desc,
                "category": cat,
                "amount": amt,
                "payer": lucia if amt < Decimal("45.00") else alex,
            }
        )

    # 2. Fill each month up to its target count using deterministic sampling.
    for month in range(1, 13):
        target_count = _MONTH_TARGET_COUNTS[month]
        month_fixed = fixed_by_month.get(month, [])
        for spec in month_fixed:
            draft_specs.append(
                {
                    "month": month,
                    "day": spec["day"],
                    "description": spec["description"],
                    "category": spec["category"],
                    "amount": spec["amount"],
                    "payer": spec["payer"],
                    "status": "ACTIVE",
                    "entry_type": "MANUAL",
                    "transaction_type": "NORMAL",
                    "is_income": False,
                }
            )

        remaining = max(0, target_count - len(month_fixed))
        safe_days = _safe_days_for_month(month)
        for _ in range(remaining):
            idx = rng.choices(range(len(pool)), weights=weights, k=1)[0]
            desc = descriptions[idx]
            cat = categories[idx]
            low, high = ranges[idx]
            amount = _quantize(Decimal(str(rng.uniform(low, high))))
            if participants_count == 1:
                payer = alex
            elif participants_count == 2:
                # Keep participant #2 paying slightly more often on everyday items and #1 on higher ones.
                if amount <= Decimal("20.00"):
                    payer = lucia if rng.random() < 0.65 else alex
                else:
                    payer = alex if rng.random() < 0.56 else lucia
            else:
                if amount <= Decimal("20.00"):
                    payer_weights = [24, 38] + [
                        max(10, 26 - 4 * i) for i in range(participants_count - 2)
                    ]
                else:
                    payer_weights = [40, 28] + [
                        max(10, 22 - 3 * i) for i in range(participants_count - 2)
                    ]
                payer = rng.choices(participants, weights=payer_weights, k=1)[0]

            draft_specs.append(
                {
                    "month": month,
                    "day": rng.choice(safe_days),
                    "description": desc,
                    "category": cat,
                    "amount": amount,
                    "payer": payer,
                    "status": "ACTIVE",
                    "entry_type": "MANUAL",
                    "transaction_type": "NORMAL",
                    "is_income": False,
                }
            )

    # 3. Control entries that analytics must filter out:
    #    - 2 reimbursements (transaction_type="BALANCE")
    #    - 1 income (transaction_type="INCOME", raw_amount > 0)
    #    - 1 deleted expense (status="DELETED")
    control_specs: list[dict[str, object]] = [
        {
            "month": 6,
            "day": 28,
            "description": copy["ctrl_balance_june"],
            "category": "OTHER",
            "amount": Decimal("145.00"),
            "payer": lucia,
            "status": "ACTIVE",
            "entry_type": "MANUAL",
            "transaction_type": "BALANCE",
            "is_income": False,
        },
        {
            "month": 9,
            "day": 2,
            "description": copy["ctrl_balance_sep"],
            "category": "OTHER",
            "amount": Decimal("210.00"),
            "payer": third if participants_count >= 3 else alex,
            "status": "ACTIVE",
            "entry_type": "MANUAL",
            "transaction_type": "BALANCE",
            "is_income": False,
        },
        {
            "month": 7,
            "day": 19,
            "description": copy["ctrl_income_jul"],
            "category": "ENTERTAINMENT",
            "amount": Decimal("90.00"),
            "payer": alex,
            "status": "ACTIVE",
            "entry_type": "MANUAL",
            "transaction_type": "INCOME",
            "is_income": True,
        },
        {
            "month": 8,
            "day": 22,
            "description": copy["ctrl_deleted_aug"],
            "category": "TRAVEL",
            "amount": Decimal("999.00"),
            "payer": lucia,
            "status": "DELETED",
            "entry_type": "MANUAL",
            "transaction_type": "NORMAL",
            "is_income": False,
        },
    ]
    draft_specs.extend(control_specs)

    # Materialize sorted Expense objects with deterministic timestamps and UUIDs.
    expenses_with_dt: list[tuple[datetime, int, dict[str, object]]] = []
    for order_idx, spec in enumerate(draft_specs):
        hour = rng.randint(9, 22)
        minute = rng.randint(0, 59)
        second = rng.randint(0, 59)
        dt = datetime(
            target_year,
            int(spec["month"]),  # type: ignore[arg-type]
            int(spec["day"]),  # type: ignore[arg-type]
            hour,
            minute,
            second,
        )
        expenses_with_dt.append((dt, order_idx, spec))

    expenses_with_dt.sort(key=lambda item: (item[0], item[1]))

    all_participant_ids = [p.id for p in participants]
    expenses: list[Expense] = []
    for seq_idx, (dt, _order_idx, spec) in enumerate(expenses_with_dt, start=1):
        amount: Decimal = spec["amount"]  # type: ignore[assignment]
        is_income: bool = bool(spec["is_income"])
        raw_amount = amount if is_income else -amount
        payer: Participant = spec["payer"]  # type: ignore[assignment]
        deterministic_uuid = str(
            uuid.UUID(int=rng.getrandbits(128), version=4)
        )
        created_dt = dt + timedelta(minutes=rng.randint(1, 45))

        if participants_count >= 3 and amount <= Decimal("15.00") and seq_idx % 4 == 0:
            # Occasional 2-person subset split for realistic group balances.
            other_candidates = [pid for pid in all_participant_ids if pid != payer.id]
            split_ids = [payer.id, other_candidates[seq_idx % len(other_candidates)]]
        else:
            split_ids = all_participant_ids

        expenses.append(
            Expense(
                id=str(1000 + seq_idx),
                uuid=deterministic_uuid,
                description=str(spec["description"]),
                amount=amount,
                raw_amount=raw_amount,
                currency="EUR",
                date=dt,
                created=created_dt,
                payer_id=payer.id,
                payer_name=payer.name,
                status=str(spec["status"]),
                entry_type=str(spec["entry_type"]),
                transaction_type=str(spec["transaction_type"]),
                category=str(spec["category"]),
                category_custom=None,
                allocations=_make_split_allocations(amount, split_ids),
            )
        )

    solo_title, duo_title, group_title = _MOCK_TITLES_BY_LANG[resolved_lang]
    if participants_count == 1:
        mock_title = solo_title
    elif participants_count == 2:
        mock_title = duo_title
    else:
        mock_title = group_title

    return TricountData(
        id="mock-tricount-piso-escapadas",
        title=mock_title,
        currency="EUR",
        emoji="✨",
        participants=participants,
        expenses=tuple(expenses),
    )
