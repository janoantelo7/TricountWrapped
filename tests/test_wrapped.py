"""Comprehensive unit and integration tests for Tricount Couple Wrapped."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import tomllib
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from src import __version__, get_project_version
from src.analytics import (
    EmptyPeriodError,
    apply_aliases,
    build_wrapped_report,
    format_currency,
    is_valid_expense,
    load_aliases,
    normalize_description,
    resolve_expense_category,
)
from src.mock_data import generate_mock_tricount
from src.models import (
    Allocation,
    Expense,
    Participant,
    TricountData,
    load_tricount_json,
    parse_tricount_json,
)
from src.renderer import render_wrapped_html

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
        allocations=(),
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

        # Total: 0.10 + 0.20 + 3.50 + 4.50 + 65.00 + 320.00 + 240.00 + 54.00 + 70.00 + 100.00 = 857.30
        self.assertEqual(payload["totals"]["expense_count"], 10)
        self.assertAlmostEqual(payload["totals"]["total_spent"], 857.30, places=2)
        self.assertEqual(payload["totals"]["total_spent_formatted"], "857,30 €")

        # Rivalry: Alex paid 6 times (162.30 EUR), Lucía paid 4 times (695.00 EUR)
        self.assertEqual(payload["rivalry"]["top_by_count_name"], "Alex")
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

        # Categories: top 5 by amount and top 5 by frequency, excluding generic OTHER
        by_amount = payload["categories"]["by_amount"]
        by_frequency = payload["categories"]["by_frequency"]
        self.assertEqual(len(by_amount), 5)
        self.assertEqual(len(by_frequency), 5)
        self.assertNotIn("Otro", [c["display_label"] for c in by_amount])
        self.assertNotIn("Otro", [c["display_label"] for c in by_frequency])
        self.assertEqual(by_amount[0]["display_label"], "Alojamiento")
        self.assertEqual(by_amount[0]["total"], 560.0)
        # Percentage uses full period total_spent (857.30), including the 100 EUR OTHER entry.
        self.assertAlmostEqual(by_amount[0]["total_pct"], 65.32, places=2)
        self.assertIn("Comestibles", [c["display_label"] for c in by_amount])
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
                category_custom="  comestibles ",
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
        self.assertEqual(by_amount[0]["display_label"], "Comestibles")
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


class TestMockAndRendererAndCli(unittest.TestCase):
    """Integration tests covering mock data, HTML rendering, and CLI behavior."""

    def test_mock_report_and_self_contained_html(self) -> None:
        """Verify mock generation, report building, and self-contained HTML rendering."""
        mock_data = generate_mock_tricount(year=2026, seed=42)
        self.assertGreaterEqual(len(mock_data.expenses), 140)
        self.assertEqual(len(mock_data.participants), 2)

        report = build_wrapped_report(mock_data, year=2026)
        payload = report.to_dict()
        self.assertEqual(payload["meta"]["year"], 2026)
        self.assertEqual(payload["monthly"]["peak_month"]["month"], 8)
        self.assertGreaterEqual(payload["habits"]["longest_streak"]["days"], 6)

        with tempfile.TemporaryDirectory() as tmp_dir:
            out_path = Path(tmp_dir) / "wrapped.html"
            rendered = render_wrapped_html(report, out_path)
            self.assertTrue(rendered.exists())
            html_text = rendered.read_text(encoding="utf-8")

        # Self-contained checks: no external CDN script or stylesheet tags.
        self.assertNotRegex(html_text, r'<script[^>]+src=["\']https?://')
        self.assertNotRegex(html_text, r'<link[^>]+href=["\']https?://')
        self.assertIn("<style>", html_text)
        self.assertIn("<script>", html_text)

        match = re.search(
            r'<script\s+id=["\']wrapped-data["\']\s+type=["\']application/json["\']>(.*?)</script>',
            html_text,
            re.DOTALL,
        )
        self.assertIsNotNone(match, "Missing embedded #wrapped-data JSON script block")
        embedded_json = json.loads(match.group(1))
        self.assertEqual(embedded_json["meta"]["title"], payload["meta"]["title"])
        self.assertEqual(embedded_json["totals"]["expense_count"], payload["totals"]["expense_count"])
        self.assertIn("categories", embedded_json)
        self.assertNotIn("Otro", [c["display_label"] for c in embedded_json["categories"]["by_amount"]])

        # Verify 8 slides, Slide 6 default active POR VECES tab (first), and Canvas PNG export logic.
        self.assertEqual(len(re.findall(r'data-slide=["\']\d+["\']', html_text)), 8)
        self.assertRegex(
            html_text,
            r'id="s6-tab-freq"[^>]*aria-selected="true"',
        )
        self.assertLess(
            html_text.index('id="s6-tab-freq"'),
            html_text.index('id="s6-tab-amount"'),
        )
        self.assertIn("toDataURL", html_text)
        self.assertIn(
            f'<meta name="generator" content="TricountWrapped v{__version__}" />',
            html_text,
        )
        self.assertIn(f'<span id="s8-version">v{__version__}</span>', html_text)

    def test_project_version_single_source_and_cli_flag(self) -> None:
        """Verify src.__version__ matches pyproject.toml and build_wrapped.py --version works."""
        with (PROJECT_ROOT / "pyproject.toml").open("rb") as handle:
            pyproject_version = tomllib.load(handle)["project"]["version"]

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

        match = re.search(
            r'<script\s+id=["\']wrapped-data["\']\s+type=["\']application/json["\']>(.*?)</script>',
            html_text,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        parsed = json.loads(match.group(1))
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


if __name__ == "__main__":
    unittest.main()
