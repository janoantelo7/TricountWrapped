"""Comprehensive unit and integration tests for Tricount Couple Wrapped."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from src import __version__, get_project_version
from src.analytics import (
    _CATEGORY_LABELS_BY_LANG,
    _PERSONALITY_ARCHETYPES_BY_LANG,
    EXCLUSION_REASON_INACTIVE_STATUS,
    EXCLUSION_REASON_INCOME,
    EXCLUSION_REASON_OUTSIDE_PERIOD,
    EXCLUSION_REASON_POSITIVE_AMOUNT,
    EXCLUSION_REASON_REIMBURSEMENT,
    EXCLUSION_REASON_ZERO_AMOUNT,
    REPORT_SCHEMA_VERSION,
    EmptyPeriodError,
    PayerStat,
    _build_monthly,
    _build_rivalry_tagline,
    _format_date_range,
    _format_long_date,
    _format_short_date,
    apply_aliases,
    build_wrapped_report,
    format_currency,
    format_signed_currency,
    get_expense_exclusion_reason,
    is_valid_expense,
    load_aliases,
    normalize_description,
    resolve_expense_category,
)
from src.i18n import DEFAULT_LANG, SUPPORTED_LANGUAGES, normalize_lang
from src.mock_data import generate_mock_tricount
from src.models import (
    SKIP_REASON_DESCRIPTIONS_ES,
    SKIP_REASON_INVALID_AMOUNT,
    SKIP_REASON_INVALID_DATE,
    SKIP_REASON_MALFORMED_ENTRY,
    SKIP_REASON_MISSING_AMOUNT,
    SKIP_REASON_MISSING_DATE,
    Allocation,
    Expense,
    Participant,
    SkippedEntry,
    TricountData,
    get_skip_reason_description,
    load_tricount_json,
    parse_tricount_json,
)
from src.renderer import (
    DEFAULT_TEMPLATES_DIR,
    DEFAULT_THEME,
    ThemeManifest,
    list_available_themes,
    load_theme_manifest,
    render_wrapped_html,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _make_membership(
    uuid: str,
    display_name: str,
    numeric_id: int = 1,
    wrapper: str = "RegistryMembershipNonUser",
    status: str = "ACTIVE",
) -> dict:
    """Build a synthetic bunq/Tricount membership payload."""
    inner = {
        "id": numeric_id,
        "uuid": uuid,
        "status": status,
        "alias": {"display_name": display_name},
    }
    if wrapper:
        return {wrapper: inner}
    return inner


def _make_entry(
    entry_id: int,
    uuid: str,
    description: str,
    amount_value: str,
    date_str: str,
    payer_membership: dict,
    *,
    currency: str = "EUR",
    local_amount_value: str | None = None,
    local_currency: str = "USD",
    created_str: str | None = "2026-12-31 23:59:59.000000",
    status: str = "ACTIVE",
    entry_type: str = "NORMAL",
    transaction_type: str = "NORMAL",
    category: str = "OTHER",
    category_custom: str | None = None,
    allocations: list[dict] | None = None,
) -> dict:
    """Build a synthetic RegistryEntry payload matching the Tricount API."""
    entry: dict = {
        "id": entry_id,
        "uuid": uuid,
        "description": description,
        "amount": {"value": amount_value, "currency": currency},
        "date": date_str,
        "membership_owned": payer_membership,
        "status": status,
        "type": entry_type,
        "type_transaction": transaction_type,
        "category": category,
        "category_custom": category_custom,
        "allocations": allocations or [],
    }
    if created_str is not None:
        entry["created"] = created_str
    if local_amount_value is not None:
        entry["amount_local"] = {"value": local_amount_value, "currency": local_currency}
    return {"RegistryEntry": entry}


def _make_expense(
    *,
    exp_id: str = "1",
    description: str = "Cena",
    raw_amount: str = "-10.00",
    date_str: str = "2026-05-10 12:00:00",
    created_str: str | None = "2026-12-20 12:00:00",
    payer_id: str = "p1",
    payer_name: str = "Alex",
    status: str = "ACTIVE",
    entry_type: str = "MANUAL",
    transaction_type: str = "NORMAL",
    category: str = "FOOD",
    category_custom: str | None = None,
    currency: str = "EUR",
    allocations: tuple[Allocation, ...] = (),
) -> Expense:
    """Create a domain Expense object for analytics unit tests."""
    raw = Decimal(raw_amount)
    return Expense(
        id=exp_id,
        uuid=f"uuid-{exp_id}",
        description=description,
        amount=abs(raw),
        raw_amount=raw,
        currency=currency,
        date=datetime.fromisoformat(date_str),
        created=datetime.fromisoformat(created_str) if created_str else None,
        payer_id=payer_id,
        payer_name=payer_name,
        status=status,
        entry_type=entry_type,
        transaction_type=transaction_type,
        category=category,
        category_custom=category_custom,
        allocations=allocations,
    )


class TestModelsParsing(unittest.TestCase):
    """Tests for Tricount JSON parsing and domain model construction."""

    def test_parse_tricount_json_wrappers_amounts_dates_and_missing_payer(self) -> None:
        """Verify membership unwrapping, base vs local amount, date vs created, and types."""
        p1 = _make_membership("u-1", "  Alex  ", numeric_id=101, wrapper="RegistryMembershipNonUser")
        p2 = _make_membership("u-2", "Lucía", numeric_id=102, wrapper="RegistryMembershipUser")
        p3_unwrapped = _make_membership("u-3", "Invitado", numeric_id=103, wrapper="")

        entries = [
            _make_entry(
                1,
                "e-1",
                "Cena en Madrid",
                "-45.50",
                "2026-03-14 21:30:00.123456",
                p1,
                local_amount_value="-999.99",
                local_currency="USD",
                created_str="2026-12-01 09:00:00",
                allocations=[
                    {
                        "membership": p1,
                        "amount": {"value": "-22.75", "currency": "EUR"},
                        "type": "RATIO",
                        "share_ratio": 1,
                    },
                    {
                        "membership": p2,
                        "amount": {"value": "-22.75", "currency": "EUR"},
                        "type": "RATIO",
                        "share_ratio": 1,
                    },
                ],
            ),
            _make_entry(
                2,
                "e-2",
                "Ingreso compartido",
                "120.00",
                "2026-04-02 10:00:00",
                p2,
                transaction_type="INCOME",
                created_str=None,
            ),
            _make_entry(
                3,
                "e-3",
                "Liquidación",
                "-30.00",
                "2026-04-05",
                p1,
                transaction_type="BALANCE",
                created_str="not-a-date",
            ),
            _make_entry(
                4,
                "e-4",
                "Gasto borrado",
                "-18.00",
                "2026-04-06T14:20:00",
                p3_unwrapped,
                status="DELETED",
            ),
        ]

        raw_payload = {
            "Response": [
                {"Id": {"id": 999}},
                {
                    "Registry": {
                        "id": 42,
                        "title": "Viaje Pareja",
                        "currency": "EUR",
                        "emoji": "✨",
                        "memberships": [p1, p2],
                        "all_registry_entry": entries,
                    }
                },
            ]
        }

        parsed = parse_tricount_json(raw_payload)
        self.assertEqual(parsed.id, "42")
        self.assertEqual(parsed.title, "Viaje Pareja")
        self.assertEqual(parsed.currency, "EUR")
        self.assertEqual(parsed.emoji, "✨")

        participant_names = {p.id: p.name for p in parsed.participants}
        self.assertEqual(participant_names["u-1"], "Alex")
        self.assertEqual(participant_names["u-2"], "Lucía")
        # Missing payer from top-level memberships should be appended.
        self.assertIn("u-3", participant_names)
        self.assertEqual(participant_names["u-3"], "Invitado")

        self.assertEqual(len(parsed.expenses), 4)

        exp1 = parsed.expenses[0]
        self.assertEqual(exp1.raw_amount, Decimal("-45.50"))
        self.assertEqual(exp1.amount, Decimal("45.50"))
        self.assertEqual(exp1.currency, "EUR")
        self.assertEqual(exp1.date, datetime(2026, 3, 14, 21, 30, 0, 123456))
        self.assertEqual(exp1.created, datetime(2026, 12, 1, 9, 0, 0))
        self.assertEqual(exp1.payer_id, "u-1")
        self.assertEqual(exp1.payer_name, "Alex")
        self.assertEqual(len(exp1.allocations), 2)
        self.assertIsInstance(exp1.allocations[0], Allocation)
        self.assertEqual(exp1.allocations[0].amount, Decimal("22.75"))
        self.assertEqual(exp1.allocations[0].share_ratio, 1)

        exp2 = parsed.expenses[1]
        self.assertEqual(exp2.transaction_type, "INCOME")
        self.assertEqual(exp2.raw_amount, Decimal("120.00"))
        self.assertEqual(exp2.amount, Decimal("120.00"))
        self.assertIsNone(exp2.created)

        exp3 = parsed.expenses[2]
        self.assertEqual(exp3.transaction_type, "BALANCE")
        self.assertEqual(exp3.date, datetime(2026, 4, 5, 0, 0, 0))
        self.assertIsNone(exp3.created)

        exp4 = parsed.expenses[3]
        self.assertEqual(exp4.status, "DELETED")
        self.assertEqual(exp4.date, datetime(2026, 4, 6, 14, 20, 0))

    def test_load_tricount_json_from_file(self) -> None:
        """Verify load_tricount_json reads UTF-8 JSON files from disk."""
        p1 = _make_membership("u-1", "Alex")
        raw_payload = {
            "Response": [
                {
                    "Registry": {
                        "id": 7,
                        "title": "Casa",
                        "currency": "EUR",
                        "memberships": [p1],
                        "all_registry_entry": [
                            _make_entry(1, "e-1", "Panadería", "-2.40", "2026-01-15 08:30:00", p1)
                        ],
                    }
                }
            ]
        }
        with tempfile.TemporaryDirectory() as tmp_dir:
            json_path = Path(tmp_dir) / "sample.json"
            json_path.write_text(json.dumps(raw_payload, ensure_ascii=False), encoding="utf-8")
            loaded = load_tricount_json(json_path)

        self.assertEqual(loaded.title, "Casa")
        self.assertEqual(len(loaded.expenses), 1)
        self.assertEqual(loaded.expenses[0].description, "Panadería")
        self.assertEqual(loaded.expenses[0].amount, Decimal("2.40"))
        self.assertEqual(loaded.skipped_entries, ())

    def test_parse_tricount_json_skips_invalid_entries_with_warnings(self) -> None:
        """Verify malformed entries are skipped with privacy-safe warnings without aborting parsing."""
        p1 = _make_membership("u-1", "Alex", numeric_id=101)
        ghost_payer = _make_membership("u-ghost", "Fantasma", numeric_id=999)

        valid_with_bad_alloc = _make_entry(
            1,
            "e-valid",
            "Cena válida",
            "-30.00",
            "2026-05-10 20:00:00",
            p1,
            allocations=[
                {
                    "membership": p1,
                    "amount": {"value": "bad-decimal", "currency": "EUR"},
                    "type": "RATIO",
                    "share_ratio": "not-an-int",
                },
                {
                    "membership": p1,
                    "amount": {"value": "-15.00", "currency": "EUR"},
                    "type": "RATIO",
                    "share_ratio": "bad-ratio",
                },
            ],
        )
        missing_amount_entry = {
            "RegistryEntry": {
                "id": 2,
                "uuid": "e-no-amount",
                "description": "SECRETO_SIN_IMPORTE",
                "amount": {"currency": "EUR"},
                "date": "2026-05-11 10:00:00",
                "membership_owned": ghost_payer,
            }
        }
        invalid_amount_entry = {
            "RegistryEntry": {
                "id": 3,
                "uuid": "e-bad-amount",
                "description": "SECRETO_IMPORTE_MAL",
                "amount": {"value": "NaN", "currency": "EUR"},
                "date": "2026-05-12 10:00:00",
                "membership_owned": p1,
            }
        }
        missing_date_entry = {
            "RegistryEntry": {
                "id": 4,
                "uuid": "e-no-date",
                "description": "SECRETO_SIN_FECHA",
                "amount": {"value": "-12.00", "currency": "EUR"},
                "date": "   ",
                "membership_owned": p1,
            }
        }
        invalid_date_entry = {
            "RegistryEntry": {
                "id": 5,
                "uuid": "e-bad-date",
                "description": "SECRETO_FECHA_MAL",
                "amount": {"value": "-18.00", "currency": "EUR"},
                "date": "not-a-valid-date",
                "membership_owned": p1,
            }
        }

        raw_payload = {
            "Response": [
                {
                    "Registry": {
                        "id": 77,
                        "title": "Pruebas Tolerantes",
                        "currency": "EUR",
                        "memberships": [p1],
                        "all_registry_entry": [
                            None,
                            valid_with_bad_alloc,
                            missing_amount_entry,
                            invalid_amount_entry,
                            missing_date_entry,
                            invalid_date_entry,
                        ],
                    }
                }
            ]
        }

        with self.assertLogs("src.models", level="WARNING") as logs:
            parsed = parse_tricount_json(raw_payload)

        self.assertEqual(len(parsed.expenses), 1)
        self.assertEqual(parsed.expenses[0].id, "1")
        self.assertEqual(len(parsed.expenses[0].allocations), 1)
        self.assertEqual(parsed.expenses[0].allocations[0].amount, Decimal("15.00"))
        self.assertIsNone(parsed.expenses[0].allocations[0].share_ratio)

        # Payer from a skipped entry must not be added to participants.
        self.assertEqual([p.id for p in parsed.participants], ["u-1"])

        self.assertEqual(
            [(s.index, s.entry_id, s.reason) for s in parsed.skipped_entries],
            [
                (0, None, SKIP_REASON_MALFORMED_ENTRY),
                (2, "2", SKIP_REASON_MISSING_AMOUNT),
                (3, "3", SKIP_REASON_INVALID_AMOUNT),
                (4, "4", SKIP_REASON_MISSING_DATE),
                (5, "5", SKIP_REASON_INVALID_DATE),
            ],
        )

        # Warning logs must not leak raw expense descriptions.
        joined_logs = "\n".join(logs.output)
        self.assertNotIn("SECRETO_", joined_logs)

        # Structural errors at root payload level still fail loudly.
        with self.assertRaises(ValueError):
            parse_tricount_json({"Response": []})


class TestAnalytics(unittest.TestCase):
    """Tests for normalization, aliases, Decimal math, and wrapped metrics."""

    def test_normalize_description_and_aliases(self) -> None:
        """Verify accent stripping, whitespace collapse, exact match, contains ordering, and flat dicts."""
        self.assertEqual(normalize_description("  Café   de   Mañana! "), "cafe de manana!")
        self.assertEqual(normalize_description("MERCADONA\t\nsemanal"), "mercadona semanal")

        structured_aliases = {
            "exact": {"compra mercadona": "mercadona"},
            "contains": {
                "cafe": "cafe generico",
                "cafe de especialidad": "cafe especialidad",
            },
        }
        with tempfile.TemporaryDirectory() as tmp_dir:
            structured_path = Path(tmp_dir) / "aliases_structured.json"
            structured_path.write_text(json.dumps(structured_aliases), encoding="utf-8")
            loaded_structured = load_aliases(structured_path)

            flat_path = Path(tmp_dir) / "aliases_flat.json"
            flat_path.write_text(
                json.dumps({"  Café Mañana  ": "café"}), encoding="utf-8"
            )
            loaded_flat = load_aliases(flat_path)

        self.assertEqual(apply_aliases("compra mercadona", loaded_structured), "mercadona")
        # Longer contains key ("cafe de especialidad") must win over shorter ("cafe").
        self.assertEqual(
            apply_aliases("desayuno cafe de especialidad centro", loaded_structured),
            "cafe especialidad",
        )
        self.assertEqual(apply_aliases("cafe con leche", loaded_structured), "cafe generico")
        self.assertEqual(apply_aliases("cafe manana", loaded_flat), "café")
        self.assertEqual(load_aliases(None), {"exact": {}, "contains": {}})

    def test_format_currency_and_valid_expense_filter(self) -> None:
        """Verify Spanish currency formatting and filtering of non-expense entries."""
        self.assertEqual(format_currency(Decimal("1234.56"), "EUR"), "1.234,56 €")
        self.assertEqual(format_currency(Decimal("0.85"), "USD"), "0,85 $")
        self.assertEqual(format_currency(Decimal("42.00"), "GBP"), "42,00 £")
        self.assertEqual(format_currency(Decimal("100.5"), "CHF"), "100,50 CHF")

        self.assertTrue(is_valid_expense(_make_expense(raw_amount="-10.00")))
        self.assertFalse(is_valid_expense(_make_expense(status="DELETED", raw_amount="-10.00")))
        self.assertFalse(
            is_valid_expense(_make_expense(transaction_type="BALANCE", raw_amount="-10.00"))
        )
        self.assertFalse(
            is_valid_expense(_make_expense(transaction_type="INCOME", raw_amount="10.00"))
        )
        self.assertFalse(
            is_valid_expense(_make_expense(entry_type="SETTLEMENT", raw_amount="-10.00"))
        )
        self.assertFalse(is_valid_expense(_make_expense(raw_amount="0.00")))

    def test_exclusion_reasons_and_report_exclusions_summary(self) -> None:
        """Verify each exclusion reason is classified accurately and summarized on report/error."""
        self.assertIsNone(get_expense_exclusion_reason(_make_expense(raw_amount="-10.00")))
        self.assertEqual(
            get_expense_exclusion_reason(_make_expense(status="DELETED", raw_amount="-10.00")),
            EXCLUSION_REASON_INACTIVE_STATUS,
        )
        self.assertEqual(
            get_expense_exclusion_reason(_make_expense(transaction_type="INCOME", raw_amount="20.00")),
            EXCLUSION_REASON_INCOME,
        )
        self.assertEqual(
            get_expense_exclusion_reason(_make_expense(transaction_type="BALANCE", raw_amount="-20.00")),
            EXCLUSION_REASON_REIMBURSEMENT,
        )
        self.assertEqual(
            get_expense_exclusion_reason(_make_expense(raw_amount="0.00")),
            EXCLUSION_REASON_ZERO_AMOUNT,
        )
        self.assertEqual(
            get_expense_exclusion_reason(
                _make_expense(transaction_type="NORMAL", raw_amount="25.00")
            ),
            EXCLUSION_REASON_POSITIVE_AMOUNT,
        )

        data = TricountData(
            id="t-excl",
            title="Test Exclusiones",
            currency="EUR",
            emoji="🧾",
            participants=(Participant(id="p1", name="Alex"),),
            expenses=(
                _make_expense(exp_id="1", raw_amount="-40.00", date_str="2026-06-10 12:00:00"),
                _make_expense(exp_id="2", raw_amount="-15.00", date_str="2025-06-10 12:00:00"),
                _make_expense(
                    exp_id="3",
                    raw_amount="12.50",
                    transaction_type="NORMAL",
                    date_str="2026-06-11 12:00:00",
                ),
                _make_expense(
                    exp_id="4",
                    raw_amount="-50.00",
                    transaction_type="BALANCE",
                    date_str="2026-06-12 12:00:00",
                ),
                _make_expense(
                    exp_id="5",
                    raw_amount="30.00",
                    transaction_type="INCOME",
                    date_str="2026-06-13 12:00:00",
                ),
                _make_expense(
                    exp_id="6",
                    raw_amount="-10.00",
                    status="DELETED",
                    date_str="2026-06-14 12:00:00",
                ),
                _make_expense(
                    exp_id="7",
                    raw_amount="0.00",
                    date_str="2026-06-15 12:00:00",
                ),
            ),
            skipped_entries=(
                SkippedEntry(
                    index=0,
                    entry_id="90",
                    reason=SKIP_REASON_MISSING_AMOUNT,
                    detail="Missing 'amount.value'.",
                ),
                SkippedEntry(
                    index=1,
                    entry_id="91",
                    reason=SKIP_REASON_INVALID_DATE,
                    detail="Invalid or unparseable 'date'.",
                ),
            ),
        )

        report = build_wrapped_report(data, year=2026)
        self.assertEqual(report.totals.expense_count, 1)
        self.assertEqual(report.exclusions.parse_skipped, 2)
        self.assertEqual(report.exclusions.filtered_invalid, 5)
        self.assertEqual(report.exclusions.outside_period, 1)
        self.assertEqual(report.exclusions.total_excluded, 8)

        counts_by_reason = {item.reason: item.count for item in report.exclusions.by_reason}
        self.assertEqual(
            counts_by_reason,
            {
                SKIP_REASON_MISSING_AMOUNT: 1,
                SKIP_REASON_INVALID_DATE: 1,
                EXCLUSION_REASON_INACTIVE_STATUS: 1,
                EXCLUSION_REASON_INCOME: 1,
                EXCLUSION_REASON_REIMBURSEMENT: 1,
                EXCLUSION_REASON_ZERO_AMOUNT: 1,
                EXCLUSION_REASON_POSITIVE_AMOUNT: 1,
                EXCLUSION_REASON_OUTSIDE_PERIOD: 1,
            },
        )
        self.assertEqual(report.to_dict()["exclusions"]["total_excluded"], 8)

        # When no valid expenses exist at all, EmptyPeriodError still exposes exclusions.
        only_excluded = TricountData(
            id="t-empty",
            title="Solo Excluidas",
            currency="EUR",
            emoji=None,
            participants=(Participant(id="p1", name="Alex"),),
            expenses=(
                _make_expense(
                    exp_id="1",
                    raw_amount="20.00",
                    transaction_type="NORMAL",
                    date_str="2026-06-10 12:00:00",
                ),
            ),
            skipped_entries=(
                SkippedEntry(
                    index=0,
                    entry_id="2",
                    reason=SKIP_REASON_MISSING_AMOUNT,
                    detail="Missing 'amount.value'.",
                ),
            ),
        )
        with self.assertRaises(EmptyPeriodError) as ctx:
            build_wrapped_report(only_excluded, year=2026)
        self.assertIsNotNone(ctx.exception.exclusions)
        assert ctx.exception.exclusions is not None
        self.assertEqual(ctx.exception.exclusions.total_excluded, 2)
        self.assertEqual(ctx.exception.exclusions.parse_skipped, 1)
        self.assertEqual(ctx.exception.exclusions.filtered_invalid, 1)

    def test_build_wrapped_report_exact_decimal_monthly_categories_habits(self) -> None:
        """Verify Decimal precision, 12 monthly buckets, categories, epic/smallest, weekdays, and streak."""
        participants = (
            Participant(id="p1", name="Alex"),
            Participant(id="p2", name="Lucía"),
        )
        expenses = (
            # Decimal precision check: 0.10 + 0.20 = 0.30 exactly
            _make_expense(
                exp_id="1",
                description="Chicle",
                raw_amount="-0.10",
                date_str="2026-01-05 10:00:00",  # Monday
                payer_id="p1",
                payer_name="Alex",
                category="FOOD_AND_DRINK",
            ),
            _make_expense(
                exp_id="2",
                description="Pipas",
                raw_amount="-0.20",
                date_str="2026-01-06 10:00:00",  # Tuesday (2-day streak)
                payer_id="p1",
                payer_name="Alex",
                category="FOOD_AND_DRINK",
            ),
            # 4-day consecutive streak in August (Mon 10 -> Thu 13)
            _make_expense(
                exp_id="3",
                description="Café de especialidad",
                raw_amount="-3.50",
                date_str="2026-08-10 09:00:00",
                created_str="2025-01-01 00:00:00",  # Ensure expense.date is used, NOT created
                payer_id="p1",
                payer_name="Alex",
                category="FOOD_AND_DRINK",
            ),
            _make_expense(
                exp_id="4",
                description="Entrada museo",
                raw_amount="-4.50",
                date_str="2026-08-11 09:30:00",
                payer_id="p1",
                payer_name="Alex",
                category="ENTERTAINMENT",
            ),
            _make_expense(
                exp_id="5",
                description="Compra Mercadona",
                raw_amount="-65.00",
                date_str="2026-08-12 19:00:00",
                payer_id="p2",
                payer_name="Lucía",
                category="GROCERIES",
            ),
            _make_expense(
                exp_id="6",
                description="Vuelo Roma",
                raw_amount="-320.00",
                date_str="2026-08-13 11:00:00",
                payer_id="p2",
                payer_name="Lucía",
                category="TRAVEL",
            ),
            # Categories extra entries (6 non-generic categories + 1 OTHER to test top 5 & OTHER exclusion)
            _make_expense(
                exp_id="7",
                description="Hotel Roma",
                raw_amount="-240.00",
                date_str="2026-08-13 15:00:00",  # Same day as flight, still 4-day streak with 5 expenses
                payer_id="p2",
                payer_name="Lucía",
                category="TRAVEL",
            ),
            _make_expense(
                exp_id="8",
                description="Camisa piso",
                raw_amount="-54.00",
                date_str="2026-09-18 21:00:00",  # Friday
                payer_id="p1",
                payer_name="Alex",
                category="SHOPPING",
            ),
            _make_expense(
                exp_id="9",
                description="Gasolina",
                raw_amount="-70.00",
                date_str="2026-10-03 12:00:00",  # Saturday
                payer_id="p2",
                payer_name="Lucía",
                category="TRANSPORT",
            ),
            _make_expense(
                exp_id="9b",
                description="Varios sin etiqueta",
                raw_amount="-100.00",
                date_str="2026-11-04 12:00:00",
                payer_id="p1",
                payer_name="Alex",
                category="OTHER",
            ),
            # Control entries that must be excluded
            _make_expense(
                exp_id="10",
                description="Bizum liquidación",
                raw_amount="-500.00",
                date_str="2026-08-14 10:00:00",
                payer_id="p1",
                payer_name="Alex",
                transaction_type="BALANCE",
            ),
            _make_expense(
                exp_id="11",
                description="Devolución fianza",
                raw_amount="200.00",
                date_str="2026-08-15 10:00:00",
                payer_id="p2",
                payer_name="Lucía",
                transaction_type="INCOME",
            ),
            _make_expense(
                exp_id="12",
                description="Error borrado",
                raw_amount="-999.00",
                date_str="2026-08-16 10:00:00",
                payer_id="p1",
                payer_name="Alex",
                status="DELETED",
            ),
        )

        data = TricountData(
            id="t1",
            title="Piso",
            currency="EUR",
            emoji="✨",
            participants=participants,
            expenses=expenses,
        )
        report = build_wrapped_report(data, year=2026)
        payload = report.to_dict()

        # Schema version contract
        self.assertEqual(REPORT_SCHEMA_VERSION, "1.3")
        self.assertEqual(payload["meta"]["schema_version"], "1.3")

        # Total: 0.10 + 0.20 + 3.50 + 4.50 + 65.00 + 320.00 + 240.00 + 54.00 + 70.00 + 100.00 = 857.30
        self.assertEqual(payload["totals"]["expense_count"], 10)
        self.assertAlmostEqual(payload["totals"]["total_spent"], 857.30, places=2)
        self.assertEqual(payload["totals"]["total_spent_formatted"], "857,30 €")

        # Rivalry: Alex paid 6 times (162.30 EUR), Lucía paid 4 times (695.00 EUR)
        self.assertEqual(payload["rivalry"]["top_by_count_id"], "p1")
        self.assertEqual(payload["rivalry"]["top_by_count_name"], "Alex")
        self.assertEqual(payload["rivalry"]["top_by_amount_id"], "p2")
        self.assertEqual(payload["rivalry"]["top_by_amount_name"], "Lucía")
        self.assertEqual(payload["rivalry"]["payers"][0]["name"], "Lucía")

        # Monthly: always 12 buckets, August is peak, quietest active is January
        months = payload["monthly"]["months"]
        self.assertEqual(len(months), 12)
        self.assertEqual([m["month"] for m in months], list(range(1, 13)))
        self.assertEqual(months[1]["total"], 0.0)
        self.assertEqual(months[1]["count"], 0)
        self.assertEqual(payload["monthly"]["peak_month"]["month"], 8)
        self.assertEqual(payload["monthly"]["quietest_month"]["count"], 0)
        self.assertEqual(payload["monthly"]["quietest_active_month"]["month"], 1)

        # Categories: top 5 by amount/frequency AND full sorted lists, excluding generic OTHER
        by_amount = payload["categories"]["by_amount"]
        by_frequency = payload["categories"]["by_frequency"]
        all_by_amount = payload["categories"]["all_by_amount"]
        all_by_count = payload["categories"]["all_by_count"]
        self.assertEqual(len(by_amount), 5)
        self.assertEqual(len(by_frequency), 5)
        self.assertEqual(len(all_by_amount), 6)
        self.assertEqual(len(all_by_count), 6)
        self.assertEqual(all_by_amount[:5], by_amount)
        self.assertEqual(all_by_count[:5], by_frequency)
        self.assertNotIn("Otro", [c["display_label"] for c in all_by_amount])
        self.assertNotIn("Otro", [c["display_label"] for c in all_by_count])
        self.assertEqual(by_amount[0]["display_label"], "Alojamiento")
        self.assertEqual(by_amount[0]["total"], 560.0)
        # Percentage uses full period total_spent (857.30), including the 100 EUR OTHER entry.
        self.assertAlmostEqual(by_amount[0]["total_pct"], 65.32, places=2)
        self.assertIn("Supermercado", [c["display_label"] for c in by_amount])
        self.assertIn("Entretenimiento", [c["display_label"] for c in by_amount])
        self.assertEqual(by_frequency[0]["display_label"], "Restaurantes y bares")
        self.assertEqual(by_frequency[0]["count"], 3)
        self.assertAlmostEqual(by_frequency[0]["count_pct"], 30.0, places=2)

        # Epic expenses: top 3 (translated Spanish category labels)
        self.assertEqual(len(payload["epic_expenses"]), 3)
        self.assertEqual(
            [e["description"] for e in payload["epic_expenses"]],
            ["Vuelo Roma", "Hotel Roma", "Varios sin etiqueta"],
        )
        self.assertEqual(payload["epic_expenses"][0]["category"], "Alojamiento")
        self.assertEqual([e["rank"] for e in payload["epic_expenses"]], [1, 2, 3])

        # Smallest expense
        self.assertEqual(payload["smallest_expense"]["description"], "Chicle")
        self.assertEqual(payload["smallest_expense"]["amount"], 0.10)

        # Habits: 7 weekdays, Thursday (weekday=3) has 320+240=560 EUR -> favorite_weekday
        self.assertEqual(len(payload["habits"]["weekdays"]), 7)
        self.assertEqual(payload["habits"]["favorite_weekday"]["weekday"], 3)
        self.assertEqual(payload["habits"]["longest_streak"]["days"], 4)
        self.assertEqual(payload["habits"]["longest_streak"]["start_date"], "2026-08-10")
        self.assertEqual(payload["habits"]["longest_streak"]["end_date"], "2026-08-13")
        self.assertEqual(payload["habits"]["longest_streak"]["expense_count"], 5)

        # Summary: exactly 4 highlights, including "Categoría top" (ranked by frequency)
        self.assertEqual(len(payload["summary"]["highlights"]), 4)
        self.assertEqual(payload["summary"]["highlights"][2]["label"], "Categoría top")
        self.assertEqual(payload["summary"]["highlights"][2]["value"], "Restaurantes y bares (3x)")
        self.assertTrue(payload["summary"]["archetype_title"])
        self.assertTrue(payload["summary"]["archetype_subtitle"])

    def test_categories_custom_aliases_and_all_other_fallback(self) -> None:
        """Verify category_custom priority, alias merging, standard merge, and all-OTHER fallback."""
        participants = (Participant(id="p1", name="Alex"),)
        expenses = (
            _make_expense(
                exp_id="1",
                description="Compra 1",
                raw_amount="-40.00",
                category="GROCERIES",
            ),
            _make_expense(
                exp_id="2",
                description="Compra 2",
                raw_amount="-20.00",
                category="OTHER",
                category_custom="  supermercado ",
            ),
            _make_expense(
                exp_id="3",
                description="Veterinario",
                raw_amount="-35.00",
                category="OTHER",
                category_custom="Perrito",
            ),
            _make_expense(
                exp_id="4",
                description="Pienso",
                raw_amount="-15.00",
                category="OTHER",
                category_custom="  Mascotas y vet ",
            ),
        )
        data = TricountData(
            id="t-custom",
            title="Casa",
            currency="EUR",
            emoji="🐾",
            participants=participants,
            expenses=expenses,
        )
        aliases = {
            "exact": {"perrito": "Mascotas"},
            "contains": {"mascotas": "Mascotas"},
        }
        report = build_wrapped_report(data, year=2026, aliases=aliases)
        by_amount = report.to_dict()["categories"]["by_amount"]

        self.assertEqual(len(by_amount), 2)
        self.assertEqual(by_amount[0]["display_label"], "Supermercado")
        self.assertEqual(by_amount[0]["total"], 60.0)
        self.assertEqual(by_amount[0]["count"], 2)
        self.assertEqual(by_amount[1]["display_label"], "Mascotas")
        self.assertEqual(by_amount[1]["total"], 50.0)
        self.assertEqual(by_amount[1]["count"], 2)

        # Standard TRAVEL maps to "Alojamiento" while custom category_custom="Viaje 🛫" stays separate.
        _, std_travel_label, _ = resolve_expense_category(
            _make_expense(exp_id="5", description="Hotel", raw_amount="-100.00", category="TRAVEL")
        )
        _, custom_travel_label, _ = resolve_expense_category(
            _make_expense(
                exp_id="6",
                description="Vuelo",
                raw_amount="-120.00",
                category="TRAVEL",
                category_custom="Viaje 🛫",
            )
        )
        self.assertEqual(std_travel_label, "Alojamiento")
        self.assertEqual(custom_travel_label, "Viaje 🛫")

        # Fallback when ALL valid expenses in the period are generic OTHER.
        only_other_data = TricountData(
            id="t-other",
            title="Sin etiquetas",
            currency="EUR",
            emoji=None,
            participants=participants,
            expenses=(
                _make_expense(exp_id="10", description="Algo", raw_amount="-12.00", category="OTHER"),
                _make_expense(exp_id="11", description="Otro", raw_amount="-8.00", category="GENERAL"),
            ),
        )
        other_report = build_wrapped_report(only_other_data, year=2026)
        other_cats = other_report.to_dict()["categories"]
        self.assertEqual(len(other_cats["by_amount"]), 1)
        self.assertEqual(other_cats["by_amount"][0]["display_label"], "Otro")
        self.assertEqual(other_cats["by_amount"][0]["total"], 20.0)
        self.assertEqual(other_cats["by_amount"][0]["total_pct"], 100.0)
        self.assertEqual(
            other_report.to_dict()["summary"]["highlights"][2]["value"],
            "Otro (2x)",
        )

    def test_empty_period_error_lists_available_years(self) -> None:
        """Verify EmptyPeriodError is raised with available years when a year has no expenses."""
        data = TricountData(
            id="t1",
            title="Piso",
            currency="EUR",
            emoji="✨",
            participants=(Participant(id="p1", name="Alex"),),
            expenses=(
                _make_expense(exp_id="1", date_str="2025-05-01 10:00:00"),
                _make_expense(exp_id="2", date_str="2026-05-01 10:00:00"),
            ),
        )
        with self.assertRaises(EmptyPeriodError) as ctx:
            build_wrapped_report(data, year=2020)

        message = str(ctx.exception)
        self.assertIn("2025", message)
        self.assertIn("2026", message)

    def test_build_wrapped_report_all_time_multi_year_separates_same_month(self) -> None:
        """Verify year='all' across multiple years keeps same-month buckets separate with exact Decimal totals."""
        participants = (
            Participant(id="p1", name="Alex"),
            Participant(id="p2", name="Lucía"),
        )
        expenses = (
            _make_expense(
                exp_id="1",
                description="Compra enero 2024 A",
                raw_amount="-100.10",
                date_str="2024-01-10 12:00:00",
                payer_id="p1",
                payer_name="Alex",
                category="GROCERIES",
            ),
            _make_expense(
                exp_id="2",
                description="Compra enero 2024 B",
                raw_amount="-0.20",
                date_str="2024-01-22 18:30:00",
                payer_id="p2",
                payer_name="Lucía",
                category="FOOD",
            ),
            _make_expense(
                exp_id="3",
                description="Hotel verano 2024",
                raw_amount="-180.00",
                date_str="2024-08-14 10:00:00",
                payer_id="p2",
                payer_name="Lucía",
                category="TRAVEL",
            ),
            _make_expense(
                exp_id="4",
                description="Cena enero 2025",
                raw_amount="-120.00",
                date_str="2025-01-15 21:00:00",
                payer_id="p1",
                payer_name="Alex",
                category="FOOD",
            ),
            # Excluded entries in other years/months must not affect buckets or date span.
            _make_expense(
                exp_id="5",
                description="Reembolso 2023",
                raw_amount="500.00",
                date_str="2023-05-01 10:00:00",
                payer_id="p1",
                payer_name="Alex",
                transaction_type="BALANCE",
            ),
            _make_expense(
                exp_id="6",
                description="Ingreso enero 2025",
                raw_amount="40.00",
                date_str="2025-01-18 10:00:00",
                payer_id="p2",
                payer_name="Lucía",
                transaction_type="INCOME",
            ),
            _make_expense(
                exp_id="7",
                description="Borrado 2026",
                raw_amount="-999.00",
                date_str="2026-03-01 10:00:00",
                payer_id="p1",
                payer_name="Alex",
                status="DELETED",
            ),
        )
        data = TricountData(
            id="t-multi",
            title="Histórico Pareja",
            currency="EUR",
            emoji="✨",
            participants=participants,
            expenses=expenses,
        )

        report = build_wrapped_report(data, year="all")
        payload = report.to_dict()

        self.assertTrue(payload["meta"]["is_all_time"])
        self.assertIsNone(payload["meta"]["year"])
        self.assertTrue(report.monthly.is_multi_year)
        self.assertTrue(payload["monthly"]["is_multi_year"])

        months = report.monthly.months
        self.assertEqual(len(months), 13)
        self.assertEqual(
            [m.key for m in months],
            [
                "2024-01",
                "2024-02",
                "2024-03",
                "2024-04",
                "2024-05",
                "2024-06",
                "2024-07",
                "2024-08",
                "2024-09",
                "2024-10",
                "2024-11",
                "2024-12",
                "2025-01",
            ],
        )

        by_key = {m.key: m for m in months}
        self.assertEqual(by_key["2024-01"].year, 2024)
        self.assertEqual(by_key["2024-01"].month, 1)
        self.assertEqual(by_key["2024-01"].total, Decimal("100.30"))
        self.assertEqual(by_key["2024-01"].total_formatted, "100,30 €")
        self.assertEqual(by_key["2024-01"].count, 2)
        self.assertEqual(by_key["2024-01"].label, "Enero 2024")
        self.assertEqual(by_key["2024-01"].short_label, "Ene 24")

        self.assertEqual(by_key["2025-01"].year, 2025)
        self.assertEqual(by_key["2025-01"].month, 1)
        self.assertEqual(by_key["2025-01"].total, Decimal("120.00"))
        self.assertEqual(by_key["2025-01"].total_formatted, "120,00 €")
        self.assertEqual(by_key["2025-01"].count, 1)
        self.assertEqual(by_key["2025-01"].label, "Enero 2025")
        self.assertEqual(by_key["2025-01"].short_label, "Ene 25")

        # August 2024 (180.00) must beat separated Januaries (100.30 and 120.00).
        self.assertEqual(report.monthly.peak_month.key, "2024-08")
        self.assertEqual(report.monthly.peak_month.label, "Agosto 2024")
        self.assertEqual(report.monthly.quietest_month.key, "2024-02")
        self.assertEqual(report.monthly.quietest_month.count, 0)
        self.assertEqual(report.monthly.quietest_month.total, Decimal("0.00"))
        self.assertIsNotNone(report.monthly.quietest_active_month)
        assert report.monthly.quietest_active_month is not None
        self.assertEqual(report.monthly.quietest_active_month.key, "2024-01")

        # Totals and counts across all buckets must match report totals exactly.
        self.assertEqual(
            sum((m.total for m in months), Decimal("0.00")),
            report.totals.total_spent,
        )
        self.assertEqual(sum(m.count for m in months), report.totals.expense_count)

        # Slide 8 receipt highlight must disambiguate the year.
        peak_highlight = next(
            h for h in payload["summary"]["highlights"] if h["label"] == "Mes récord"
        )
        self.assertEqual(peak_highlight["value"], "Agosto 2024 (180,00 €)")

    def test_build_wrapped_report_all_time_cross_year_boundary_uses_date_not_created(self) -> None:
        """Verify Dec->Jan cross-year span uses Expense.date (never created) with no outer zero padding."""
        data = TricountData(
            id="t-boundary",
            title="Fin de año",
            currency="EUR",
            emoji="🎆",
            participants=(Participant(id="p1", name="Alex"),),
            expenses=(
                _make_expense(
                    exp_id="1",
                    description="Uvas Nochevieja",
                    raw_amount="-35.00",
                    date_str="2024-12-31 23:30:00",
                    created_str="2025-01-03 10:00:00",
                ),
                _make_expense(
                    exp_id="2",
                    description="Desayuno Año Nuevo",
                    raw_amount="-15.00",
                    date_str="2025-01-02 09:00:00",
                    created_str="2025-02-01 10:00:00",
                ),
            ),
        )

        report = build_wrapped_report(data, year="all")
        self.assertTrue(report.monthly.is_multi_year)
        self.assertEqual([m.key for m in report.monthly.months], ["2024-12", "2025-01"])
        self.assertEqual(report.monthly.months[0].total, Decimal("35.00"))
        self.assertEqual(report.monthly.months[1].total, Decimal("15.00"))
        self.assertEqual(report.monthly.peak_month.key, "2024-12")
        self.assertEqual(report.monthly.quietest_month, report.monthly.quietest_active_month)
        self.assertEqual(report.monthly.quietest_month.key, "2025-01")

    def test_build_wrapped_report_all_time_single_year_keeps_12_months(self) -> None:
        """Verify year='all' with expenses in a single calendar year preserves 12-month layout."""
        data = TricountData(
            id="t-single-all",
            title="Un solo año",
            currency="EUR",
            emoji="✨",
            participants=(Participant(id="p1", name="Alex"),),
            expenses=(
                _make_expense(
                    exp_id="1",
                    description="Café enero",
                    raw_amount="-4.50",
                    date_str="2026-01-05 09:00:00",
                ),
                _make_expense(
                    exp_id="2",
                    description="Cena agosto",
                    raw_amount="-45.00",
                    date_str="2026-08-12 21:00:00",
                ),
            ),
        )

        report = build_wrapped_report(data, year="all")
        payload = report.to_dict()

        self.assertTrue(payload["meta"]["is_all_time"])
        self.assertFalse(payload["monthly"]["is_multi_year"])
        months = payload["monthly"]["months"]
        self.assertEqual(len(months), 12)
        self.assertEqual([m["key"] for m in months], [f"2026-{m:02d}" for m in range(1, 13)])
        self.assertTrue(all(m["year"] == 2026 for m in months))
        self.assertEqual(months[0]["label"], "Enero")
        self.assertEqual(months[0]["short_label"], "Ene")
        self.assertEqual(months[7]["label"], "Agosto")
        self.assertEqual(payload["monthly"]["peak_month"]["key"], "2026-08")

    def test_build_wrapped_report_multi_year_tie_breaking_and_leap_day(self) -> None:
        """Verify leap-day bucketing and deterministic earliest-(year, month) tie-breaking."""
        data = TricountData(
            id="t-leap",
            title="Bisiesto",
            currency="EUR",
            emoji="📅",
            participants=(Participant(id="p1", name="Alex"),),
            expenses=(
                _make_expense(
                    exp_id="1",
                    description="Cena bisiesta",
                    raw_amount="-50.00",
                    date_str="2024-02-29 20:00:00",
                ),
                _make_expense(
                    exp_id="2",
                    description="Cena febrero siguiente",
                    raw_amount="-50.00",
                    date_str="2025-02-28 20:00:00",
                ),
            ),
        )

        report = build_wrapped_report(data, year="all")
        by_key = {m.key: m for m in report.monthly.months}
        self.assertEqual(by_key["2024-02"].total, Decimal("50.00"))
        self.assertEqual(by_key["2025-02"].total, Decimal("50.00"))
        self.assertEqual(report.monthly.peak_month.key, "2024-02")
        self.assertIsNotNone(report.monthly.quietest_active_month)
        assert report.monthly.quietest_active_month is not None
        self.assertEqual(report.monthly.quietest_active_month.key, "2024-02")

    def test_build_wrapped_report_multi_year_gap_year_zero_fills_intermediate_months(self) -> None:
        """Verify continuous YYYY-MM buckets zero-fill a full empty intermediate year."""
        data = TricountData(
            id="t-gap",
            title="Con pausa",
            currency="EUR",
            emoji="🗓️",
            participants=(Participant(id="p1", name="Alex"),),
            expenses=(
                _make_expense(
                    exp_id="1",
                    description="Diciembre 2023",
                    raw_amount="-20.00",
                    date_str="2023-12-15 12:00:00",
                ),
                _make_expense(
                    exp_id="2",
                    description="Enero 2025",
                    raw_amount="-80.00",
                    date_str="2025-01-10 12:00:00",
                ),
            ),
        )

        report = build_wrapped_report(data, year="all")
        months = report.monthly.months
        self.assertEqual(len(months), 14)
        self.assertEqual(months[0].key, "2023-12")
        self.assertEqual(months[-1].key, "2025-01")
        gap_2024 = [m for m in months if m.year == 2024]
        self.assertEqual(len(gap_2024), 12)
        self.assertTrue(all(m.total == Decimal("0.00") and m.count == 0 for m in gap_2024))
        self.assertEqual(report.monthly.quietest_month.key, "2024-01")

    def test_build_monthly_empty_list_fallback(self) -> None:
        """Verify direct _build_monthly([], ...) returns 12 zero-filled buckets without crashing."""
        empty_default = _build_monthly([], "EUR")
        self.assertFalse(empty_default.is_multi_year)
        self.assertEqual(len(empty_default.months), 12)
        self.assertEqual([m.key for m in empty_default.months], [f"{m:02d}" for m in range(1, 13)])
        self.assertTrue(all(m.year is None and m.total == Decimal("0.00") for m in empty_default.months))
        self.assertIsNone(empty_default.quietest_active_month)
        self.assertEqual(empty_default.peak_month.month, 1)

        empty_targeted = _build_monthly([], "EUR", target_year=2026)
        self.assertFalse(empty_targeted.is_multi_year)
        self.assertEqual(
            [m.key for m in empty_targeted.months],
            [f"2026-{m:02d}" for m in range(1, 13)],
        )
        self.assertTrue(all(m.year == 2026 for m in empty_targeted.months))

    def test_multi_participant_rivalry_tagline_and_archetype(self) -> None:
        """Verify rivalry tie detection, archetype, and 0-payment members work for N>2 participants."""
        participants = (
            Participant(id="p1", name="Alex"),
            Participant(id="p2", name="Lucía"),
            Participant(id="p3", name="Marcos"),
        )

        # Case 1: 49% / 49% / 2% must NOT trigger a tie tagline or balanced archetype.
        skewed = TricountData(
            id="t-skew",
            title="Viaje 3",
            currency="EUR",
            emoji="✈️",
            participants=participants,
            expenses=(
                _make_expense(
                    exp_id="1",
                    raw_amount="-49.00",
                    date_str="2026-04-10 12:00:00",
                    payer_id="p1",
                    payer_name="Alex",
                ),
                _make_expense(
                    exp_id="2",
                    raw_amount="-49.00",
                    date_str="2026-04-11 12:00:00",
                    payer_id="p2",
                    payer_name="Lucía",
                ),
                _make_expense(
                    exp_id="3",
                    raw_amount="-2.00",
                    date_str="2026-04-12 12:00:00",
                    payer_id="p3",
                    payer_name="Marcos",
                ),
            ),
        )
        skewed_report = build_wrapped_report(skewed, year=2026)
        self.assertEqual(len(skewed_report.rivalry.payers), 3)
        self.assertNotIn("Empate técnico", skewed_report.rivalry.tagline)
        self.assertNotEqual(skewed_report.summary.archetype_title, "Equipo 50/50 de Manual")
        self.assertNotEqual(skewed_report.summary.archetype_title, "Reparto Equilibrado de Manual")

        # Case 2: Balanced 3-way split (34% / 33% / 33%) triggers group tie & balanced archetype.
        balanced = TricountData(
            id="t-bal",
            title="Piso 3",
            currency="EUR",
            emoji="🏠",
            participants=participants,
            expenses=(
                _make_expense(
                    exp_id="1",
                    raw_amount="-34.00",
                    date_str="2026-05-01 12:00:00",
                    payer_id="p1",
                    payer_name="Alex",
                ),
                _make_expense(
                    exp_id="2",
                    raw_amount="-33.00",
                    date_str="2026-05-02 12:00:00",
                    payer_id="p2",
                    payer_name="Lucía",
                ),
                _make_expense(
                    exp_id="3",
                    raw_amount="-33.00",
                    date_str="2026-05-03 12:00:00",
                    payer_id="p3",
                    payer_name="Marcos",
                ),
            ),
        )
        balanced_report = build_wrapped_report(balanced, year=2026)
        self.assertIn("Empate técnico entre los 3", balanced_report.rivalry.tagline)
        self.assertEqual(balanced_report.summary.archetype_title, "Reparto Equilibrado de Manual")
        self.assertIn("34% / 33% / 33%", balanced_report.summary.archetype_subtitle)

        # Case 3: Active participant who paid 0 times in a 4-person group is still included.
        four_group = TricountData(
            id="t-four",
            title="Escapada 4",
            currency="EUR",
            emoji="🏔️",
            participants=(
                Participant(id="p1", name="Alex"),
                Participant(id="p2", name="Lucía"),
                Participant(id="p3", name="Marcos"),
                Participant(id="p4", name="Elena"),
            ),
            expenses=(
                _make_expense(
                    exp_id="1",
                    raw_amount="-60.00",
                    date_str="2026-07-01 12:00:00",
                    payer_id="p1",
                    payer_name="Alex",
                ),
                _make_expense(
                    exp_id="2",
                    raw_amount="-40.00",
                    date_str="2026-07-02 12:00:00",
                    payer_id="p2",
                    payer_name="Lucía",
                ),
            ),
        )
        four_report = build_wrapped_report(four_group, year=2026)
        self.assertEqual(len(four_report.rivalry.payers), 4)
        by_name = {p.name: p for p in four_report.rivalry.payers}
        self.assertEqual(by_name["Marcos"].count, 0)
        self.assertEqual(by_name["Elena"].total, Decimal("0.00"))

    def test_real_balances_and_who_owes_whom_settlements(self) -> None:
        """Verify Decimal real balances and minimal who-owes-whom settlements from Allocations."""
        participants = (
            Participant(id="p1", name="Alex"),
            Participant(id="p2", name="Lucía"),
            Participant(id="p3", name="Marcos"),
        )
        # Expense 1: Alex pays 90.00, split 30 / 30 / 30
        # Expense 2: Lucía pays 30.00, split 10 / 10 / 10
        # Expense 3: Alex pays 20.00, ratio-only 1:1 between Alex and Marcos (10 / 0 / 10)
        # Paid: Alex=110.00, Lucía=30.00, Marcos=0.00
        # Owed: Alex=50.00, Lucía=40.00, Marcos=50.00
        # Net:  Alex=+60.00, Lucía=-10.00, Marcos=-50.00 -> Transfers: Marcos->Alex 50.00, Lucía->Alex 10.00
        data = TricountData(
            id="t-bal-real",
            title="Cuentas Reales",
            currency="EUR",
            emoji="💶",
            participants=participants,
            expenses=(
                _make_expense(
                    exp_id="1",
                    description="Cena grupo",
                    raw_amount="-90.00",
                    date_str="2026-06-01 21:00:00",
                    payer_id="p1",
                    payer_name="Alex",
                    allocations=(
                        Allocation(participant_id="p1", amount=Decimal("30.00"), allocation_type="AMOUNT"),
                        Allocation(participant_id="p2", amount=Decimal("30.00"), allocation_type="AMOUNT"),
                        Allocation(participant_id="p3", amount=Decimal("30.00"), allocation_type="AMOUNT"),
                    ),
                ),
                _make_expense(
                    exp_id="2",
                    description="Desayuno",
                    raw_amount="-30.00",
                    date_str="2026-06-02 10:00:00",
                    payer_id="p2",
                    payer_name="Lucía",
                    allocations=(
                        Allocation(participant_id="p1", amount=Decimal("10.00"), allocation_type="AMOUNT"),
                        Allocation(participant_id="p2", amount=Decimal("10.00"), allocation_type="AMOUNT"),
                        Allocation(participant_id="p3", amount=Decimal("10.00"), allocation_type="AMOUNT"),
                    ),
                ),
                _make_expense(
                    exp_id="3",
                    description="Taxi compartido",
                    raw_amount="-20.00",
                    date_str="2026-06-03 23:00:00",
                    payer_id="p1",
                    payer_name="Alex",
                    allocations=(
                        Allocation(participant_id="p1", amount=Decimal("0"), allocation_type="RATIO", share_ratio=1),
                        Allocation(participant_id="p3", amount=Decimal("0"), allocation_type="RATIO", share_ratio=1),
                    ),
                ),
            ),
        )

        report = build_wrapped_report(data, year=2026)
        balances = report.balances
        self.assertTrue(balances.has_allocations)
        self.assertEqual(balances.covered_expense_count, 3)
        self.assertEqual(balances.total_expense_count, 3)

        by_id = {item.id: item for item in balances.participants}
        self.assertEqual(by_id["p1"].paid, Decimal("110.00"))
        self.assertEqual(by_id["p1"].owed, Decimal("50.00"))
        self.assertEqual(by_id["p1"].net_balance, Decimal("60.00"))
        self.assertEqual(by_id["p1"].net_balance_formatted, "+60,00 €")

        self.assertEqual(by_id["p2"].paid, Decimal("30.00"))
        self.assertEqual(by_id["p2"].owed, Decimal("40.00"))
        self.assertEqual(by_id["p2"].net_balance, Decimal("-10.00"))
        self.assertEqual(by_id["p2"].net_balance_formatted, "-10,00 €")

        self.assertEqual(by_id["p3"].paid, Decimal("0.00"))
        self.assertEqual(by_id["p3"].owed, Decimal("50.00"))
        self.assertEqual(by_id["p3"].net_balance, Decimal("-50.00"))
        self.assertEqual(by_id["p3"].net_balance_formatted, "-50,00 €")

        # Net balances must sum to zero exactly.
        self.assertEqual(
            sum((item.net_balance for item in balances.participants), Decimal("0.00")),
            Decimal("0.00"),
        )

        self.assertEqual(
            [(t.from_name, t.to_name, t.amount) for t in balances.settlements],
            [
                ("Marcos", "Alex", Decimal("50.00")),
                ("Lucía", "Alex", Decimal("10.00")),
            ],
        )

        # Expenses without allocations report has_allocations=False cleanly.
        no_alloc_data = TricountData(
            id="t-no-alloc",
            title="Sin Repartos",
            currency="EUR",
            emoji=None,
            participants=participants[:2],
            expenses=(
                _make_expense(exp_id="1", raw_amount="-25.00", date_str="2026-06-01 12:00:00"),
            ),
        )
        no_alloc_report = build_wrapped_report(no_alloc_data, year=2026)
        self.assertFalse(no_alloc_report.balances.has_allocations)
        self.assertEqual(no_alloc_report.balances.participants, ())
        self.assertEqual(no_alloc_report.balances.settlements, ())

    def test_rivalry_top_ids_disambiguate_duplicate_display_names(self) -> None:
        """Verify top_by_count_id and top_by_amount_id distinguish participants sharing a name."""
        participants = (
            Participant(id="p-freq", name="Alex"),
            Participant(id="p-big", name="Alex"),
        )
        expenses = (
            _make_expense(exp_id="1", raw_amount="-5.00", payer_id="p-freq", payer_name="Alex"),
            _make_expense(exp_id="2", raw_amount="-5.00", payer_id="p-freq", payer_name="Alex"),
            _make_expense(exp_id="3", raw_amount="-5.00", payer_id="p-freq", payer_name="Alex"),
            _make_expense(exp_id="4", raw_amount="-200.00", payer_id="p-big", payer_name="Alex"),
        )
        data = TricountData(
            id="t-dup-names",
            title="Dos Alex",
            currency="EUR",
            emoji=None,
            participants=participants,
            expenses=expenses,
        )
        payload = build_wrapped_report(data, year=2026).to_dict()
        self.assertEqual(payload["meta"]["schema_version"], "1.3")
        self.assertEqual(payload["rivalry"]["top_by_count_id"], "p-freq")
        self.assertEqual(payload["rivalry"]["top_by_amount_id"], "p-big")
        self.assertEqual(payload["rivalry"]["top_by_count_name"], "Alex")
        self.assertEqual(payload["rivalry"]["top_by_amount_name"], "Alex")

    def test_first_expense_selection_tie_breaking_and_edge_cases(self) -> None:
        """Verify FirstExpense uses Expense.date, breaks ties deterministically, and handles edge cases."""
        participants = (
            Participant(id="p1", name="Alex"),
            Participant(id="p2", name="Lucía"),
        )
        expenses = (
            # Excluded earlier entries must be ignored
            _make_expense(
                exp_id="0",
                description="Borrado primero",
                raw_amount="-9.00",
                date_str="2026-01-01 08:00:00",
                status="DELETED",
            ),
            _make_expense(
                exp_id="0b",
                description="Reembolso",
                raw_amount="-20.00",
                date_str="2026-01-01 09:00:00",
                transaction_type="BALANCE",
            ),
            # Exact timestamp tie: exp_id "2" must beat "3" deterministically
            _make_expense(
                exp_id="3",
                description="Segundo en empate",
                raw_amount="-15.00",
                date_str="2026-01-04 10:00:00",
                created_str="2026-01-01 00:01:00",
                payer_id="p2",
                payer_name="Lucía",
            ),
            _make_expense(
                exp_id="2",
                description="  Desayuno   inaugural ☕  ",
                raw_amount="-12.40",
                date_str="2026-01-04 10:00:00",
                created_str="2026-12-30 22:00:00",
                payer_id="p1",
                payer_name="Alex",
                category="FOOD_AND_DRINK",
                allocations=(
                    Allocation(
                        participant_id="p1",
                        amount=Decimal("6.20"),
                        allocation_type="RATIO",
                    ),
                    Allocation(
                        participant_id="p2",
                        amount=Decimal("6.20"),
                        allocation_type="RATIO",
                    ),
                ),
            ),
            # Earlier created timestamp, later real date -> must NOT win
            _make_expense(
                exp_id="1",
                description="Más tarde pero creado antes",
                raw_amount="-8.00",
                date_str="2026-02-01 12:00:00",
                created_str="2025-12-31 23:59:59",
                payer_id="p1",
                payer_name="Alex",
            ),
        )
        data = TricountData(
            id="t-first",
            title="Inicio",
            currency="EUR",
            emoji="☕",
            participants=participants,
            expenses=expenses,
        )
        report = build_wrapped_report(data, year=2026)
        self.assertIsNotNone(report.first_expense)
        assert report.first_expense is not None
        first = report.first_expense
        self.assertEqual(first.description, "Desayuno inaugural ☕")
        self.assertEqual(first.amount, Decimal("12.40"))
        self.assertEqual(first.amount_formatted, "12,40 €")
        self.assertEqual(first.date, "2026-01-04")
        self.assertEqual(first.date_formatted, "4 ene 2026")
        self.assertEqual(first.date_long_formatted, "4 de enero de 2026")
        self.assertEqual(first.payer_id, "p1")
        self.assertEqual(first.payer_name, "Alex")
        self.assertEqual(first.participants, ("Alex", "Lucía"))
        self.assertEqual(first.participant_count, 2)
        self.assertEqual(first.category, "Restaurantes y bares")
        self.assertEqual(first.days_into_year, 4)

        # Empty description & missing allocations edge case
        minimal = TricountData(
            id="t-first-min",
            title="Min",
            currency="EUR",
            emoji=None,
            participants=(Participant(id="p1", name="Alex"),),
            expenses=(
                _make_expense(
                    exp_id="9",
                    description="   ",
                    raw_amount="-5.00",
                    date_str="2026-03-01 12:00:00",
                    category="OTHER",
                    allocations=(),
                ),
            ),
        )
        min_report = build_wrapped_report(minimal, year=2026)
        assert min_report.first_expense is not None
        self.assertEqual(min_report.first_expense.description, "Sin descripción")
        self.assertEqual(min_report.first_expense.participants, ())
        self.assertEqual(min_report.first_expense.participant_count, 0)
        self.assertEqual(min_report.first_expense.category, "Otro")
        self.assertEqual(min_report.first_expense.category_key, "otro")

    def test_calendar_report_leap_year_streak_quantiles_and_multi_year(self) -> None:
        """Verify CalendarReport leap years, Monday=0 weekdays, streak flags, degenerate quantiles, and --year all."""
        participants = (Participant(id="p1", name="Alex"),)

        # 1. Leap year 2024 with Feb 29, 3-day streak, variance quantiles, and excluded entries
        leap_expenses = (
            _make_expense(exp_id="1", raw_amount="-10.00", date_str="2024-02-28 10:00:00"),
            _make_expense(exp_id="2", raw_amount="-25.00", date_str="2024-02-29 14:00:00"),
            _make_expense(exp_id="3", raw_amount="-150.00", date_str="2024-03-01 18:00:00"),
            _make_expense(exp_id="4", raw_amount="-5.00", date_str="2024-01-01 09:00:00"),
            _make_expense(
                exp_id="5",
                raw_amount="-999.00",
                date_str="2024-06-15 12:00:00",
                status="DELETED",
            ),
            _make_expense(
                exp_id="6",
                raw_amount="-50.00",
                date_str="2024-06-16 12:00:00",
                transaction_type="BALANCE",
            ),
            _make_expense(
                exp_id="7",
                raw_amount="50.00",
                date_str="2024-06-17 12:00:00",
                transaction_type="INCOME",
            ),
        )
        leap_report = build_wrapped_report(
            TricountData(
                id="t-leap",
                title="Bisiesto",
                currency="EUR",
                emoji=None,
                participants=participants,
                expenses=leap_expenses,
            ),
            year=2024,
        )
        cal = leap_report.calendar
        self.assertIsNotNone(cal)
        assert cal is not None
        self.assertEqual(cal.display_year, 2024)
        self.assertFalse(cal.is_multi_year)
        self.assertEqual(cal.days_in_display_year, 366)
        self.assertEqual(len(cal.months), 12)
        self.assertEqual(cal.months[0].first_weekday, 0)  # 2024-01-01 is Monday
        self.assertEqual(cal.months[1].days_in_month, 29)  # Feb 2024 leap year
        self.assertEqual(cal.months[1].first_weekday, 3)  # 2024-02-01 is Thursday
        self.assertIn("2024-02-29", cal.days)
        self.assertNotIn("2024-06-15", cal.days)
        self.assertNotIn("2024-06-16", cal.days)
        self.assertNotIn("2024-06-17", cal.days)
        self.assertEqual(
            sum((item.total for item in cal.days.values()), Decimal("0.00")),
            leap_report.totals.total_spent,
        )
        self.assertEqual(
            sum(item.count for item in cal.days.values()),
            leap_report.totals.expense_count,
        )
        streak_days = [iso for iso, item in cal.days.items() if item.in_longest_streak]
        self.assertEqual(streak_days, ["2024-02-28", "2024-02-29", "2024-03-01"])
        self.assertEqual(len(streak_days), leap_report.habits.longest_streak.days)
        self.assertEqual(cal.days["2024-03-01"].intensity, 4)
        self.assertIsNotNone(cal.busiest_day)
        assert cal.busiest_day is not None
        self.assertEqual(cal.busiest_day.date, "2024-03-01")

        # 2. Non-leap 2026 + degenerate zero-variance quantile -> intensity == 3
        zero_var_report = build_wrapped_report(
            TricountData(
                id="t-zero-var",
                title="Uniforme",
                currency="EUR",
                emoji=None,
                participants=participants,
                expenses=(
                    _make_expense(exp_id="1", raw_amount="-20.00", date_str="2026-01-01 10:00:00"),
                    _make_expense(exp_id="2", raw_amount="-20.00", date_str="2026-02-01 10:00:00"),
                ),
            ),
            year=2026,
        )
        assert zero_var_report.calendar is not None
        self.assertEqual(zero_var_report.calendar.days_in_display_year, 365)
        self.assertEqual(zero_var_report.calendar.months[0].first_weekday, 3)  # 2026-01-01 Thu
        self.assertEqual(zero_var_report.calendar.months[1].first_weekday, 6)  # 2026-02-01 Sun
        self.assertEqual(zero_var_report.calendar.months[1].days_in_month, 28)
        self.assertEqual(zero_var_report.calendar.days["2026-01-01"].intensity, 3)
        self.assertEqual(zero_var_report.calendar.days["2026-02-01"].intensity, 3)

        # 3. Multi-year --year all picks dominant display_year & preserves all active days
        multi_report = build_wrapped_report(
            TricountData(
                id="t-multi-cal",
                title="Multi",
                currency="EUR",
                emoji=None,
                participants=participants,
                expenses=(
                    _make_expense(exp_id="1", raw_amount="-50.00", date_str="2024-12-31 12:00:00"),
                    _make_expense(exp_id="2", raw_amount="-30.00", date_str="2025-02-02 12:00:00"),
                    _make_expense(exp_id="3", raw_amount="-40.00", date_str="2025-05-05 12:00:00"),
                    _make_expense(exp_id="4", raw_amount="-60.00", date_str="2025-08-08 12:00:00"),
                ),
            ),
            year="all",
        )
        assert multi_report.calendar is not None
        self.assertTrue(multi_report.calendar.is_multi_year)
        self.assertEqual(multi_report.calendar.years, (2024, 2025))
        self.assertEqual(multi_report.calendar.display_year, 2025)
        self.assertEqual(multi_report.calendar.active_days, 4)
        self.assertEqual(multi_report.calendar.display_year_active_days, 3)
        self.assertIn("2024-12-31", multi_report.calendar.days)
        self.assertIn("2025-08-08", multi_report.calendar.days)

    def test_personality_report_axes_archetypes_solo_and_non_eur_fallback(self) -> None:
        """Verify PersonalityReport 4-letter MBTI axes, N=1/2/3 balance, non-EUR fallback, and single expense."""
        # 1. N=2 balanced 50/50, weekend-heavy (Sat), single-month peak (P), high ticket (G) -> EFPG
        couple = (Participant(id="p1", name="Alex"), Participant(id="p2", name="Lucía"))
        efpg_report = build_wrapped_report(
            TricountData(
                id="t-efpg",
                title="Escapada",
                currency="EUR",
                emoji=None,
                participants=couple,
                expenses=(
                    _make_expense(
                        exp_id="1",
                        raw_amount="-120.00",
                        date_str="2026-07-04 14:00:00",  # Saturday
                        payer_id="p1",
                        payer_name="Alex",
                    ),
                    _make_expense(
                        exp_id="2",
                        raw_amount="-120.00",
                        date_str="2026-07-05 14:00:00",  # Sunday
                        payer_id="p2",
                        payer_name="Lucía",
                    ),
                ),
            ),
            year=2026,
        )
        p_efpg = efpg_report.personality
        self.assertIsNotNone(p_efpg)
        assert p_efpg is not None
        self.assertEqual(p_efpg.code, "EFPG")
        self.assertRegex(p_efpg.code, r"^[EC][FD][RP][GM]$")
        self.assertFalse(p_efpg.is_solo)
        self.assertEqual(len(p_efpg.legend), 4)
        self.assertEqual(len(p_efpg.traits), 4)
        self.assertEqual(len(p_efpg.aura_colors), 2)
        for color in p_efpg.aura_colors:
            self.assertRegex(color, r"^#[0-9A-Fa-f]{6}$")
        for trait in p_efpg.traits:
            self.assertIsInstance(trait.score, int)
            self.assertGreaterEqual(trait.score, 0)
            self.assertLessEqual(trait.score, 100)
            self.assertEqual(trait.left_pct + trait.right_pct, 100)

        # 2. N=3 balanced 34/33/33 -> E; skewed 80/10/10 -> C
        trio = (
            Participant(id="p1", name="Alex"),
            Participant(id="p2", name="Lucía"),
            Participant(id="p3", name="Marcos"),
        )
        trio_bal = build_wrapped_report(
            TricountData(
                id="t-trio-bal",
                title="Trío Equilibrado",
                currency="EUR",
                emoji=None,
                participants=trio,
                expenses=(
                    _make_expense(exp_id="1", raw_amount="-34.00", date_str="2026-01-05 10:00:00", payer_id="p1", payer_name="Alex"),
                    _make_expense(exp_id="2", raw_amount="-33.00", date_str="2026-02-02 10:00:00", payer_id="p2", payer_name="Lucía"),
                    _make_expense(exp_id="3", raw_amount="-33.00", date_str="2026-03-02 10:00:00", payer_id="p3", payer_name="Marcos"),
                ),
            ),
            year=2026,
        )
        assert trio_bal.personality is not None
        self.assertTrue(trio_bal.personality.code.startswith("E"))

        trio_skew = build_wrapped_report(
            TricountData(
                id="t-trio-skew",
                title="Trío Capitán",
                currency="EUR",
                emoji=None,
                participants=trio,
                expenses=(
                    _make_expense(exp_id="1", raw_amount="-80.00", date_str="2026-01-05 10:00:00", payer_id="p1", payer_name="Alex"),
                    _make_expense(exp_id="2", raw_amount="-10.00", date_str="2026-02-02 10:00:00", payer_id="p2", payer_name="Lucía"),
                    _make_expense(exp_id="3", raw_amount="-10.00", date_str="2026-03-02 10:00:00", payer_id="p3", payer_name="Marcos"),
                ),
            ),
            year=2026,
        )
        assert trio_skew.personality is not None
        self.assertTrue(trio_skew.personality.code.startswith("C"))

        # 3. N=1 solo single-expense micro ticket on Monday -> CDPM + solo-aware Spanish copy
        solo_report = build_wrapped_report(
            TricountData(
                id="t-solo",
                title="Solo",
                currency="EUR",
                emoji=None,
                participants=(Participant(id="p1", name="Alex"),),
                expenses=(
                    _make_expense(
                        exp_id="1",
                        raw_amount="-4.50",
                        date_str="2026-01-05 09:00:00",  # Monday
                        payer_id="p1",
                        payer_name="Alex",
                    ),
                ),
            ),
            year=2026,
        )
        assert solo_report.personality is not None
        self.assertTrue(solo_report.personality.is_solo)
        self.assertEqual(solo_report.personality.code, "CDPM")
        self.assertNotIn("os repartís", solo_report.personality.description.lower())
        self.assertEqual(solo_report.personality.legend[0].label, "Solitario")

        # 4. Non-EUR currency (JPY) fallback on ticket axis (high-concentration -> G, uniform -> M, single -> 50/G)
        jpy_single = build_wrapped_report(
            TricountData(
                id="t-jpy-1",
                title="Tokio",
                currency="JPY",
                emoji=None,
                participants=(Participant(id="p1", name="Alex"),),
                expenses=(
                    _make_expense(exp_id="1", raw_amount="-1500.00", currency="JPY", date_str="2026-04-06 12:00:00"),
                ),
            ),
            year=2026,
        )
        assert jpy_single.personality is not None
        ticket_trait_single = [t for t in jpy_single.personality.traits if t.key == "ticket"][0]
        self.assertEqual(ticket_trait_single.score, 50)
        self.assertEqual(jpy_single.personality.code[3], "G")

        jpy_uniform = build_wrapped_report(
            TricountData(
                id="t-jpy-u",
                title="Tokio Uniforme",
                currency="JPY",
                emoji=None,
                participants=(Participant(id="p1", name="Alex"),),
                expenses=tuple(
                    _make_expense(
                        exp_id=str(i),
                        raw_amount="-1000.00",
                        currency="JPY",
                        date_str=f"2026-04-0{i} 12:00:00",
                    )
                    for i in range(1, 6)
                ),
            ),
            year=2026,
        )
        assert jpy_uniform.personality is not None
        ticket_trait_uniform = [t for t in jpy_uniform.personality.traits if t.key == "ticket"][0]
        self.assertEqual(ticket_trait_uniform.score, 0)
        self.assertEqual(jpy_uniform.personality.code[3], "M")


class TestMockAndRendererAndCli(unittest.TestCase):
    """Integration tests covering mock data, theme-agnostic HTML rendering, themes, and CLI behavior."""

    def _extract_embedded_report(self, html_text: str) -> dict:
        """Extract and parse the embedded #wrapped-data JSON payload."""
        match = re.search(
            r'<script\s+id=["\']wrapped-data["\']\s+type=["\']application/json["\']>(.*?)</script>',
            html_text,
            re.DOTALL,
        )
        self.assertIsNotNone(match, "Missing embedded #wrapped-data JSON script block")
        assert match is not None
        embedded = json.loads(match.group(1))
        self.assertEqual(embedded["meta"]["schema_version"], REPORT_SCHEMA_VERSION)
        return embedded

    def _strip_embedded_report_json(self, html_text: str) -> str:
        """Remove the embedded #wrapped-data JSON block before scanning HTML/CSS/JS shell."""
        return re.sub(
            r'<script\s+id=["\']wrapped-data["\']\s+type=["\']application/json["\']>.*?</script>',
            "",
            html_text,
            flags=re.DOTALL | re.IGNORECASE,
        )

    def _assert_theme_agnostic_shell(self, html_text: str) -> None:
        """Verify shared theme-agnostic shell contracts and strict offline compliance."""
        self._assert_html_is_strictly_offline(html_text)
        shell_only = self._strip_embedded_report_json(html_text)
        self.assertNotRegex(
            shell_only,
            re.compile(r"<audio\b", re.IGNORECASE),
            msg="Rendered HTML must synthesize audio procedurally without <audio> tags",
        )
        self.assertIn("<style>", html_text)
        self.assertIn("<script>", html_text)
        self.assertIn(
            f'<meta name="generator" content="TricountWrapped v{__version__}" />',
            html_text,
        )
        slide_count = len(re.findall(r'data-slide=["\']\d+["\']', html_text))
        self.assertGreaterEqual(slide_count, 1, "Expected at least one data-slide element")
        for required_hook in (
            'id="stage-backdrop"',
            'id="story-player"',
            'id="progress-bars"',
            'id="chapter-drawer"',
            'id="story-footer"',
            'id="btn-sound"',
            'id="icon-sound-on"',
            'id="icon-sound-off"',
            'id="pause-badge"',
            'id="btn-stage-prev"',
            'id="btn-stage-next"',
            'id="btn-share-png"',
            'id="btn-share-label"',
            'id="desktop-shortcuts-hint"',
            "TricountPlayer",
        ):
            self.assertIn(required_hook, html_text)

    def test_mock_report_and_self_contained_html(self) -> None:
        """Verify mock generation, report building, and theme-agnostic self-contained HTML."""
        mock_data = generate_mock_tricount(year=2026, seed=42)
        self.assertGreaterEqual(len(mock_data.expenses), 140)
        self.assertEqual(len(mock_data.participants), 2)

        report = build_wrapped_report(mock_data, year=2026)
        payload = report.to_dict()
        self.assertEqual(payload["meta"]["schema_version"], "1.3")
        self.assertEqual(payload["meta"]["year"], 2026)
        self.assertEqual(payload["monthly"]["peak_month"]["month"], 8)
        self.assertGreaterEqual(payload["habits"]["longest_streak"]["days"], 6)

        with tempfile.TemporaryDirectory() as tmp_dir:
            out_path = Path(tmp_dir) / "wrapped.html"
            rendered = render_wrapped_html(report, out_path)
            self.assertTrue(rendered.exists())
            html_text = rendered.read_text(encoding="utf-8")

        self._assert_theme_agnostic_shell(html_text)
        embedded_json = self._extract_embedded_report(html_text)
        self.assertEqual(embedded_json["meta"]["title"], payload["meta"]["title"])
        self.assertEqual(embedded_json["totals"]["expense_count"], payload["totals"]["expense_count"])
        self.assertIn("categories", embedded_json)
        self.assertIn("all_by_amount", embedded_json["categories"])
        self.assertIn("all_by_count", embedded_json["categories"])
        self.assertNotIn("Otro", [c["display_label"] for c in embedded_json["categories"]["by_amount"]])

    def test_mock_group_three_participants_and_cli_rendering(self) -> None:
        """Verify 3-participant mock generation, real balances, and CLI --mock-participants 3."""
        with self.assertRaises(ValueError):
            generate_mock_tricount(year=2026, participants_count=0)

        mock_group = generate_mock_tricount(year=2026, seed=42, participants_count=3)
        self.assertEqual([p.name for p in mock_group.participants], ["Alex", "Lucía", "Marcos"])
        # Every expense's allocations must sum to the exact expense amount.
        for exp in mock_group.expenses:
            alloc_sum = sum((a.amount for a in exp.allocations), Decimal("0.00"))
            self.assertEqual(alloc_sum, exp.amount)

        report = build_wrapped_report(mock_group, year=2026)
        self.assertEqual(len(report.meta.participants), 3)
        self.assertEqual(len(report.rivalry.payers), 3)
        self.assertTrue(report.balances.has_allocations)
        self.assertEqual(len(report.balances.participants), 3)
        self.assertEqual(
            sum((b.net_balance for b in report.balances.participants), Decimal("0.00")),
            Decimal("0.00"),
        )
        self.assertGreaterEqual(len(report.balances.settlements), 1)

        with tempfile.TemporaryDirectory() as tmp_dir:
            out_html = Path(tmp_dir) / "group_mock.html"
            proc = subprocess.run(
                [
                    sys.executable,
                    "build_wrapped.py",
                    "--mock",
                    "--mock-participants",
                    "3",
                    "--year",
                    "2026",
                    "--output",
                    str(out_html),
                ],
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            self.assertTrue(out_html.exists())
            html_text = out_html.read_text(encoding="utf-8")

        self._assert_theme_agnostic_shell(html_text)
        embedded = self._extract_embedded_report(html_text)
        self.assertEqual(embedded["meta"]["participants"], ["Alex", "Lucía", "Marcos"])
        self.assertTrue(embedded["balances"]["has_allocations"])
        self.assertEqual(len(embedded["balances"]["participants"]), 3)

    def test_project_version_single_source_and_cli_flag(self) -> None:
        """Verify src.__version__ matches pyproject.toml, uv.lock, and build_wrapped.py --version."""
        with (PROJECT_ROOT / "pyproject.toml").open("rb") as handle:
            pyproject_version = tomllib.load(handle)["project"]["version"]

        with (PROJECT_ROOT / "uv.lock").open("rb") as lock_handle:
            lock_data = tomllib.load(lock_handle)
        locked_versions = [
            pkg["version"]
            for pkg in lock_data.get("package", [])
            if pkg.get("name") == "tricount-wrapped"
        ]
        self.assertEqual(locked_versions, [pyproject_version])

        self.assertRegex(pyproject_version, r"^\d+\.\d+\.\d+$")
        self.assertEqual(__version__, pyproject_version)
        self.assertEqual(get_project_version(), pyproject_version)

        proc = subprocess.run(
            [sys.executable, "build_wrapped.py", "--version"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        self.assertEqual(proc.stdout.strip(), f"tricount-wrapped {pyproject_version}")

    def test_multi_year_all_time_offline_html_rendering(self) -> None:
        """Verify multi-year year='all' renders offline HTML with YYYY-MM buckets."""
        data = TricountData(
            id="t-html-multi",
            title="Viajes Varios Años",
            currency="EUR",
            emoji="🌍",
            participants=(
                Participant(id="p1", name="Alex"),
                Participant(id="p2", name="Lucía"),
            ),
            expenses=(
                _make_expense(
                    exp_id="1",
                    description="Enero 2024",
                    raw_amount="-95.00",
                    date_str="2024-01-12 12:00:00",
                    payer_id="p1",
                    payer_name="Alex",
                ),
                _make_expense(
                    exp_id="2",
                    description="Enero 2025",
                    raw_amount="-240.00",
                    date_str="2025-01-20 15:00:00",
                    payer_id="p2",
                    payer_name="Lucía",
                ),
                _make_expense(
                    exp_id="3",
                    description="Julio 2025",
                    raw_amount="-60.00",
                    date_str="2025-07-04 19:00:00",
                    payer_id="p1",
                    payer_name="Alex",
                ),
            ),
        )
        report = build_wrapped_report(data, year="all")

        with tempfile.TemporaryDirectory() as tmp_dir:
            out_path = Path(tmp_dir) / "multi_year_wrapped.html"
            render_wrapped_html(report, out_path)
            html_text = out_path.read_text(encoding="utf-8")

        self._assert_theme_agnostic_shell(html_text)
        embedded_json = self._extract_embedded_report(html_text)
        self.assertTrue(embedded_json["meta"]["is_all_time"])
        self.assertTrue(embedded_json["monthly"]["is_multi_year"])
        self.assertEqual(len(embedded_json["monthly"]["months"]), 19)
        self.assertEqual(embedded_json["monthly"]["months"][0]["key"], "2024-01")
        self.assertEqual(embedded_json["monthly"]["months"][12]["key"], "2025-01")
        self.assertEqual(embedded_json["monthly"]["peak_month"]["key"], "2025-01")
        self.assertEqual(embedded_json["monthly"]["peak_month"]["label"], "Enero 2025")

    def test_2026_op_art_theme_smoke(self) -> None:
        """Focused smoke test for the bundled 2026-op-art theme (11 slides, data-theme, GSAP, patterns)."""
        report = build_wrapped_report(generate_mock_tricount(year=2026, seed=42), year=2026)
        with tempfile.TemporaryDirectory() as tmp_dir:
            out_path = Path(tmp_dir) / "op_art.html"
            render_wrapped_html(report, out_path, theme="2026-op-art")
            html_text = out_path.read_text(encoding="utf-8")

        self._assert_visual_patterns_contract(html_text)
        self._assert_web_share_and_desktop_polish_contract(html_text)
        self.assertIn('data-theme="2026-op-art"', html_text)
        self.assertEqual(len(re.findall(r'data-slide=["\']\d+["\']', html_text)), 11)
        self.assertEqual(len(re.findall(r"<script>", html_text)), 3)
        self.assertIn("GreenSock", html_text)
        self.assertIn("SplitText", html_text)
        self.assertIn("DrawSVGPlugin", html_text)
        self.assertIn("CustomEase", html_text)
        self.assertIn("toDataURL", html_text)
        self.assertIn(f"v{__version__}", html_text)

    def test_theme_discovery_cli_flags_and_invalid_theme(self) -> None:
        """Verify list_available_themes(), CLI --list-themes, --theme, and invalid theme handling."""
        themes = list_available_themes()
        self.assertGreaterEqual(len(themes), 1)
        by_id = {manifest.id: manifest for manifest in themes}
        self.assertIn(DEFAULT_THEME, by_id)
        self.assertNotIn("2027-chromatic", by_id)
        default_manifest = by_id[DEFAULT_THEME]
        self.assertIsInstance(default_manifest, ThemeManifest)
        self.assertEqual(default_manifest.year, 2026)
        self.assertIn("gsap.min.js", default_manifest.vendor_js)

        with self.assertRaises(ValueError) as ctx:
            load_theme_manifest("nonexistent-theme")
        self.assertIn("2026-op-art", str(ctx.exception))

        with self.assertRaises(ValueError):
            load_theme_manifest("2027-chromatic")

        list_proc = subprocess.run(
            [sys.executable, "build_wrapped.py", "--list-themes"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(list_proc.returncode, 0, msg=list_proc.stderr)
        self.assertIn("2026-op-art", list_proc.stdout)
        self.assertIn("2026", list_proc.stdout)
        self.assertNotIn("2027-chromatic", list_proc.stdout)

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            ok_html = tmp_path / "themed.html"
            ok_proc = subprocess.run(
                [
                    sys.executable,
                    "build_wrapped.py",
                    "--mock",
                    "--theme",
                    "2026-op-art",
                    "--output",
                    str(ok_html),
                ],
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(ok_proc.returncode, 0, msg=ok_proc.stderr)
            self.assertTrue(ok_html.exists())
            ok_text = ok_html.read_text(encoding="utf-8")
            self._assert_theme_agnostic_shell(ok_text)
            self.assertIn('data-theme="2026-op-art"', ok_text)

            bad_html = tmp_path / "invalid_theme.html"
            bad_proc = subprocess.run(
                [
                    sys.executable,
                    "build_wrapped.py",
                    "--mock",
                    "--theme",
                    "does-not-exist",
                    "--output",
                    str(bad_html),
                ],
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertNotEqual(bad_proc.returncode, 0)
            self.assertIn("2026-op-art", bad_proc.stderr)
            self.assertFalse(bad_html.exists())

    def test_custom_three_slide_theme_renders_end_to_end(self) -> None:
        """Verify an arbitrary 3-slide custom theme without vendor JS renders end-to-end."""
        report = build_wrapped_report(generate_mock_tricount(year=2026, seed=42), year=2026)

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_root = Path(tmp_dir)
            custom_templates = tmp_root / "templates"
            custom_templates.mkdir()

            for shared_file in ("shell.html", "shell.css", "player.js"):
                shutil.copy2(DEFAULT_TEMPLATES_DIR / shared_file, custom_templates / shared_file)

            mini_dir = custom_templates / "themes" / "mini-3"
            mini_dir.mkdir(parents=True)
            (mini_dir / "theme.json").write_text(
                json.dumps(
                    {
                        "id": "mini-3",
                        "name": "Mini Three",
                        "year": 2027,
                        "description": "Minimal 3-slide custom theme for contract testing.",
                        "template": "slides.html",
                        "css": "theme.css",
                        "js": "theme.js",
                        "vendor_js": [],
                    }
                ),
                encoding="utf-8",
            )
            (mini_dir / "slides.html").write_text(
                '{% extends "shell.html" %}\n'
                "{% block theme_slides %}\n"
                '<article class="slide" data-slide="0"><h1>Portada</h1></article>\n'
                '<article class="slide" data-slide="1"><h2>Totales</h2></article>\n'
                '<article class="slide" data-slide="2"><h2>Cierre</h2></article>\n'
                "{% endblock %}\n",
                encoding="utf-8",
            )
            (mini_dir / "theme.css").write_text(
                ".mini-3-marker { --footer-bg: #222222; }\n",
                encoding="utf-8",
            )
            (mini_dir / "theme.js").write_text(
                "(function () {\n"
                "  window.TricountPlayer.registerTheme({\n"
                '    id: "mini-3",\n'
                "    slides: [\n"
                '      { id: "cover", num: "01", name: "Portada", light: true },\n'
                '      { id: "totals", num: "02", name: "Totales", light: false },\n'
                '      { id: "summary", num: "03", name: "Cierre", light: true }\n'
                "    ],\n"
                "    mount: function () {}\n"
                "  });\n"
                "})();\n",
                encoding="utf-8",
            )

            discovered = list_available_themes(templates_dir=custom_templates)
            self.assertEqual([item.id for item in discovered], ["mini-3"])

            out_path = tmp_root / "mini_3.html"
            rendered = render_wrapped_html(
                report,
                out_path,
                templates_dir=custom_templates,
                theme="mini-3",
            )
            self.assertTrue(rendered.exists())
            html_text = rendered.read_text(encoding="utf-8")

        self._assert_theme_agnostic_shell(html_text)
        embedded = self._extract_embedded_report(html_text)
        self.assertEqual(embedded["meta"]["year"], 2026)
        self.assertIn('data-theme="mini-3"', html_text)
        self.assertEqual(len(re.findall(r'data-slide=["\']\d+["\']', html_text)), 3)
        self.assertIn(".mini-3-marker", html_text)
        self.assertIn('id: "mini-3"', html_text)
        # Theme declared vendor_js=[] so vendored GSAP UMD bundle must not be inlined.
        self.assertEqual(len(re.findall(r"<script>", html_text)), 2)
        self.assertNotIn("GreenSock", html_text)

    def _assert_procedural_audio_contract(self, html_text: str) -> None:
        """Verify TricountPlayer procedural Web Audio API and mute query-param contracts."""
        self._assert_theme_agnostic_shell(html_text)
        shell_only = self._strip_embedded_report_json(html_text)
        self.assertNotRegex(shell_only, re.compile(r"<audio\b", re.IGNORECASE))

        for audio_hook in (
            "AudioContext",
            "setEnergy",
            "playCue",
            "stopCues",
            "unlock",
            "toggle",
            "setMuted",
            "isSupported",
            "isMuted",
            "isPlaying",
            "audioEnergy",
            "audioCue",
            "location.search",
        ):
            self.assertIn(audio_hook, shell_only)

        self.assertRegex(shell_only, re.compile(r"\bmute\b"))
        self.assertRegex(shell_only, re.compile(r"\bsound\b"))
        self.assertRegex(shell_only, re.compile(r"\baudio\b"))

    def test_procedural_web_audio_and_shell_controls_contract(self) -> None:
        """Verify shared shell controls and procedural Web Audio hooks across bundled and custom themes."""
        report = build_wrapped_report(generate_mock_tricount(year=2026, seed=42), year=2026)

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_root = Path(tmp_dir)

            # 1. Bundled 2026-op-art theme keeps 3 inline <script> tags and full offline audio hooks.
            op_art_path = tmp_root / "op_art_audio.html"
            render_wrapped_html(report, op_art_path, theme="2026-op-art")
            op_art_html = op_art_path.read_text(encoding="utf-8")
            self._assert_procedural_audio_contract(op_art_html)
            self.assertEqual(len(re.findall(r"<script>", op_art_html)), 3)

            # 2. Custom 3-slide theme with vendor_js=[] keeps 2 inline <script> tags with declarative audio metadata.
            custom_templates = tmp_root / "templates"
            custom_templates.mkdir()
            for shared_file in ("shell.html", "shell.css", "player.js"):
                shutil.copy2(DEFAULT_TEMPLATES_DIR / shared_file, custom_templates / shared_file)

            mini_dir = custom_templates / "themes" / "audio-mini-3"
            mini_dir.mkdir(parents=True)
            (mini_dir / "theme.json").write_text(
                json.dumps(
                    {
                        "id": "audio-mini-3",
                        "name": "Audio Mini Three",
                        "year": 2027,
                        "description": "Minimal 3-slide theme testing declarative audioEnergy and audioCue.",
                        "template": "slides.html",
                        "css": "theme.css",
                        "js": "theme.js",
                        "vendor_js": [],
                    }
                ),
                encoding="utf-8",
            )
            (mini_dir / "slides.html").write_text(
                '{% extends "shell.html" %}\n'
                "{% block theme_slides %}\n"
                '<article class="slide" data-slide="0"><h1>Portada</h1></article>\n'
                '<article class="slide" data-slide="1"><h2>Totales</h2></article>\n'
                '<article class="slide" data-slide="2"><h2>Cierre</h2></article>\n'
                "{% endblock %}\n",
                encoding="utf-8",
            )
            (mini_dir / "theme.css").write_text(".audio-mini-marker { color: inherit; }\n", encoding="utf-8")
            (mini_dir / "theme.js").write_text(
                "(function () {\n"
                "  window.TricountPlayer.registerTheme({\n"
                '    id: "audio-mini-3",\n'
                "    slides: [\n"
                '      { id: "cover", num: "01", name: "Portada", light: true, audioEnergy: 1 },\n'
                '      { id: "totals", num: "02", name: "Totales", light: false, audioEnergy: 3, audioCue: "impact" },\n'
                '      { id: "summary", num: "03", name: "Cierre", light: true, audioEnergy: 1, audioCue: "sparkle" }\n'
                "    ],\n"
                "    mount: function () {}\n"
                "  });\n"
                "})();\n",
                encoding="utf-8",
            )

            custom_path = tmp_root / "audio_mini_3.html"
            render_wrapped_html(
                report,
                custom_path,
                templates_dir=custom_templates,
                theme="audio-mini-3",
            )
            custom_html = custom_path.read_text(encoding="utf-8")
            self._assert_procedural_audio_contract(custom_html)
            self.assertEqual(len(re.findall(r"<script>", custom_html)), 2)
            self.assertNotIn("GreenSock", custom_html)

    def _assert_web_share_and_desktop_polish_contract(self, html_text: str) -> None:
        """Verify shared Web Share API, clipboard PNG fallback, ambient backdrop, and desktop shortcuts."""
        self._assert_html_is_strictly_offline(html_text)
        self._assert_theme_agnostic_shell(html_text)
        shell_only = self._strip_embedded_report_json(html_text)

        for share_hook in (
            "shareOrDownloadPng",
            "canShareFiles",
            "canCopyPngToClipboard",
            "navigator.share",
            "navigator.canShare",
            "ClipboardItem",
            "onSharePng",
        ):
            self.assertIn(share_hook, shell_only)

        for desktop_hook in (
            "stage-backdrop",
            "--backdrop-a",
            "--backdrop-b",
            "desktop-shortcuts-hint",
            "Home",
            "End",
        ):
            self.assertIn(desktop_hook, shell_only)

    def test_web_share_and_desktop_polish_contract(self) -> None:
        """Verify Web Share API, clipboard PNG copy, ambient backdrop, and desktop shortcuts across themes."""
        report = build_wrapped_report(generate_mock_tricount(year=2026, seed=42), year=2026)

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_root = Path(tmp_dir)

            # 1. Bundled 2026-op-art theme keeps 3 inline <script> tags and full offline share/desktop hooks.
            op_art_path = tmp_root / "op_art_share.html"
            render_wrapped_html(report, op_art_path, theme="2026-op-art")
            op_art_html = op_art_path.read_text(encoding="utf-8")
            self._assert_web_share_and_desktop_polish_contract(op_art_html)
            self.assertEqual(len(re.findall(r"<script>", op_art_html)), 3)

            # 2. Custom 3-slide theme with vendor_js=[] keeps 2 inline <script> tags with backdrop & onSharePng.
            custom_templates = tmp_root / "templates"
            custom_templates.mkdir()
            for shared_file in ("shell.html", "shell.css", "player.js"):
                shutil.copy2(DEFAULT_TEMPLATES_DIR / shared_file, custom_templates / shared_file)

            mini_dir = custom_templates / "themes" / "share-mini-3"
            mini_dir.mkdir(parents=True)
            (mini_dir / "theme.json").write_text(
                json.dumps(
                    {
                        "id": "share-mini-3",
                        "name": "Share Mini Three",
                        "year": 2027,
                        "description": "Minimal 3-slide theme testing backdrop and onSharePng contracts.",
                        "template": "slides.html",
                        "css": "theme.css",
                        "js": "theme.js",
                        "vendor_js": [],
                    }
                ),
                encoding="utf-8",
            )
            (mini_dir / "slides.html").write_text(
                '{% extends "shell.html" %}\n'
                "{% block theme_slides %}\n"
                '<article class="slide" data-slide="0"><h1>Portada</h1></article>\n'
                '<article class="slide" data-slide="1"><h2>Totales</h2></article>\n'
                '<article class="slide" data-slide="2"><h2>Cierre</h2></article>\n'
                "{% endblock %}\n",
                encoding="utf-8",
            )
            (mini_dir / "theme.css").write_text(".share-mini-marker { color: inherit; }\n", encoding="utf-8")
            (mini_dir / "theme.js").write_text(
                "(function () {\n"
                "  window.TricountPlayer.registerTheme({\n"
                '    id: "share-mini-3",\n'
                "    slides: [\n"
                '      { id: "cover", num: "01", name: "Portada", light: true, backdrop: ["#df3b19", "#d8cbb0"] },\n'
                '      { id: "totals", num: "02", name: "Totales", light: false, backdrop: ["#8585e8", "#2d2a4a"] },\n'
                '      { id: "summary", num: "03", name: "Cierre", light: true, backdrop: ["#c83517", "#3a3126"] }\n'
                "    ],\n"
                "    mount: function () {},\n"
                "    onSharePng: function (ctx) {\n"
                "      return ctx && ctx.helpers && ctx.helpers.shareOrDownloadPng;\n"
                "    }\n"
                "  });\n"
                "})();\n",
                encoding="utf-8",
            )

            custom_path = tmp_root / "share_mini_3.html"
            render_wrapped_html(
                report,
                custom_path,
                templates_dir=custom_templates,
                theme="share-mini-3",
            )
            custom_html = custom_path.read_text(encoding="utf-8")
            self._assert_web_share_and_desktop_polish_contract(custom_html)
            self.assertIn("backdrop:", custom_html)
            self.assertEqual(len(re.findall(r"<script>", custom_html)), 2)
            self.assertNotIn("GreenSock", custom_html)

    def _assert_visual_patterns_contract(self, html_text: str) -> None:
        """Verify shared declarative animation helpers, ctx.patterns APIs, CSS primitives, and schema 1.2 payload."""
        self._assert_html_is_strictly_offline(html_text)
        self._assert_theme_agnostic_shell(html_text)
        embedded = self._extract_embedded_report(html_text)
        self.assertIn("first_expense", embedded)
        self.assertIn("calendar", embedded)
        self.assertIn("personality", embedded)
        self.assertIsNotNone(embedded["first_expense"])
        self.assertIsNotNone(embedded["calendar"])
        self.assertIsNotNone(embedded["personality"])

        shell_only = self._strip_embedded_report_json(html_text)
        for hook in (
            "runDeclarativeAnimations",
            "animateCounts",
            "animateWidths",
            "is-playback-paused",
            "renderMiniCalendars",
            "animateMiniCalendars",
            "typewrite",
            "renderPersonality",
            "animatePersonality",
            "playCueType",
            "tw-cal-grid",
            "tw-type-cursor",
            "tw-persona-shell",
            "tw-aura-orb",
            "tw-trait-fill",
        ):
            self.assertIn(hook, shell_only)

    def test_declarative_helpers_and_visual_patterns_contract(self) -> None:
        """Verify [data-count], [data-w], and ctx.patterns work across GSAP and zero-vendor themes."""
        report = build_wrapped_report(generate_mock_tricount(year=2026, seed=42), year=2026)

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_root = Path(tmp_dir)

            # 1. Bundled 2026-op-art theme keeps 3 inline <script> tags (with GSAP) and exposes patterns contract.
            op_art_path = tmp_root / "op_art_patterns.html"
            render_wrapped_html(report, op_art_path, theme="2026-op-art")
            op_art_html = op_art_path.read_text(encoding="utf-8")
            self._assert_visual_patterns_contract(op_art_html)
            self.assertEqual(len(re.findall(r"<script>", op_art_html)), 3)

            # 2. Synthetic custom 3-slide theme with vendor_js=[] (no GSAP, 2 inline <script> tags)
            custom_templates = tmp_root / "templates"
            custom_templates.mkdir()
            for shared_file in ("shell.html", "shell.css", "player.js"):
                shutil.copy2(DEFAULT_TEMPLATES_DIR / shared_file, custom_templates / shared_file)

            mini_dir = custom_templates / "themes" / "patterns-mini-3"
            mini_dir.mkdir(parents=True)
            (mini_dir / "theme.json").write_text(
                json.dumps(
                    {
                        "id": "patterns-mini-3",
                        "name": "Patterns Mini Three",
                        "year": 2027,
                        "description": "Minimal zero-GSAP theme testing declarative helpers and ctx.patterns.",
                        "template": "slides.html",
                        "css": "theme.css",
                        "js": "theme.js",
                        "vendor_js": [],
                    }
                ),
                encoding="utf-8",
            )
            (mini_dir / "slides.html").write_text(
                '{% extends "shell.html" %}\n'
                "{% block theme_slides %}\n"
                '<article class="slide" data-slide="0">'
                '<span id="m-typed"></span><span id="m-cur"></span>'
                '<strong data-count="42" data-count-suffix="x">0</strong>'
                '<span data-w="75"></span>'
                "</article>\n"
                '<article class="slide" data-slide="1"><div id="m-cal"></div></article>\n'
                '<article class="slide" data-slide="2"><div id="m-persona"></div></article>\n'
                "{% endblock %}\n",
                encoding="utf-8",
            )
            (mini_dir / "theme.css").write_text(".patterns-mini-marker { color: inherit; }\n", encoding="utf-8")
            (mini_dir / "theme.js").write_text(
                "(function () {\n"
                "  window.TricountPlayer.registerTheme({\n"
                '    id: "patterns-mini-3",\n'
                "    slides: [\n"
                '      { id: "first", num: "01", name: "Primero", light: false, onEnter: function (ctx) { ctx.patterns.typewrite(document.getElementById("m-typed"), { text: ctx.firstExpense.description, cursorEl: document.getElementById("m-cur") }); } },\n'
                '      { id: "cal", num: "02", name: "Mapa", light: false, onEnter: function (ctx) { ctx.patterns.animateMiniCalendars(document.getElementById("m-cal")); } },\n'
                '      { id: "persona", num: "03", name: "Tipo", light: false, onEnter: function (ctx) { ctx.patterns.animatePersonality(document.getElementById("m-persona")); } }\n'
                "    ],\n"
                "    mount: function (ctx) {\n"
                '      ctx.patterns.renderMiniCalendars(document.getElementById("m-cal"), ctx.calendar);\n'
                '      ctx.patterns.renderPersonality(document.getElementById("m-persona"), ctx.personality);\n'
                "    }\n"
                "  });\n"
                "})();\n",
                encoding="utf-8",
            )

            custom_path = tmp_root / "patterns_mini_3.html"
            render_wrapped_html(
                report,
                custom_path,
                templates_dir=custom_templates,
                theme="patterns-mini-3",
            )
            custom_html = custom_path.read_text(encoding="utf-8")
            self._assert_visual_patterns_contract(custom_html)
            self.assertIn('data-count="42"', custom_html)
            self.assertIn('data-w="75"', custom_html)
            self.assertEqual(len(re.findall(r"<script>", custom_html)), 2)
            self.assertNotIn("GreenSock", custom_html)

    def test_2026_op_art_theme_variants_and_xss_safety(self) -> None:
        """Smoke, offline, variant (default 2-person, solo, 3-person multi-year), and XSS tests for 2026-op-art."""
        themes = {manifest.id: manifest for manifest in list_available_themes()}
        self.assertIn("2026-op-art", themes)
        self.assertNotIn("2027-chromatic", themes)
        self.assertEqual(DEFAULT_THEME, "2026-op-art")
        self.assertEqual(themes["2026-op-art"].year, 2026)
        self.assertIn("gsap.min.js", themes["2026-op-art"].vendor_js)

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)

            # 1. Default 2-participant mock build
            out_default = tmp_path / "op_art_default.html"
            proc_default = subprocess.run(
                [
                    sys.executable,
                    "build_wrapped.py",
                    "--mock",
                    "--theme",
                    "2026-op-art",
                    "--output",
                    str(out_default),
                ],
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(proc_default.returncode, 0, msg=proc_default.stderr)
            html_default = out_default.read_text(encoding="utf-8")
            self._assert_visual_patterns_contract(html_default)
            self._assert_web_share_and_desktop_polish_contract(html_default)
            self.assertIn('data-theme="2026-op-art"', html_default)
            self.assertGreaterEqual(len(re.findall(r'data-slide=["\']\d+["\']', html_default)), 11)
            self.assertEqual(len(re.findall(r"<script>", html_default)), 3)
            self.assertIn("GreenSock", html_default)
            self.assertIn("toDataURL", html_default)
            self.assertIn(f"v{__version__}", html_default)
            embedded_default = self._extract_embedded_report(html_default)
            self.assertFalse(embedded_default["personality"]["is_solo"])
            self.assertFalse(embedded_default["meta"]["is_all_time"])

            # 2. Solo (--mock-participants 1) & 3-participant all-time (--year all) variants
            for label, extra_args, expected_solo, expected_all_time in (
                ("solo", ["--mock-participants", "1"], True, False),
                ("trio_all", ["--mock-participants", "3", "--year", "all"], False, True),
            ):
                out_var = tmp_path / f"op_art_{label}.html"
                proc_var = subprocess.run(
                    [
                        sys.executable,
                        "build_wrapped.py",
                        "--mock",
                        *extra_args,
                        "--theme",
                        "2026-op-art",
                        "--output",
                        str(out_var),
                    ],
                    cwd=PROJECT_ROOT,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                )
                self.assertEqual(proc_var.returncode, 0, msg=proc_var.stderr)
                html_var = out_var.read_text(encoding="utf-8")
                self._assert_visual_patterns_contract(html_var)
                self._assert_web_share_and_desktop_polish_contract(html_var)
                self.assertIn('data-theme="2026-op-art"', html_var)
                embedded_var = self._extract_embedded_report(html_var)
                self.assertEqual(embedded_var["personality"]["is_solo"], expected_solo)
                self.assertEqual(embedded_var["meta"]["is_all_time"], expected_all_time)

            # 3. XSS script-break safety on first_expense description in 2026-op-art
            xss_data = TricountData(
                id="t-xss-op-art",
                title="OpArt</script>",
                currency="EUR",
                emoji="✨",
                participants=(Participant(id="p1", name="Alex"),),
                expenses=(
                    _make_expense(
                        exp_id="1",
                        description="</script><!--boom--> 🍕",
                        raw_amount="-14.25",
                        date_str="2026-01-02 10:00:00",
                    ),
                ),
            )
            xss_report = build_wrapped_report(xss_data, year=2026)
            out_xss = tmp_path / "op_art_xss.html"
            render_wrapped_html(xss_report, out_xss, theme="2026-op-art")
            html_xss = out_xss.read_text(encoding="utf-8")
            self._assert_visual_patterns_contract(html_xss)
            embedded_xss = self._extract_embedded_report(html_xss)
            self.assertEqual(embedded_xss["first_expense"]["description"], "</script><!--boom--> 🍕")

    def test_renderer_escapes_script_closing_tags(self) -> None:
        """Verify </script> inside expense descriptions cannot break embedded JSON."""
        data = TricountData(
            id="t1",
            title="Test</script>",
            currency="EUR",
            emoji="✨",
            participants=(Participant(id="p1", name="Alex"),),
            expenses=(
                _make_expense(
                    exp_id="1",
                    description="</script><!--boom-->",
                    raw_amount="-12.50",
                    date_str="2026-06-01 12:00:00",
                ),
            ),
        )
        report = build_wrapped_report(data, year=2026)
        with tempfile.TemporaryDirectory() as tmp_dir:
            out_path = Path(tmp_dir) / "escaped.html"
            render_wrapped_html(report, out_path)
            html_text = out_path.read_text(encoding="utf-8")

        self._assert_theme_agnostic_shell(html_text)
        parsed = self._extract_embedded_report(html_text)
        self.assertEqual(parsed["epic_expenses"][0]["description"], "</script><!--boom-->")

    def test_cli_mock_and_empty_year_exit_code(self) -> None:
        """Verify CLI succeeds in --mock mode (with aliases) and fails cleanly on empty years."""
        p1 = _make_membership("u-1", "Alex")
        raw_payload = {
            "Response": [
                {
                    "Registry": {
                        "id": 9,
                        "title": "Demo Pareja",
                        "currency": "EUR",
                        "memberships": [p1],
                        "all_registry_entry": [
                            _make_entry(1, "e-1", "Café", "-3.20", "2026-06-01 10:00:00", p1)
                        ],
                    }
                }
            ]
        }

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            out_html = tmp_path / "mock.html"
            ok_proc = subprocess.run(
                [
                    sys.executable,
                    "build_wrapped.py",
                    "--mock",
                    "--aliases",
                    "aliases.example.json",
                    "--output",
                    str(out_html),
                ],
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(ok_proc.returncode, 0, msg=ok_proc.stderr)
            self.assertTrue(out_html.exists())

            sample_json = tmp_path / "sample.json"
            sample_json.write_text(json.dumps(raw_payload), encoding="utf-8")
            bad_html = tmp_path / "empty.html"
            bad_proc = subprocess.run(
                [
                    sys.executable,
                    "build_wrapped.py",
                    "--input",
                    str(sample_json),
                    "--year",
                    "2020",
                    "--output",
                    str(bad_html),
                ],
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertNotEqual(bad_proc.returncode, 0)
            self.assertIn("2026", bad_proc.stderr)
            self.assertFalse(bad_html.exists())

    def test_cli_tolerant_parsing_warnings_and_exclusion_summary(self) -> None:
        """Verify CLI skips invalid entries with stderr warnings and prints an exclusion summary."""
        p1 = _make_membership("u-1", "Alex")
        raw_payload = {
            "Response": [
                {
                    "Registry": {
                        "id": 15,
                        "title": "Demo Tolerante",
                        "currency": "EUR",
                        "memberships": [p1],
                        "all_registry_entry": [
                            _make_entry(1, "e-1", "Café", "-4.50", "2026-06-01 10:00:00", p1),
                            {
                                "RegistryEntry": {
                                    "id": 2,
                                    "uuid": "e-2",
                                    "description": "SECRETO_SIN_AMOUNT",
                                    "amount": {"currency": "EUR"},
                                    "date": "2026-06-02 10:00:00",
                                    "membership_owned": p1,
                                }
                            },
                            {
                                "RegistryEntry": {
                                    "id": 3,
                                    "uuid": "e-3",
                                    "description": "SECRETO_FECHA_MALA",
                                    "amount": {"value": "-10.00", "currency": "EUR"},
                                    "date": "fecha-invalida",
                                    "membership_owned": p1,
                                }
                            },
                            _make_entry(
                                4,
                                "e-4",
                                "Reembolso positivo normal",
                                "15.00",
                                "2026-06-03 10:00:00",
                                p1,
                                transaction_type="NORMAL",
                            ),
                            _make_entry(
                                5,
                                "e-5",
                                "Liquidación",
                                "-20.00",
                                "2026-06-04 10:00:00",
                                p1,
                                transaction_type="BALANCE",
                            ),
                            _make_entry(
                                6,
                                "e-6",
                                "Gasto 2025",
                                "-12.00",
                                "2025-06-05 10:00:00",
                                p1,
                            ),
                        ],
                    }
                }
            ]
        }

        all_invalid_payload = {
            "Response": [
                {
                    "Registry": {
                        "id": 16,
                        "title": "Todo Inválido",
                        "currency": "EUR",
                        "memberships": [p1],
                        "all_registry_entry": [
                            {
                                "RegistryEntry": {
                                    "id": 10,
                                    "uuid": "e-10",
                                    "description": "SECRETO_UNICO",
                                    "amount": {"currency": "EUR"},
                                    "date": "2026-06-02 10:00:00",
                                    "membership_owned": p1,
                                }
                            },
                            _make_entry(
                                11,
                                "e-11",
                                "Reembolso positivo sin INCOME",
                                "22.00",
                                "2026-06-03 10:00:00",
                                p1,
                                transaction_type="NORMAL",
                            ),
                        ],
                    }
                }
            ]
        }

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            sample_json = tmp_path / "tolerant.json"
            sample_json.write_text(json.dumps(raw_payload), encoding="utf-8")
            out_html = tmp_path / "tolerant.html"

            proc = subprocess.run(
                [
                    sys.executable,
                    "build_wrapped.py",
                    "--input",
                    str(sample_json),
                    "--year",
                    "2026",
                    "--output",
                    str(out_html),
                ],
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            self.assertTrue(out_html.exists())
            self.assertIn("Aviso: entrada #2 (id=2)", proc.stderr)
            self.assertIn("Aviso: entrada #3 (id=3)", proc.stderr)
            self.assertNotIn("SECRETO_", proc.stderr)
            self.assertIn("Resumen de entradas excluidas (5):", proc.stdout)
            self.assertIn("Entradas sin importe (amount.value): 1", proc.stdout)
            self.assertIn("Entradas con fecha inválida (date): 1", proc.stdout)
            self.assertIn("Importe positivo no marcado como INCOME/BALANCE", proc.stdout)
            self.assertIn("Reembolsos / liquidaciones (BALANCE): 1", proc.stdout)
            self.assertIn("Gastos válidos fuera del año seleccionado: 1", proc.stdout)

            empty_json = tmp_path / "all_invalid.json"
            empty_json.write_text(json.dumps(all_invalid_payload), encoding="utf-8")
            empty_html = tmp_path / "empty.html"
            empty_proc = subprocess.run(
                [
                    sys.executable,
                    "build_wrapped.py",
                    "--input",
                    str(empty_json),
                    "--year",
                    "2026",
                    "--output",
                    str(empty_html),
                ],
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertNotEqual(empty_proc.returncode, 0)
            self.assertFalse(empty_html.exists())
            self.assertIn("Aviso: entrada #1 (id=10)", empty_proc.stderr)
            self.assertIn("Resumen de entradas excluidas (2):", empty_proc.stderr)
            self.assertIn("Importe positivo no marcado como INCOME/BALANCE", empty_proc.stderr)
            self.assertNotIn("SECRETO_", empty_proc.stderr)

    def _assert_html_is_strictly_offline(self, html_text: str) -> None:
        """Verify rendered HTML shell contains no external assets, imports, or network calls."""
        # Strip embedded user JSON payload so expense descriptions cannot cause false positives.
        shell = re.sub(
            r'<script\s+id=["\']wrapped-data["\']\s+type=["\']application/json["\']>.*?</script>',
            "",
            html_text,
            flags=re.DOTALL | re.IGNORECASE,
        )

        # Allow standard W3C namespace URIs and vendored GSAP license/warning doc links.
        shell_sanitized = (
            shell.replace("http://www.w3.org/2000/svg", "")
            .replace("http://www.w3.org/1999/xhtml", "")
            .replace("https://gsap.com/standard-license", "")
            .replace("https://gsap.com", "")
        )

        forbidden_patterns = (
            (r'<script[^>]+src=["\'](?:https?:)?//', "external <script src>"),
            (r'<link[^>]+href=["\'](?:https?:)?//', "external <link href>"),
            (
                r'<(?:img|iframe|object|embed|source|video|audio)\b[^>]+(?:src|data)=["\'](?:https?:)?//',
                "external media/embed tag",
            ),
            (r"@import\b", "CSS @import rule"),
            (r'url\(\s*["\']?(?:https?:)?//', "external CSS url(...)"),
            (r"\bfetch\s*\(", "fetch() network call"),
            (r"\bXMLHttpRequest\b", "XMLHttpRequest network call"),
            (r"\bWebSocket\b", "WebSocket network call"),
            (r"\bEventSource\b", "EventSource network call"),
            (r"\bsendBeacon\s*\(", "navigator.sendBeacon() network call"),
            (r"https?://", "unexpected http(s) URL in HTML/CSS/JS shell"),
        )
        for pattern, description in forbidden_patterns:
            self.assertNotRegex(
                shell_sanitized,
                re.compile(pattern, re.IGNORECASE),
                msg=f"Rendered HTML must be 100% offline; found {description}",
            )

    def test_offline_html_guard_rejects_external_resources(self) -> None:
        """Verify the strict offline HTML helper catches external URLs, CSS imports, and XHR/fetch."""
        clean_html = (
            '<!DOCTYPE html><html><head><style>.a{filter:url(#grain);}</style></head>'
            '<body><script id="wrapped-data" type="application/json">{"note":"https://example.com"}</script>'
            '<script>var ns="http://www.w3.org/2000/svg";</script></body></html>'
        )
        self._assert_html_is_strictly_offline(clean_html)

        bad_snippets = [
            '<script src="https://cdn.example.com/lib.js"></script>',
            '<script src="//cdn.example.com/lib.js"></script>',
            '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter">',
            "<style>@import url('https://fonts.googleapis.com/css2?family=Inter');</style>",
            "<style>.bg { background: url(https://cdn.example.com/bg.png); }</style>",
            '<img src="https://example.com/photo.png" alt="">',
            "<script>fetch('/api/data');</script>",
            "<script>new XMLHttpRequest();</script>",
            "<script>navigator.sendBeacon('/ping');</script>",
        ]
        for snippet in bad_snippets:
            with self.subTest(snippet=snippet):
                with self.assertRaises(AssertionError):
                    self._assert_html_is_strictly_offline(f"<html><body>{snippet}</body></html>")


class TestEnglishI18nBackend(unittest.TestCase):
    """Verify bilingual ES/EN backend contracts, parity, formatting, and CLI localization."""

    def test_normalize_lang_and_models_skip_and_participant_fallback(self) -> None:
        """Verify normalize_lang validation and localized models fallbacks."""
        self.assertEqual(DEFAULT_LANG, "es")
        self.assertEqual(SUPPORTED_LANGUAGES, ("es", "en"))
        self.assertEqual(normalize_lang(None), "es")
        self.assertEqual(normalize_lang(" ES "), "es")
        self.assertEqual(normalize_lang("En"), "en")
        for bad in ("", "fr", "pt-BR", 123):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                normalize_lang(bad)  # type: ignore[arg-type]

        self.assertEqual(
            get_skip_reason_description(SKIP_REASON_MISSING_AMOUNT, lang="es"),
            SKIP_REASON_DESCRIPTIONS_ES[SKIP_REASON_MISSING_AMOUNT],
        )
        self.assertEqual(
            get_skip_reason_description(SKIP_REASON_MISSING_AMOUNT, lang="en"),
            "missing amount.value",
        )
        self.assertEqual(
            get_skip_reason_description("unknown_code", lang="en", fallback="custom"),
            "custom",
        )

        # Missing alias.display_name uses localized participant fallback.
        raw_payload = {
            "Response": [
                {
                    "Registry": {
                        "id": 99,
                        "title": "Trip",
                        "currency": "EUR",
                        "memberships": [
                            {"RegistryMembershipNonUser": {"uuid": "m-anon", "alias": {}}},
                        ],
                        "all_registry_entry": [
                            {
                                "RegistryEntry": {
                                    "id": 1,
                                    "uuid": "e-1",
                                    "description": "Coffee",
                                    "amount": {"value": "-4.00", "currency": "EUR"},
                                    "date": "2026-02-01 09:00:00",
                                    "membership_owned": {
                                        "RegistryMembershipNonUser": {"uuid": "m-anon", "alias": {}}
                                    },
                                    "status": "ACTIVE",
                                    "type": "MANUAL",
                                    "type_transaction": "NORMAL",
                                    "category": "FOOD_AND_DRINK",
                                }
                            }
                        ],
                    }
                }
            ]
        }
        parsed_es = parse_tricount_json(raw_payload)
        parsed_en = parse_tricount_json(raw_payload, lang="en")
        self.assertEqual(parsed_es.participants[0].name, "Participante")
        self.assertEqual(parsed_en.participants[0].name, "Participant")
        self.assertEqual(parsed_en.expenses[0].payer_name, "Participant")

    def test_english_currency_and_signed_currency_formatting(self) -> None:
        """Verify Contract #2 currency and signed-currency rules for EN and ES."""
        self.assertEqual(format_currency(Decimal("1234.56"), "EUR", lang="en"), "€1,234.56")
        self.assertEqual(format_currency(Decimal("-12.50"), "EUR", lang="en"), "-€12.50")
        self.assertEqual(format_signed_currency(Decimal("12.50"), "EUR", lang="en"), "+€12.50")
        self.assertEqual(format_signed_currency(Decimal("-12.50"), "EUR", lang="en"), "-€12.50")
        self.assertEqual(format_signed_currency(Decimal("-0.001"), "EUR", lang="en"), "€0.00")
        self.assertEqual(format_currency(Decimal("0.85"), "USD", lang="en"), "$0.85")
        self.assertEqual(format_currency(Decimal("42.00"), "GBP", lang="en"), "£42.00")
        self.assertEqual(format_currency(Decimal("1200.00"), "JPY", lang="en"), "¥1,200.00")
        self.assertEqual(format_currency(Decimal("100.5"), "CHF", lang="en"), "CHF 100.50")
        self.assertEqual(format_currency(Decimal("-12.50"), "CHF", lang="en"), "-CHF 12.50")
        self.assertEqual(format_signed_currency(Decimal("12.50"), "CHF", lang="en"), "+CHF 12.50")
        # ES backward compatibility
        self.assertEqual(format_currency(Decimal("1234.56"), "EUR", lang="es"), "1.234,56 €")
        self.assertEqual(format_signed_currency(Decimal("12.50"), "EUR", lang="es"), "+12,50 €")
        self.assertEqual(format_currency(Decimal("100.5"), "CHF", lang="es"), "100,50 CHF")

    def test_english_dates_ranges_and_weekdays(self) -> None:
        """Verify Contract #7 date, range, and Monday-first weekday labels in EN."""
        self.assertEqual(_format_short_date(date(2026, 1, 4), lang="en"), "Jan 4, 2026")
        self.assertEqual(_format_long_date(date(2026, 1, 4), lang="en"), "January 4, 2026")
        self.assertEqual(
            _format_date_range(date(2026, 8, 10), date(2026, 8, 10), lang="en"),
            "Aug 10, 2026",
        )
        self.assertEqual(
            _format_date_range(date(2026, 8, 10), date(2026, 8, 15), lang="en"),
            "Aug 10–15, 2026",
        )
        self.assertEqual(
            _format_date_range(date(2026, 8, 10), date(2026, 9, 2), lang="en"),
            "Aug 10 – Sep 2, 2026",
        )
        self.assertEqual(
            _format_date_range(date(2025, 12, 28), date(2026, 1, 3), lang="en"),
            "Dec 28, 2025 – Jan 3, 2026",
        )
        # Check ES unchanged
        self.assertEqual(_format_short_date(date(2026, 1, 4), lang="es"), "4 ene 2026")
        self.assertEqual(
            _format_date_range(date(2026, 8, 10), date(2026, 8, 15), lang="es"),
            "10–15 ago 2026",
        )

    def test_english_categories_foodie_archetype_all_other_and_multi_year(self) -> None:
        """Verify 37->21 category parity, EN Foodie detection, all-OTHER fallback, and multi-year months."""
        es_cats = _CATEGORY_LABELS_BY_LANG["es"]
        en_cats = _CATEGORY_LABELS_BY_LANG["en"]
        self.assertEqual(set(es_cats.keys()), set(en_cats.keys()))
        self.assertEqual(len(es_cats), 37)
        self.assertEqual(len(set(es_cats.values())), 21)
        self.assertEqual(len(set(en_cats.values())), 21)

        _, travel_en, _ = resolve_expense_category(
            _make_expense(exp_id="1", category="TRAVEL"),
            lang="en",
        )
        self.assertEqual(travel_en, "Accommodation")

        # Standard food enum classifies as Foodie in EN; non-standard category_custom overrides it.
        p1 = Participant(id="p1", name="Alex")
        foodie_data = TricountData(
            id="t-foodie",
            title="Dinners",
            currency="EUR",
            emoji="🍜",
            participants=(p1,),
            expenses=(
                _make_expense(
                    exp_id="1",
                    description="Ramen night",
                    raw_amount="-20.00",
                    date_str="2026-01-05 20:00:00",  # Monday so weekend rule does not mask fallback
                    category="FOOD_AND_DRINK",
                    category_custom=None,
                ),
            ),
        )
        foodie_en = build_wrapped_report(foodie_data, year=2026, lang="en")
        self.assertEqual(foodie_en.summary.archetype_title, "Foodie Investors")
        self.assertEqual(foodie_en.meta.lang, "en")
        self.assertEqual(
            [h.label for h in foodie_en.summary.highlights],
            ["Total spent", "Peak month", "Top category", "Longest streak"],
        )

        override_data = TricountData(
            id="t-foodie-override",
            title="Overrides",
            currency="EUR",
            emoji="🍜",
            participants=(p1,),
            expenses=(
                _make_expense(
                    exp_id="1",
                    description="Ramen night",
                    raw_amount="-20.00",
                    date_str="2026-01-05 20:00:00",  # Monday so weekend rule does not mask fallback
                    category="FOOD_AND_DRINK",
                    category_custom="Noodle spots",
                ),
            ),
        )
        override_en = build_wrapped_report(override_data, year=2026, lang="en")
        self.assertEqual(override_en.summary.archetype_title, "Plan Partners")

        # All-OTHER fallback in EN
        other_data = TricountData(
            id="t-other-en",
            title="Misc",
            currency="EUR",
            emoji=None,
            participants=(p1,),
            expenses=(
                _make_expense(exp_id="1", description="   ", raw_amount="-10.00", category="OTHER"),
                _make_expense(exp_id="2", description="Thing", raw_amount="-5.00", category="GENERAL"),
            ),
        )
        other_en = build_wrapped_report(other_data, year=2026, lang="en")
        self.assertEqual(other_en.categories.by_amount[0].key, "other")
        self.assertEqual(other_en.categories.by_amount[0].display_label, "Other")
        assert other_en.first_expense is not None
        self.assertEqual(other_en.first_expense.description, "No description")
        self.assertEqual(other_en.first_expense.category_key, "other")
        self.assertEqual(other_en.first_expense.category, "Other")

        # Multi-year monthly EN labels + all-time period label
        multi_data = TricountData(
            id="t-multi-en",
            title="History",
            currency="EUR",
            emoji=None,
            participants=(p1,),
            expenses=(
                _make_expense(exp_id="1", raw_amount="-50.00", date_str="2024-01-10 10:00:00"),
                _make_expense(exp_id="2", raw_amount="-80.00", date_str="2025-08-12 10:00:00"),
            ),
        )
        multi_en = build_wrapped_report(multi_data, year="all", lang="en")
        self.assertEqual(multi_en.meta.period_label, "All time")
        self.assertEqual(multi_en.monthly.months[0].short_label, "Jan 24")
        self.assertEqual(multi_en.monthly.months[0].label, "January 2024")
        self.assertEqual(
            [(wd.short_label, wd.label) for wd in multi_en.habits.weekdays],
            [
                ("Mo", "Monday"),
                ("Tu", "Tuesday"),
                ("We", "Wednesday"),
                ("Th", "Thursday"),
                ("Fr", "Friday"),
                ("Sa", "Saturday"),
                ("Su", "Sunday"),
            ],
        )

    def test_english_rivalry_has_no_bizum_and_personality_labels_are_concise(self) -> None:
        """Verify EN rivalry taglines omit 'Bizum' and personality labels obey Contract #4 bounds."""
        p_a = PayerStat(
            id="p1",
            name="Alex",
            count=5,
            count_pct=Decimal("50.00"),
            total=Decimal("100.00"),
            total_formatted="€100.00",
            total_pct=Decimal("50.00"),
            avg_ticket=Decimal("20.00"),
            avg_ticket_formatted="€20.00",
        )
        p_b = PayerStat(
            id="p2",
            name="Lucy",
            count=5,
            count_pct=Decimal("50.00"),
            total=Decimal("100.00"),
            total_formatted="€100.00",
            total_pct=Decimal("50.00"),
            avg_ticket=Decimal("20.00"),
            avg_ticket_formatted="€20.00",
        )
        p_c = PayerStat(
            id="p3",
            name="Mark",
            count=5,
            count_pct=Decimal("33.33"),
            total=Decimal("100.00"),
            total_formatted="€100.00",
            total_pct=Decimal("33.33"),
            avg_ticket=Decimal("20.00"),
            avg_ticket_formatted="€20.00",
        )
        for payers in ((p_a,), (p_a, p_b), (p_a, p_b, p_c)):
            tagline = _build_rivalry_tagline(payers, payers[0], payers[0], lang="en")
            self.assertNotIn("bizum", tagline.lower())

        # All 16 archetypes exist in EN with matching keys and aura colors.
        es_profiles = _PERSONALITY_ARCHETYPES_BY_LANG["es"]
        en_profiles = _PERSONALITY_ARCHETYPES_BY_LANG["en"]
        self.assertEqual(set(es_profiles.keys()), set(en_profiles.keys()))
        self.assertEqual(len(en_profiles), 16)
        for code, profile in en_profiles.items():
            self.assertEqual(profile["key"], es_profiles[code]["key"])
            self.assertEqual(profile["aura_colors"], es_profiles[code]["aura_colors"])
            self.assertNotIn("you split", profile["solo_description"].lower())

        # Check concise card (<=9) & pole (<=10) lengths for solo and couple reports.
        for count in (1, 2, 3):
            data = generate_mock_tricount(year=2026, seed=42, participants_count=count, lang="en")
            report = build_wrapped_report(data, year=2026, lang="en")
            assert report.personality is not None
            self.assertRegex(report.personality.code, r"^[EC][FD][RP][GM]$")
            for item in report.personality.legend:
                self.assertLessEqual(len(item.label), 9, msg=f"Card label too long: {item.label}")
            for trait in report.personality.traits:
                self.assertLessEqual(len(trait.left_label), 10, msg=f"Pole label too long: {trait.left_label}")
                self.assertLessEqual(len(trait.right_label), 10, msg=f"Pole label too long: {trait.right_label}")

    def test_mock_es_en_exact_numeric_and_personality_parity(self) -> None:
        """Verify ES and EN mock reports with seed=42 have identical Decimal math and personality codes."""
        for count in (1, 2, 3):
            with self.subTest(participants_count=count):
                data_es = generate_mock_tricount(year=2026, seed=42, participants_count=count, lang="es")
                data_en = generate_mock_tricount(year=2026, seed=42, participants_count=count, lang="en")

                self.assertEqual(len(data_es.expenses), len(data_en.expenses))
                self.assertEqual(
                    [p.id for p in data_es.participants],
                    [p.id for p in data_en.participants],
                )
                for exp_en in data_en.expenses:
                    self.assertNotIn("bizum", exp_en.description.lower())

                rep_es = build_wrapped_report(data_es, year=2026, lang="es")
                rep_en = build_wrapped_report(data_en, year=2026, lang="en")

                self.assertEqual(rep_es.totals.total_spent, rep_en.totals.total_spent)
                self.assertEqual(rep_es.totals.expense_count, rep_en.totals.expense_count)
                self.assertEqual(rep_es.totals.average_ticket, rep_en.totals.average_ticket)
                self.assertEqual(rep_es.monthly.peak_month.key, rep_en.monthly.peak_month.key)
                self.assertEqual(rep_es.habits.longest_streak.days, rep_en.habits.longest_streak.days)
                self.assertEqual(
                    rep_es.habits.longest_streak.start_date,
                    rep_en.habits.longest_streak.start_date,
                )
                self.assertEqual(
                    rep_es.habits.longest_streak.end_date,
                    rep_en.habits.longest_streak.end_date,
                )
                assert rep_es.personality is not None and rep_en.personality is not None
                self.assertEqual(rep_es.personality.code, rep_en.personality.code)
                self.assertEqual(
                    [p.total for p in rep_es.rivalry.payers],
                    [p.total for p in rep_en.rivalry.payers],
                )
                self.assertEqual(
                    [p.id for p in rep_es.rivalry.payers],
                    [p.id for p in rep_en.rivalry.payers],
                )
                self.assertEqual(
                    [b.net_balance for b in rep_es.balances.participants],
                    [b.net_balance for b in rep_en.balances.participants],
                )
                self.assertNotIn("bizum", json.dumps(rep_en.to_dict()).lower())

    def test_theme_manifest_description_i18n_and_renderer_context(self) -> None:
        """Verify ThemeManifest supports legacy string, description_i18n, and dict descriptions."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            themes_dir = root / "themes"

            # 1. Legacy string + description_i18n
            t1 = themes_dir / "legacy-plus-i18n"
            t1.mkdir(parents=True)
            (t1 / "slides.html").write_text(
                "{{ lang }}|{{ t.paused_badge }}|{{ zero_currency }}|{{ shell_i18n_json | safe }}",
                encoding="utf-8",
            )
            (t1 / "theme.json").write_text(
                json.dumps(
                    {
                        "id": "legacy-plus-i18n",
                        "name": "Dual Theme",
                        "description": "Texto ES",
                        "description_i18n": {"es": "Texto ES", "en": "English text"},
                        "template": "slides.html",
                        "css": None,
                        "js": None,
                    }
                ),
                encoding="utf-8",
            )
            m1 = load_theme_manifest("legacy-plus-i18n", templates_dir=root)
            self.assertEqual(m1.description, "Texto ES")
            self.assertEqual(m1.get_description("es"), "Texto ES")
            self.assertEqual(m1.get_description("en"), "English text")

            # 2. Dict description
            t2 = themes_dir / "dict-desc"
            t2.mkdir(parents=True)
            (t2 / "slides.html").write_text("ok", encoding="utf-8")
            (t2 / "theme.json").write_text(
                json.dumps(
                    {
                        "id": "dict-desc",
                        "name": "Dict Theme",
                        "description": {"es": "Desc ES", "en": "Desc EN"},
                        "template": "slides.html",
                        "css": None,
                        "js": None,
                    }
                ),
                encoding="utf-8",
            )
            m2 = load_theme_manifest("dict-desc", templates_dir=root)
            self.assertEqual(m2.description, "Desc ES")
            self.assertEqual(m2.get_description("en"), "Desc EN")

            # 3. Renderer injects lang, t, shell_i18n_json, zero_currency (XSS-safe)
            (root / "i18n.json").write_text(
                json.dumps(
                    {
                        "es": {"paused_badge": "EN PAUSA"},
                        "en": {"paused_badge": "PAUSED </script>"},
                    }
                ),
                encoding="utf-8",
            )
            report_en = build_wrapped_report(
                generate_mock_tricount(year=2026, seed=42, lang="en"),
                year=2026,
                lang="en",
            )
            out_path = root / "out.html"
            render_wrapped_html(
                report_en,
                out_path,
                templates_dir=root,
                theme="legacy-plus-i18n",
            )
            rendered = out_path.read_text(encoding="utf-8")
            self.assertTrue(rendered.startswith("en|PAUSED &lt;/script&gt;|€0.00|"))
            self.assertIn("<\\/script>", rendered)

            # 4. Invalid non-string value in description_i18n fails cleanly
            t_bad = themes_dir / "bad-i18n"
            t_bad.mkdir(parents=True)
            (t_bad / "slides.html").write_text("ok", encoding="utf-8")
            (t_bad / "theme.json").write_text(
                json.dumps(
                    {
                        "id": "bad-i18n",
                        "name": "Bad",
                        "description": "ok",
                        "description_i18n": {"en": 42},
                        "template": "slides.html",
                        "css": None,
                        "js": None,
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_theme_manifest("bad-i18n", templates_dir=root)

    def test_cli_lang_en_help_list_themes_warnings_and_exclusions(self) -> None:
        """Verify build_wrapped.py --lang en localizes help, theme listing, warnings, exclusions, and summary."""
        help_proc = subprocess.run(
            [sys.executable, "build_wrapped.py", "--lang", "en", "--help"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(help_proc.returncode, 0)
        self.assertIn("Build a self-contained Tricount Wrapped HTML story", help_proc.stdout)
        self.assertIn("Language for the Wrapped report and CLI output", help_proc.stdout)

        list_es = subprocess.run(
            [sys.executable, "build_wrapped.py", "--list-themes", "--lang", "es"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(list_es.returncode, 0)
        self.assertIn("Temas disponibles:", list_es.stdout)
        self.assertIn("[por defecto]", list_es.stdout)

        list_en = subprocess.run(
            [sys.executable, "build_wrapped.py", "--list-themes", "--lang", "en"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(list_en.returncode, 0)
        self.assertIn("Available themes:", list_en.stdout)
        self.assertIn("[default]", list_en.stdout)

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            p1 = _make_membership("p1", "Alex")
            missing_amount_entry = _make_entry(
                2,
                "u2",
                "Broken",
                "-1.00",
                "2026-03-02 18:00:00",
                p1,
            )
            del missing_amount_entry["RegistryEntry"]["amount"]
            raw_payload = {
                "Response": [
                    {
                        "Registry": {
                            "id": 77,
                            "title": "London Flat",
                            "currency": "EUR",
                            "memberships": [p1],
                            "all_registry_entry": [
                                _make_entry(1, "u1", "Pub", "-15.00", "2026-03-01 18:00:00", p1),
                                missing_amount_entry,
                                _make_entry(
                                    3,
                                    "u3",
                                    "Settlement",
                                    "-10.00",
                                    "2026-03-03 18:00:00",
                                    p1,
                                    transaction_type="BALANCE",
                                ),
                            ],
                        }
                    }
                ]
            }
            sample_json = tmp_path / "en_sample.json"
            sample_json.write_text(json.dumps(raw_payload), encoding="utf-8")
            out_html = tmp_path / "en_out.html"
            proc = subprocess.run(
                [
                    sys.executable,
                    "build_wrapped.py",
                    "--input",
                    str(sample_json),
                    "--year",
                    "2026",
                    "--lang",
                    "en",
                    "--output",
                    str(out_html),
                ],
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            self.assertIn("Warning: entry #2 (id=2) skipped while parsing (missing amount.value).", proc.stderr)
            self.assertIn("Wrapped report created:", proc.stdout)
            self.assertIn("Total: €15.00", proc.stdout)
            self.assertIn("Excluded entries summary (2):", proc.stdout)
            self.assertIn("Entries missing amount (amount.value): 1", proc.stdout)
            self.assertIn("Reimbursements / settlements (BALANCE): 1", proc.stdout)


if __name__ == "__main__":
    unittest.main()
