"""Requirement-driven bilingual (ES + EN) E2E test suite for TricountWrapped (Tiers 1-4)."""

from __future__ import annotations

import html as html_lib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from src.analytics import (
    _CATEGORY_LABELS_BY_LANG,
    _MONTH_LABELS_BY_LANG,
    _PERSONALITY_ARCHETYPES_BY_LANG,
    _WEEKDAY_LABELS_BY_LANG,
    EXCLUSION_REASON_LABELS_BY_LANG,
    REPORT_SCHEMA_VERSION,
    EmptyPeriodError,
    PayerStat,
    _compute_fun_comparison,
    _format_date_range,
    _format_long_date,
    _format_short_date,
    build_wrapped_report,
    format_currency,
    format_signed_currency,
    resolve_expense_category,
)
from src.i18n import (
    DEFAULT_LANG,
    SKIP_REASON_DESCRIPTIONS_BY_LANG,
    SUPPORTED_LANGUAGES,
    normalize_lang,
)
from src.mock_data import generate_mock_tricount
from src.models import (
    Allocation,
    Expense,
    Participant,
    TricountData,
    parse_tricount_json,
)
from src.renderer import (
    _DEFAULT_SHELL_I18N,
    DEFAULT_TEMPLATES_DIR,
    load_theme_manifest,
    render_wrapped_html,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BUILD_SCRIPT = PROJECT_ROOT / "build_wrapped.py"
FETCH_SCRIPT = PROJECT_ROOT / "src" / "fetch_tricount.py"
I18N_JSON_PATH = DEFAULT_TEMPLATES_DIR / "i18n.json"
PLAYER_JS_PATH = DEFAULT_TEMPLATES_DIR / "player.js"
THEME_MANIFEST_PATH = DEFAULT_TEMPLATES_DIR / "themes" / "2026-op-art" / "theme.json"

_SPANISH_LEAK_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"\bparticipante(?:s)?\b", "Participante"),
    (r"\bbizum\b", "Bizum"),
    (r"\bportada\b", "Portada"),
    (r"\bgastos\b", "Gastos"),
    (r"\bmes récord\b", "Mes récord"),
    (r"\bcategoría top\b", "Categoría top"),
    (r"\bguardar ticket\b", "Guardar ticket"),
    (r"\ben pausa\b", "EN PAUSA"),
    (r"\bíndice\b", "ÍNDICE"),
    (r"\blisto\b", "LISTO"),
    (r"\bimprimiendo\b", "IMPRIMIENDO"),
    (r"\boficial\b", "OFICIAL"),
    (r"«", "«"),
    (r"»", "»"),
    (r"0,00\s*€", "0,00 €"),
    (r"\bvuestr[oa]s?\b", "vuestro/vuestra"),
    (r"\btuy[oa]s?\b", "tuyo/tuya"),
    (r"\bnuestr[oa]s?\b", "nuestro/nuestra"),
    (r"\benero\b", "enero"),
    (r"\bagosto\b", "agosto"),
    (r"\bdiciembre\b", "diciembre"),
    (r"\bmiércoles\b", "miércoles"),
    (r"\bsábado\b", "sábado"),
    (r"\bdomingo\b", "domingo"),
    (r"\bcafés\b", "cafés"),
    (r"\balojamiento\b", "alojamiento"),
    (r"\bsupermercado\b", "supermercado"),
    (r"\brestaurantes\b", "restaurantes"),
)

_FORBIDDEN_OFFLINE_PATTERNS: tuple[tuple[str, str], ...] = (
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

_ALL_16_PERSONALITY_CODES: tuple[str, ...] = tuple(
    f"{b}{w}{c}{t}"
    for b in ("E", "C")
    for w in ("F", "D")
    for c in ("R", "P")
    for t in ("G", "M")
)


def _make_membership(
    uuid: str,
    display_name: str | None,
    numeric_id: int = 1,
    *,
    wrapper: str = "RegistryMembershipNonUser",
) -> dict[str, Any]:
    """Build a synthetic bunq/Tricount membership payload."""
    alias: dict[str, Any] = {}
    if display_name is not None:
        alias["display_name"] = display_name
    inner = {
        "id": numeric_id,
        "uuid": uuid,
        "status": "ACTIVE",
        "alias": alias,
    }
    return {wrapper: inner} if wrapper else inner


def _make_raw_entry(
    entry_id: int,
    uuid: str,
    description: str,
    amount_value: str | None,
    date_str: str | None,
    payer_membership: dict[str, Any],
    *,
    currency: str = "EUR",
    created_str: str | None = "2026-12-31 23:59:59.000000",
    status: str = "ACTIVE",
    entry_type: str = "MANUAL",
    transaction_type: str = "NORMAL",
    category: str = "OTHER",
    category_custom: str | None = None,
    allocations: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build a synthetic raw RegistryEntry JSON wrapper."""
    entry: dict[str, Any] = {
        "id": entry_id,
        "uuid": uuid,
        "description": description,
        "date": date_str,
        "membership_owned": payer_membership,
        "status": status,
        "type": entry_type,
        "type_transaction": transaction_type,
        "category": category,
        "category_custom": category_custom,
        "allocations": allocations or [],
    }
    if amount_value is not None:
        entry["amount"] = {"value": amount_value, "currency": currency}
    if created_str is not None:
        entry["created"] = created_str
    return {"RegistryEntry": entry}


def _wrap_registry(
    *,
    title: str,
    currency: str,
    memberships: list[dict[str, Any]],
    entries: list[Any],
    registry_id: int = 101,
    emoji: str | None = "✨",
) -> dict[str, Any]:
    """Wrap memberships and registry entries in the bunq API Response envelope."""
    return {
        "Response": [
            {
                "Registry": {
                    "id": registry_id,
                    "title": title,
                    "currency": currency,
                    "emoji": emoji,
                    "memberships": memberships,
                    "all_registry_entry": entries,
                }
            }
        ]
    }


def _make_expense(
    *,
    exp_id: str,
    description: str = "Sample expense",
    raw_amount: str = "-25.00",
    date_str: str = "2026-06-15 12:00:00",
    created_str: str | None = "2026-12-20 12:00:00",
    payer_id: str = "p1",
    payer_name: str = "Alex",
    status: str = "ACTIVE",
    entry_type: str = "MANUAL",
    transaction_type: str = "NORMAL",
    category: str = "FOOD_AND_DRINK",
    category_custom: str | None = None,
    currency: str = "EUR",
    allocations: tuple[Allocation, ...] = (),
) -> Expense:
    """Create a domain Expense object for analytics tests."""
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


def _first_weekday_in_month(year: int, month: int, target_weekday: int) -> date:
    """Return the first date in (year, month) matching ISO weekday (0=Mon..6=Sun)."""
    candidate = date(year, month, 1)
    offset = (target_weekday - candidate.weekday()) % 7
    return candidate + timedelta(days=offset)


def _build_dataset_for_personality_code(
    code: str,
    *,
    solo: bool = False,
    year: int = 2026,
) -> TricountData:
    """Construct a real TricountData payload targeting the given 4-letter personality code."""
    balance_letter, weekend_letter, consistency_letter, ticket_letter = code
    if solo and balance_letter != "C":
        raise ValueError("Solo personality datasets always have balance letter 'C'.")

    target_weekday = 5 if weekend_letter == "F" else 1  # Saturday vs Tuesday
    amount_str = "-100.00" if ticket_letter == "G" else "-10.00"
    months = list(range(1, 13)) if consistency_letter == "R" else [8]

    p1 = Participant(id="p1", name="Alex")
    participants = (p1,) if solo else (p1, Participant(id="p2", name="Lucy"))

    expenses: list[Expense] = []
    seq = 1
    for month in months:
        base_day = _first_weekday_in_month(year, month, target_weekday)
        if balance_letter == "E":
            # Two equal-value entries per month on the same weekday for an exact 50/50 split.
            for payer_id, payer_name, hour in (("p1", "Alex", 10), ("p2", "Lucy", 18)):
                expenses.append(
                    _make_expense(
                        exp_id=str(seq),
                        description=f"Entry {seq}",
                        raw_amount=amount_str,
                        date_str=f"{base_day.isoformat()} {hour:02d}:00:00",
                        payer_id=payer_id,
                        payer_name=payer_name,
                    )
                )
                seq += 1
        else:
            expenses.append(
                _make_expense(
                    exp_id=str(seq),
                    description=f"Entry {seq}",
                    raw_amount=amount_str,
                    date_str=f"{base_day.isoformat()} 12:00:00",
                    payer_id="p1",
                    payer_name="Alex",
                )
            )
            seq += 1

    return TricountData(
        id=f"persona-{code}-{'solo' if solo else 'group'}",
        title="Personality Test",
        currency="EUR",
        emoji="🧪",
        participants=participants,
        expenses=tuple(expenses),
    )


def _extract_script_by_id(html_text: str, script_id: str) -> str:
    """Extract raw contents of a <script id='...' type='application/json'> block."""
    pattern = re.compile(
        rf'<script\s+id=["\']{re.escape(script_id)}["\']\s+type=["\']application/json["\']>(.*?)</script>',
        re.DOTALL | re.IGNORECASE,
    )
    match = pattern.search(html_text)
    if match is None:
        raise AssertionError(f"Missing JSON script island '#{script_id}'.")
    return match.group(1)


class _VisibleHtmlExtractor(HTMLParser):
    """Collect visible text nodes and user-facing attributes outside <script>/<style>."""

    _SKIP_TAGS = frozenset({"script", "style"})
    _USER_ATTRS = frozenset({"aria-label", "aria-roledescription", "title", "alt", "placeholder"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self._skip_depth = 0
        self._prompt_mark_depth = 0
        self.text_chunks: list[str] = []
        self.attr_chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_lower = tag.lower()
        if tag_lower in self._SKIP_TAGS:
            self._skip_depth += 1
        attr_map = dict(attrs)
        if tag_lower == "span" and "first-prompt-mark" in (attr_map.get("class") or "").split():
            self._prompt_mark_depth += 1
        elif self._skip_depth == 0:
            for key, value in attrs:
                if key.lower() in self._USER_ATTRS and value:
                    self.attr_chunks.append(html_lib.unescape(value))

    def handle_endtag(self, tag: str) -> None:
        tag_lower = tag.lower()
        if tag_lower in self._SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
        if tag_lower == "span" and self._prompt_mark_depth > 0:
            self._prompt_mark_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0 and self._prompt_mark_depth == 0:
            stripped = data.strip()
            if stripped:
                self.text_chunks.append(stripped)

    def handle_entityref(self, name: str) -> None:
        if self._skip_depth == 0 and self._prompt_mark_depth == 0:
            self.text_chunks.append(html_lib.unescape(f"&{name};"))

    def handle_charref(self, name: str) -> None:
        if self._skip_depth == 0 and self._prompt_mark_depth == 0:
            self.text_chunks.append(html_lib.unescape(f"&#{name};"))


def _extract_js_object_literal(source: str, var_name: str) -> str:
    """Extract a balanced object literal assigned to ``var <var_name> = { ... };``."""
    match = re.search(rf"\bvar\s+{re.escape(var_name)}\s*=\s*\{{", source)
    if match is None:
        raise AssertionError(f"Could not locate 'var {var_name} = {{' in inline JS.")
    start = source.index("{", match.start())
    depth = 0
    in_string: str | None = None
    escaped = False
    for idx in range(start, len(source)):
        ch = source[idx]
        if in_string is not None:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == in_string:
                in_string = None
            continue
        if ch in ('"', "'"):
            in_string = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return source[start : idx + 1]
    raise AssertionError(f"Unbalanced object literal for '{var_name}'.")


def _extract_theme_en_copy_via_node(html_text: str) -> dict[str, Any] | None:
    """Parse COPY.en and SHORT_WEEKDAYS.en from the rendered HTML's inline theme script."""
    node_bin = shutil.which("node")
    if not node_bin:
        return None
    inline_scripts = re.findall(
        r"<script(?![^>]*\btype=[\"']application/json[\"'])[^>]*>(.*?)</script>",
        html_text,
        flags=re.DOTALL | re.IGNORECASE,
    )
    theme_script = next((s for s in inline_scripts if "var COPY =" in s), None)
    if theme_script is None:
        return None
    copy_literal = _extract_js_object_literal(theme_script, "COPY")
    weekdays_literal = _extract_js_object_literal(theme_script, "SHORT_WEEKDAYS")
    probe = (
        "const vm = require('vm');"
        f"const out = vm.runInNewContext('({{copy: (' + {json.dumps(copy_literal)} + ').en, "
        f"weekdays: (' + {json.dumps(weekdays_literal)} + ').en}})');"
        "process.stdout.write(JSON.stringify(out));"
    )
    proc = subprocess.run(
        [node_bin, "-e", probe],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(proc.stdout)


def _iter_json_strings(obj: Any, path: str = "$") -> list[tuple[str, str]]:
    """Yield (json_path, string_value) pairs recursively for every string in JSON data."""
    out: list[tuple[str, str]] = []
    if isinstance(obj, str):
        out.append((path, obj))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            out.extend(_iter_json_strings(item, f"{path}[{idx}]"))
    elif isinstance(obj, dict):
        for key, value in obj.items():
            out.extend(_iter_json_strings(value, f"{path}.{key}"))
    return out


class _BilingualArtifactAssertionsMixin(unittest.TestCase):
    """Shared strict validators for rendered EN and ES HTML artifacts."""

    def _assert_offline_html(self, html_text: str) -> None:
        """Verify rendered HTML contains zero external CDN assets or network APIs."""
        shell = re.sub(
            r'<script\s+id=["\'](?:wrapped-data|wrapped-i18n)["\']\s+type=["\']application/json["\']>.*?</script>',
            "",
            html_text,
            flags=re.DOTALL | re.IGNORECASE,
        )
        sanitized = (
            shell.replace("http://www.w3.org/2000/svg", "")
            .replace("http://www.w3.org/1999/xhtml", "")
            .replace("https://gsap.com/standard-license", "")
            .replace("https://gsap.com", "")
        )
        for pattern, description in _FORBIDDEN_OFFLINE_PATTERNS:
            self.assertNotRegex(
                sanitized,
                re.compile(pattern, re.IGNORECASE),
                msg=f"Rendered HTML must be strictly offline; found {description}.",
            )

    def _assert_no_spanish_leaks(self, text: str, *, context: str) -> None:
        """Assert text contains none of the tracked Spanish words, currency, or guillemets."""
        for pattern, label in _SPANISH_LEAK_PATTERNS:
            match = re.search(pattern, text, flags=re.IGNORECASE)
            self.assertIsNone(
                match,
                msg=f"Spanish leak ({label!r}) found in {context}: {match.group(0) if match else ''!r} | snippet={text[:180]!r}",
            )

    def _audit_en_html(
        self,
        html_path: Path,
        *,
        forbid_euro: bool = False,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Audit an EN HTML artifact for contracts, offline safety, and zero Spanish leakage."""
        html_text = html_path.read_text(encoding="utf-8")
        self.assertRegex(html_text, re.compile(r'<html\b[^>]*\blang=["\']en["\']', re.IGNORECASE))

        # JSON islands must be valid pure JSON matching schema v1.3 and templates/i18n.json["en"].
        wrapped_data = json.loads(_extract_script_by_id(html_text, "wrapped-data"))
        self.assertEqual(wrapped_data["meta"]["schema_version"], "1.3")
        self.assertEqual(wrapped_data["meta"]["lang"], "en")
        self.assertRegex(wrapped_data["meta"]["generated_at"], r"^\d{4}-\d{2}-\d{2}$")

        expected_i18n_en = json.loads(I18N_JSON_PATH.read_text(encoding="utf-8"))["en"]
        embedded_i18n = json.loads(_extract_script_by_id(html_text, "wrapped-i18n"))
        self.assertEqual(embedded_i18n, expected_i18n_en)

        # Slide count & backward-compatible player helper contract.
        slide_indices = re.findall(r'\bdata-slide=["\'](\d+)["\']', html_text)
        self.assertGreaterEqual(len(slide_indices), 11)
        self.assertIn("formatSpanishNumber", html_text)
        self.assertIn("TricountPlayer", html_text)

        self._assert_offline_html(html_text)

        # Surface 1: Static rendered HTML/SVG/ARIA/title outside <script>/<style>.
        extractor = _VisibleHtmlExtractor()
        extractor.feed(html_text)
        static_text = " ".join(extractor.text_chunks)
        static_attrs = " ".join(extractor.attr_chunks)
        self._assert_no_spanish_leaks(static_text, context=f"{html_path.name} static HTML/SVG text")
        self._assert_no_spanish_leaks(static_attrs, context=f"{html_path.name} HTML ARIA/title attrs")

        # Surface 2: All #wrapped-data string values.
        for json_path, value in _iter_json_strings(wrapped_data):
            self._assert_no_spanish_leaks(value, context=f"{html_path.name} #wrapped-data {json_path}")

        # Surface 3: All #wrapped-i18n string values.
        for json_path, value in _iter_json_strings(embedded_i18n):
            self._assert_no_spanish_leaks(value, context=f"{html_path.name} #wrapped-i18n {json_path}")

        # Surface 4: Active EN JS dictionary (COPY.en & SHORT_WEEKDAYS.en) if Node is available.
        js_en = _extract_theme_en_copy_via_node(html_text)
        if js_en is not None:
            for json_path, value in _iter_json_strings(js_en):
                self._assert_no_spanish_leaks(value, context=f"{html_path.name} JS EN copy {json_path}")

        if forbid_euro:
            self.assertNotIn("euro", static_text.lower(), msg=f"'euro' leaked in {html_path.name} static HTML")
            self.assertNotIn("€", static_text, msg=f"'€' leaked in {html_path.name} static HTML")
            self.assertNotIn("euro", static_attrs.lower(), msg=f"'euro' leaked in {html_path.name} attrs")
            self.assertNotIn("€", static_attrs, msg=f"'€' leaked in {html_path.name} attrs")
            for json_path, value in _iter_json_strings(wrapped_data):
                self.assertNotIn("euro", value.lower(), msg=f"'euro' leaked at #wrapped-data {json_path}")
                self.assertNotIn("€", value, msg=f"'€' leaked at #wrapped-data {json_path}")
            for json_path, value in _iter_json_strings(embedded_i18n):
                self.assertNotIn("euro", value.lower(), msg=f"'euro' leaked at #wrapped-i18n {json_path}")
                self.assertNotIn("€", value, msg=f"'€' leaked at #wrapped-i18n {json_path}")
            if js_en is not None:
                for json_path, value in _iter_json_strings(js_en):
                    self.assertNotIn("euro", value.lower(), msg=f"'euro' leaked in JS EN copy {json_path}")
                    self.assertNotIn("€", value, msg=f"'€' leaked in JS EN copy {json_path}")

        return wrapped_data, embedded_i18n

    def _audit_es_html(self, html_path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
        """Audit default ES HTML artifact to ensure Spanish copy and formatting stay intact."""
        html_text = html_path.read_text(encoding="utf-8")
        self.assertRegex(html_text, re.compile(r'<html\b[^>]*\blang=["\']es["\']', re.IGNORECASE))

        wrapped_data = json.loads(_extract_script_by_id(html_text, "wrapped-data"))
        self.assertEqual(wrapped_data["meta"]["schema_version"], "1.3")
        self.assertEqual(wrapped_data["meta"]["lang"], "es")

        expected_i18n_es = json.loads(I18N_JSON_PATH.read_text(encoding="utf-8"))["es"]
        embedded_i18n = json.loads(_extract_script_by_id(html_text, "wrapped-i18n"))
        self.assertEqual(embedded_i18n, expected_i18n_es)

        slide_indices = re.findall(r'\bdata-slide=["\'](\d+)["\']', html_text)
        self.assertGreaterEqual(len(slide_indices), 11)
        self.assertIn("formatSpanishNumber", html_text)
        self.assertIn("EN PAUSA", html_text)
        self.assertIn("ÍNDICE", html_text)
        self.assertIn("Guardar ticket PNG", html_text)
        self.assertIn("0,00 €", html_text)

        self._assert_offline_html(html_text)
        return wrapped_data, embedded_i18n


class TestTier1FeatureCoverage(unittest.TestCase):
    """Tier 1: Core bilingual feature coverage across i18n, CLIs, and analytics."""

    def test_templates_i18n_json_schema_and_exact_key_parity(self) -> None:
        """Verify templates/i18n.json matches _DEFAULT_SHELL_I18N keys and month_short length 12."""
        raw = json.loads(I18N_JSON_PATH.read_text(encoding="utf-8"))
        self.assertEqual(set(raw.keys()), {"es", "en"})
        es_keys = set(raw["es"].keys())
        en_keys = set(raw["en"].keys())
        self.assertEqual(es_keys, en_keys)
        self.assertEqual(es_keys, set(_DEFAULT_SHELL_I18N["es"].keys()))
        self.assertEqual(en_keys, set(_DEFAULT_SHELL_I18N["en"].keys()))

        for locale in ("es", "en"):
            entries = raw[locale]
            self.assertIsInstance(entries["month_short"], list)
            self.assertEqual(len(entries["month_short"]), 12)
            self.assertTrue(all(isinstance(m, str) and m.strip() for m in entries["month_short"]))
            for key, value in entries.items():
                if key == "month_short":
                    continue
                self.assertIsInstance(value, str, msg=f"{locale}.{key} must be a string")
                self.assertTrue(value, msg=f"{locale}.{key} must not be empty")

        self.assertEqual(
            raw["en"]["month_short"],
            ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        )

    def test_src_i18n_constants_and_normalize_lang_defaults(self) -> None:
        """Verify src.i18n exports, defaults, and skip-reason dictionary key parity."""
        self.assertEqual(SUPPORTED_LANGUAGES, ("es", "en"))
        self.assertEqual(DEFAULT_LANG, "es")
        self.assertEqual(REPORT_SCHEMA_VERSION, "1.3")
        self.assertEqual(normalize_lang(None), "es")
        self.assertEqual(normalize_lang("es"), "es")
        self.assertEqual(normalize_lang("en"), "en")
        self.assertEqual(
            set(SKIP_REASON_DESCRIPTIONS_BY_LANG["es"].keys()),
            set(SKIP_REASON_DESCRIPTIONS_BY_LANG["en"].keys()),
        )
        self.assertEqual(
            set(EXCLUSION_REASON_LABELS_BY_LANG["es"].keys()),
            set(EXCLUSION_REASON_LABELS_BY_LANG["en"].keys()),
        )

    def test_build_wrapped_cli_lang_help_list_themes_and_mock_build(self) -> None:
        """Verify build_wrapped.py localizes --help, --list-themes (with EN theme description), and builds."""
        theme_manifest = json.loads(THEME_MANIFEST_PATH.read_text(encoding="utf-8"))
        expected_en_desc = theme_manifest["description_i18n"]["en"]
        expected_es_desc = theme_manifest["description_i18n"]["es"]

        help_es = subprocess.run(
            [sys.executable, str(BUILD_SCRIPT), "--help"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(help_es.returncode, 0)
        self.assertIn("Genera una historia HTML autocontenida", help_es.stdout)

        help_en = subprocess.run(
            [sys.executable, str(BUILD_SCRIPT), "--lang", "en", "--help"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(help_en.returncode, 0)
        self.assertIn("Build a self-contained Tricount Wrapped HTML story", help_en.stdout)

        list_es = subprocess.run(
            [sys.executable, str(BUILD_SCRIPT), "--list-themes"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(list_es.returncode, 0)
        self.assertIn("Temas disponibles:", list_es.stdout)
        self.assertIn("[por defecto]", list_es.stdout)
        self.assertIn(expected_es_desc, list_es.stdout)

        list_en = subprocess.run(
            [sys.executable, str(BUILD_SCRIPT), "--list-themes", "--lang", "en"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(list_en.returncode, 0)
        self.assertIn("Available themes:", list_en.stdout)
        self.assertIn("[default]", list_en.stdout)
        self.assertIn(expected_en_desc, list_en.stdout)

        with tempfile.TemporaryDirectory() as tmp_dir:
            out_es = Path(tmp_dir) / "es.html"
            out_en = Path(tmp_dir) / "en.html"
            run_es = subprocess.run(
                [sys.executable, str(BUILD_SCRIPT), "--mock", "--year", "2026", "--output", str(out_es)],
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(run_es.returncode, 0, msg=run_es.stderr)
            self.assertIn("Informe Wrapped creado:", run_es.stdout)
            self.assertIn("Gastos: 150", run_es.stdout)

            run_en = subprocess.run(
                [
                    sys.executable,
                    str(BUILD_SCRIPT),
                    "--mock",
                    "--year",
                    "2026",
                    "--lang",
                    "en",
                    "--output",
                    str(out_en),
                ],
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(run_en.returncode, 0, msg=run_en.stderr)
            self.assertIn("Wrapped report created:", run_en.stdout)
            self.assertIn("Expenses: 150", run_en.stdout)

    def test_fetch_tricount_cli_lang_help_standalone_and_missing_file_error(self) -> None:
        """Verify direct standalone execution of src/fetch_tricount.py supports --lang es|en."""
        help_es = subprocess.run(
            [sys.executable, str(FETCH_SCRIPT), "--help"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(help_es.returncode, 0, msg=help_es.stderr)
        self.assertIn("Descarga el JSON crudo de un Tricount público", help_es.stdout)

        help_en = subprocess.run(
            [sys.executable, str(FETCH_SCRIPT), "--lang", "en", "--help"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(help_en.returncode, 0, msg=help_en.stderr)
        self.assertIn("Download raw JSON from a public Tricount", help_en.stdout)

        with tempfile.TemporaryDirectory() as tmp_dir:
            missing_path = Path(tmp_dir) / "does_not_exist.json"
            miss_es = subprocess.run(
                [
                    sys.executable,
                    str(FETCH_SCRIPT),
                    "--inspect-only",
                    "--output",
                    str(missing_path),
                    "--lang",
                    "es",
                ],
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertNotEqual(miss_es.returncode, 0)
            self.assertIn("no existe el archivo", miss_es.stderr)

            miss_en = subprocess.run(
                [
                    sys.executable,
                    str(FETCH_SCRIPT),
                    "--inspect-only",
                    "--output",
                    str(missing_path),
                    "--lang",
                    "en",
                ],
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertNotEqual(miss_en.returncode, 0)
            self.assertIn("does not exist to inspect", miss_en.stderr)

    def test_analytics_bilingual_formatters_labels_and_editorial_branches(self) -> None:
        """Verify Contract #2/#7 formatters, calendars, categories, fun comparisons, rivalry, and summaries."""
        # Currency & signed currency (ES vs EN)
        self.assertEqual(format_currency(Decimal("1234.56"), "EUR", lang="es"), "1.234,56 €")
        self.assertEqual(format_currency(Decimal("1234.56"), "EUR", lang="en"), "€1,234.56")
        self.assertEqual(format_signed_currency(Decimal("12.50"), "USD", lang="en"), "+$12.50")
        self.assertEqual(format_signed_currency(Decimal("-12.50"), "USD", lang="en"), "-$12.50")
        self.assertEqual(format_signed_currency(Decimal("12.50"), "EUR", lang="es"), "+12,50 €")

        # Date & range formatting (Contract #7)
        self.assertEqual(_format_short_date(date(2026, 1, 4), lang="es"), "4 ene 2026")
        self.assertEqual(_format_short_date(date(2026, 1, 4), lang="en"), "Jan 4, 2026")
        self.assertEqual(_format_long_date(date(2026, 1, 4), lang="es"), "4 de enero de 2026")
        self.assertEqual(_format_long_date(date(2026, 1, 4), lang="en"), "January 4, 2026")
        self.assertEqual(
            _format_date_range(date(2026, 8, 10), date(2026, 8, 15), lang="es"),
            "10–15 ago 2026",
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

        # Months (12), weekdays (7 Monday-first), categories (37->21), personality archetypes (16).
        self.assertEqual(len(_MONTH_LABELS_BY_LANG["es"]), 12)
        self.assertEqual(len(_MONTH_LABELS_BY_LANG["en"]), 12)
        self.assertEqual(
            [_WEEKDAY_LABELS_BY_LANG["en"][i] for i in range(7)],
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
        self.assertEqual(
            set(_CATEGORY_LABELS_BY_LANG["es"].keys()),
            set(_CATEGORY_LABELS_BY_LANG["en"].keys()),
        )
        self.assertEqual(len(set(_CATEGORY_LABELS_BY_LANG["es"].values())), 21)
        self.assertEqual(len(set(_CATEGORY_LABELS_BY_LANG["en"].values())), 21)
        self.assertEqual(set(_PERSONALITY_ARCHETYPES_BY_LANG["en"].keys()), set(_ALL_16_PERSONALITY_CODES))

        # Fun comparison price tiers (<3, 3..6.99, >=7)
        self.assertEqual(_compute_fun_comparison(Decimal("1.00"), lang="es").label, "chicles de menta")
        self.assertEqual(_compute_fun_comparison(Decimal("1.00"), lang="en").label, "mint gums")
        self.assertEqual(_compute_fun_comparison(Decimal("4.50"), lang="es").label, "cafés solos")
        self.assertEqual(_compute_fun_comparison(Decimal("4.50"), lang="en").label, "espressos")
        self.assertEqual(_compute_fun_comparison(Decimal("35.00"), lang="es").label, "cafés de especialidad")
        self.assertEqual(_compute_fun_comparison(Decimal("35.00"), lang="en").label, "specialty coffees")

        # Rivalry taglines: solo, carried group, 2-way tie, 3-way tie, sweep, split leaders.
        def _stat(pid: str, name: str, count: int, pct: str, total: str) -> PayerStat:
            return PayerStat(
                id=pid,
                name=name,
                count=count,
                count_pct=Decimal(pct),
                total=Decimal(total),
                total_formatted=format_currency(Decimal(total), "EUR", lang="en"),
                total_pct=Decimal(pct),
                avg_ticket=Decimal("10.00"),
                avg_ticket_formatted="€10.00",
            )

        from src.analytics import _build_rivalry_tagline

        p_a = _stat("p1", "Alex", 5, "50.00", "50.00")
        p_b = _stat("p2", "Lucy", 5, "50.00", "50.00")
        p_t1 = _stat("p1", "Alex", 5, "33.34", "33.34")
        p_t2 = _stat("p2", "Lucy", 5, "33.33", "33.33")
        p_t3 = _stat("p3", "Mark", 5, "33.33", "33.33")
        p_zero = _stat("p4", "Emma", 0, "0.00", "0.00")
        p_sweep = _stat("p5", "Alex", 8, "80.00", "80.00")
        p_minor = _stat("p6", "Lucy", 2, "20.00", "20.00")
        p_freq = _stat("p7", "Lucy", 7, "70.00", "30.00")
        p_big = _stat("p8", "Alex", 3, "30.00", "70.00")

        en_taglines = [
            _build_rivalry_tagline((p_a,), p_a, p_a, lang="en"),
            _build_rivalry_tagline((p_a, p_zero), p_a, p_a, lang="en"),
            _build_rivalry_tagline((p_a, p_b), p_a, p_b, lang="en"),
            _build_rivalry_tagline((p_t1, p_t2, p_t3), p_t1, p_t1, lang="en"),
            _build_rivalry_tagline((p_sweep, p_minor), p_sweep, p_sweep, lang="en"),
            _build_rivalry_tagline((p_big, p_freq), p_freq, p_big, lang="en"),
        ]
        for tagline in en_taglines:
            self.assertNotIn("bizum", tagline.lower())
        self.assertIn("covered every receipt", en_taglines[0])
        self.assertIn("carried the whole group", en_taglines[1])
        self.assertIn("Textbook dead heat", en_taglines[2])
        self.assertIn("Photo finish among all 3", en_taglines[3])
        self.assertIn("sweeps the scoreboard", en_taglines[4])
        self.assertIn("taps the card all day", en_taglines[5])

        es_tie_3 = _build_rivalry_tagline((p_t1, p_t2, p_t3), p_t1, p_t1, lang="es")
        self.assertIn("Empate técnico entre los 3", es_tie_3)

        # Summary archetypes & highlights (50/50 duo & receipt collectors & weekend bon vivants).
        p1, p2 = Participant(id="p1", name="Alex"), Participant(id="p2", name="Lucy")
        duo_tie = TricountData(
            id="t-duo",
            title="Duo",
            currency="EUR",
            emoji="✨",
            participants=(p1, p2),
            expenses=(
                _make_expense(exp_id="1", raw_amount="-50.00", payer_id="p1", payer_name="Alex"),
                _make_expense(exp_id="2", raw_amount="-50.00", payer_id="p2", payer_name="Lucy"),
            ),
        )
        duo_en = build_wrapped_report(duo_tie, year=2026, lang="en")
        self.assertEqual(duo_en.summary.archetype_title, "Textbook 50/50 Duo")
        self.assertEqual(
            [h.label for h in duo_en.summary.highlights],
            ["Total spent", "Peak month", "Top category", "Longest streak"],
        )

        # 120 non-weekend low-ticket single-payer expenses trigger Receipt Collectors.
        collector_expenses = tuple(
            _make_expense(
                exp_id=str(i),
                raw_amount="-5.00",
                date_str=f"{_first_weekday_in_month(2026, (i % 12) + 1, 1).isoformat()} 10:00:00",
                payer_id="p1",
                payer_name="Alex",
                category="OTHER",
            )
            for i in range(1, 121)
        )
        collector_data = TricountData(
            id="t-collector",
            title="Logs",
            currency="EUR",
            emoji=None,
            participants=(p1,),
            expenses=collector_expenses,
        )
        self.assertEqual(
            build_wrapped_report(collector_data, year=2026, lang="en").summary.archetype_title,
            "Receipt Collectors",
        )
        self.assertEqual(
            build_wrapped_report(collector_data, year=2026, lang="es").summary.archetype_title,
            "Coleccionistas de Tickets",
        )

        # Weekend + high ticket solo triggers Weekend Bon Vivants (and proper ES/EN weekday plurals).
        for exp_date, expected_es, expected_en in (
            ("2026-06-05 20:00:00", "Los viernes mandan en el calendario:", "Fridays rule the calendar:"),
            ("2026-06-06 20:00:00", "Los sábados mandan en el calendario:", "Saturdays rule the calendar:"),
            ("2026-06-07 20:00:00", "Los domingos mandan en el calendario:", "Sundays rule the calendar:"),
        ):
            with self.subTest(exp_date=exp_date):
                weekend_data = TricountData(
                    id="t-weekend",
                    title="Weekend",
                    currency="EUR",
                    emoji=None,
                    participants=(p1,),
                    expenses=(
                        _make_expense(
                            exp_id="1",
                            raw_amount="-95.00",
                            date_str=exp_date,
                            category="TRAVEL",
                        ),
                    ),
                )
                report_en = build_wrapped_report(weekend_data, year=2026, lang="en")
                report_es = build_wrapped_report(weekend_data, year=2026, lang="es")
                self.assertEqual(report_en.summary.archetype_title, "Weekend Bon Vivants")
                self.assertEqual(report_es.summary.archetype_title, "Los Disfrutones del Finde")
                self.assertTrue(report_en.summary.archetype_subtitle.startswith(expected_en))
                self.assertTrue(report_es.summary.archetype_subtitle.startswith(expected_es))


class TestTier2BoundaryAndCornerCases(unittest.TestCase):
    """Tier 2: Boundary values, invalid inputs, fallbacks, XSS safety, and label length bounds."""

    def test_invalid_lang_cli_and_normalize_lang_case_whitespace(self) -> None:
        """Verify invalid locales fail cleanly in CLI and normalize_lang, while whitespace/case normalize."""
        self.assertEqual(normalize_lang(" EN "), "en")
        self.assertEqual(normalize_lang("Es"), "es")
        for bad in ("de", "fr", "", "   ", "en-US", 42):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                normalize_lang(bad)  # type: ignore[arg-type]

        for script in (BUILD_SCRIPT, FETCH_SCRIPT):
            with self.subTest(script=script.name):
                proc = subprocess.run(
                    [sys.executable, str(script), "--lang", "fr"],
                    cwd=PROJECT_ROOT,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                )
                self.assertNotEqual(proc.returncode, 0)
                self.assertIn("invalid choice", proc.stderr)

        # Ensure --lang=en equals syntax works in both CLIs.
        proc_eq = subprocess.run(
            [sys.executable, str(BUILD_SCRIPT), "--lang=en", "--help"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(proc_eq.returncode, 0)
        self.assertIn("Build a self-contained Tricount Wrapped HTML story", proc_eq.stdout)

    def test_currency_formatting_bva_and_unknown_iso_fallback(self) -> None:
        """Verify zero-clamp, negative sign placement, millions, major symbols, and unknown ISO codes."""
        cases = [
            # (amount, currency, expected_es, expected_en, signed_es, signed_en)
            ("0.00", "EUR", "0,00 €", "€0.00", "0,00 €", "€0.00"),
            ("-0.001", "EUR", "0,00 €", "€0.00", "0,00 €", "€0.00"),
            ("-0.004", "USD", "0,00 $", "$0.00", "0,00 $", "$0.00"),
            ("0.004", "GBP", "0,00 £", "£0.00", "0,00 £", "£0.00"),
            ("-12.50", "EUR", "-12,50 €", "-€12.50", "-12,50 €", "-€12.50"),
            ("12.50", "EUR", "12,50 €", "€12.50", "+12,50 €", "+€12.50"),
            ("9999999.99", "EUR", "9.999.999,99 €", "€9,999,999.99", "+9.999.999,99 €", "+€9,999,999.99"),
            ("-12345678.90", "USD", "-12.345.678,90 $", "-$12,345,678.90", "-12.345.678,90 $", "-$12,345,678.90"),
            ("42.00", "GBP", "42,00 £", "£42.00", "+42,00 £", "+£42.00"),
            ("12500.00", "JPY", "12.500,00 ¥", "¥12,500.00", "+12.500,00 ¥", "+¥12,500.00"),
            ("100.50", "CHF", "100,50 CHF", "CHF 100.50", "+100,50 CHF", "+CHF 100.50"),
            ("-12.50", "CHF", "-12,50 CHF", "-CHF 12.50", "-12,50 CHF", "-CHF 12.50"),
            ("1500.25", "CAD", "1.500,25 CAD", "CAD 1,500.25", "+1.500,25 CAD", "+CAD 1,500.25"),
            ("250.00", "ZZZ", "250,00 ZZZ", "ZZZ 250.00", "+250,00 ZZZ", "+ZZZ 250.00"),
            ("10.00", "", "10,00 €", "€10.00", "+10,00 €", "+€10.00"),
        ]
        for raw_amt, currency, exp_es, exp_en, exp_sig_es, exp_sig_en in cases:
            with self.subTest(amount=raw_amt, currency=currency):
                amount = Decimal(raw_amt)
                self.assertEqual(format_currency(amount, currency, lang="es"), exp_es)
                self.assertEqual(format_currency(amount, currency, lang="en"), exp_en)
                self.assertEqual(format_signed_currency(amount, currency, lang="es"), exp_sig_es)
                self.assertEqual(format_signed_currency(amount, currency, lang="en"), exp_sig_en)
                self.assertNotIn("-€0.00", exp_en)
                self.assertNotIn("-0,00 €", exp_es)

    def test_participant_count_bva_solo_couple_group_and_ten(self) -> None:
        """Verify n=1, 2, 3, 10 mock datasets and balanced 10-person summary copy."""
        for count in (1, 2, 3, 10):
            with self.subTest(participants_count=count):
                data_es = generate_mock_tricount(year=2026, seed=42, participants_count=count, lang="es")
                data_en = generate_mock_tricount(year=2026, seed=42, participants_count=count, lang="en")
                rep_es = build_wrapped_report(data_es, year=2026, lang="es")
                rep_en = build_wrapped_report(data_en, year=2026, lang="en")

                self.assertEqual(len(rep_es.meta.participants), count)
                self.assertEqual(len(rep_en.meta.participants), count)
                self.assertEqual(len(rep_en.rivalry.payers), count)
                assert rep_en.personality is not None
                self.assertEqual(rep_en.personality.is_solo, count == 1)

                if count == 10:
                    self.assertEqual(rep_es.meta.participants[8], "Participante 9")
                    self.assertEqual(rep_es.meta.participants[9], "Participante 10")
                    self.assertEqual(rep_en.meta.participants[8], "Participant 9")
                    self.assertEqual(rep_en.meta.participants[9], "Participant 10")

        # 10-way balanced split uses concise "across all 10" / "entre los 10" copy.
        ten_participants = tuple(Participant(id=f"p{i}", name=f"P{i}") for i in range(1, 11))
        ten_expenses = tuple(
            _make_expense(
                exp_id=str(i),
                raw_amount="-10.00",
                date_str=f"2026-05-{i:02d} 12:00:00",
                payer_id=f"p{i}",
                payer_name=f"P{i}",
            )
            for i in range(1, 11)
        )
        ten_data = TricountData(
            id="t-10-bal",
            title="Ten Friends",
            currency="EUR",
            emoji=None,
            participants=ten_participants,
            expenses=ten_expenses,
        )
        rep10_en = build_wrapped_report(ten_data, year=2026, lang="en")
        rep10_es = build_wrapped_report(ten_data, year=2026, lang="es")
        self.assertEqual(rep10_en.summary.archetype_title, "Textbook Even Split")
        self.assertIn("across all 10", rep10_en.summary.archetype_subtitle)
        self.assertEqual(rep10_es.summary.archetype_title, "Reparto Equilibrado de Manual")
        self.assertIn("entre los 10", rep10_es.summary.archetype_subtitle)

    def test_time_period_bva_single_year_all_time_multi_year_and_empty_error(self) -> None:
        """Verify single-year, year='all' (1-year vs multi-year), and localized EmptyPeriodError."""
        p1 = Participant(id="p1", name="Alex")
        single_year_data = TricountData(
            id="t-1y",
            title="One Year",
            currency="EUR",
            emoji=None,
            participants=(p1,),
            expenses=(
                _make_expense(exp_id="1", raw_amount="-20.00", date_str="2026-01-10 10:00:00"),
                _make_expense(exp_id="2", raw_amount="-50.00", date_str="2026-08-12 10:00:00"),
            ),
        )
        rep_single = build_wrapped_report(single_year_data, year=2026, lang="en")
        self.assertFalse(rep_single.meta.is_all_time)
        self.assertEqual(rep_single.meta.period_label, "2026")
        self.assertFalse(rep_single.monthly.is_multi_year)
        self.assertEqual(len(rep_single.monthly.months), 12)

        rep_all_1y = build_wrapped_report(single_year_data, year="all", lang="en")
        self.assertTrue(rep_all_1y.meta.is_all_time)
        self.assertEqual(rep_all_1y.meta.period_label, "All time")
        self.assertFalse(rep_all_1y.monthly.is_multi_year)
        self.assertEqual(len(rep_all_1y.monthly.months), 12)

        multi_year_data = TricountData(
            id="t-my",
            title="Multi Year",
            currency="USD",
            emoji=None,
            participants=(p1,),
            expenses=(
                _make_expense(
                    exp_id="1",
                    raw_amount="-30.00",
                    currency="USD",
                    date_str="2024-12-20 10:00:00",
                    created_str="2025-02-01 00:00:00",
                ),
                _make_expense(
                    exp_id="2",
                    raw_amount="-90.00",
                    currency="USD",
                    date_str="2026-01-05 10:00:00",
                    created_str="2026-01-06 00:00:00",
                ),
            ),
        )
        rep_multi = build_wrapped_report(multi_year_data, year="all", lang="en")
        self.assertTrue(rep_multi.monthly.is_multi_year)
        self.assertEqual(rep_multi.monthly.months[0].key, "2024-12")
        self.assertEqual(rep_multi.monthly.months[-1].key, "2026-01")
        self.assertEqual(len(rep_multi.monthly.months), 14)
        self.assertEqual(rep_multi.monthly.peak_month.label, "January 2026")
        self.assertEqual(rep_multi.monthly.peak_month.total_formatted, "$90.00")

        with self.assertRaises(EmptyPeriodError) as err_es:
            build_wrapped_report(multi_year_data, year=2020, lang="es")
        self.assertIn("No se encontraron gastos válidos para el año 2020", str(err_es.exception))
        self.assertIn("2024, 2026", str(err_es.exception))

        with self.assertRaises(EmptyPeriodError) as err_en:
            build_wrapped_report(multi_year_data, year=2020, lang="en")
        self.assertIn("No valid expenses found for year 2020", str(err_en.exception))
        self.assertIn("Available years: 2024, 2026", str(err_en.exception))

    def test_missing_alias_blank_description_and_all_other_category_fallback(self) -> None:
        """Verify localized fallbacks for missing participant alias, blank description, and all-OTHER."""
        anon = _make_membership("u-anon", None, numeric_id=1)
        payload = _wrap_registry(
            title="Fallback Test",
            currency="EUR",
            memberships=[anon],
            entries=[
                _make_raw_entry(1, "e-1", "   ", "-12.00", "2026-03-04 10:00:00", anon, category="OTHER"),
                _make_raw_entry(2, "e-2", "", "-8.00", "2026-03-05 11:00:00", anon, category="GENERAL"),
            ],
        )

        parsed_es = parse_tricount_json(payload, lang="es")
        parsed_en = parse_tricount_json(payload, lang="en")
        self.assertEqual(parsed_es.participants[0].name, "Participante")
        self.assertEqual(parsed_en.participants[0].name, "Participant")

        rep_es = build_wrapped_report(parsed_es, year=2026, lang="es")
        rep_en = build_wrapped_report(parsed_en, year=2026, lang="en")

        assert rep_es.first_expense is not None and rep_en.first_expense is not None
        self.assertEqual(rep_es.first_expense.description, "Sin descripción")
        self.assertEqual(rep_en.first_expense.description, "No description")
        self.assertEqual(rep_es.epic_expenses[0].description, "Sin descripción")
        self.assertEqual(rep_en.epic_expenses[0].description, "No description")
        self.assertEqual(rep_es.smallest_expense.description, "Sin descripción")
        self.assertEqual(rep_en.smallest_expense.description, "No description")

        self.assertEqual(rep_es.categories.by_amount[0].key, "otro")
        self.assertEqual(rep_es.categories.by_amount[0].display_label, "Otro")
        self.assertEqual(rep_es.first_expense.category_key, "otro")
        self.assertEqual(rep_es.summary.highlights[2].value, "Otro (2x)")

        self.assertEqual(rep_en.categories.by_amount[0].key, "other")
        self.assertEqual(rep_en.categories.by_amount[0].display_label, "Other")
        self.assertEqual(rep_en.first_expense.category_key, "other")
        self.assertEqual(rep_en.summary.highlights[2].value, "Other (2x)")

    def test_xss_safety_in_english_rendered_html_islands_and_jinja(self) -> None:
        """Verify malicious script/img payloads are escaped across #wrapped-data, #wrapped-i18n, and t.*."""
        xss_payload = "</script><img src=x onerror=1><!--"
        data = TricountData(
            id="t-xss",
            title=f"Trip {xss_payload}",
            currency="EUR",
            emoji=None,
            participants=(Participant(id="p1", name=xss_payload),),
            expenses=(
                _make_expense(
                    exp_id="1",
                    description=xss_payload,
                    raw_amount="-15.00",
                    date_str="2026-04-01 12:00:00",
                    payer_id="p1",
                    payer_name=xss_payload,
                ),
            ),
        )
        report = build_wrapped_report(data, year=2026, lang="en")

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            out_real = tmp_path / "xss_real.html"
            render_wrapped_html(report, out_real, lang="en")
            rendered_real = out_real.read_text(encoding="utf-8")

            # Raw unescaped breakout tag must not appear anywhere outside JSON-escaped strings.
            self.assertNotIn("</script><img src=x onerror=1>", rendered_real)
            self.assertIn("&lt;/script&gt;&lt;img src=x onerror=1&gt;&lt;!--", rendered_real)
            self.assertIn("<\\/script><img src=x onerror=1>\\u003c!--", rendered_real)

            parsed_data = json.loads(_extract_script_by_id(rendered_real, "wrapped-data"))
            self.assertEqual(parsed_data["meta"]["participants"], [xss_payload])
            self.assertEqual(parsed_data["epic_expenses"][0]["description"], xss_payload)

            # Synthetic templates directory to verify Jinja2 t.* and #wrapped-i18n escaping together.
            fake_templates = tmp_path / "tpl"
            fake_theme = fake_templates / "themes" / "xss-theme"
            fake_theme.mkdir(parents=True)
            (fake_theme / "slides.html").write_text(
                '<span id="badge">{{ t.paused_badge }}</span>'
                '<script id="wrapped-i18n" type="application/json">{{ shell_i18n_json | safe }}</script>',
                encoding="utf-8",
            )
            (fake_theme / "theme.json").write_text(
                json.dumps(
                    {
                        "id": "xss-theme",
                        "name": "XSS Check",
                        "description": "Legacy ES",
                        "template": "slides.html",
                        "css": None,
                        "js": None,
                    }
                ),
                encoding="utf-8",
            )
            (fake_templates / "i18n.json").write_text(
                json.dumps(
                    {
                        "es": {"paused_badge": "EN PAUSA"},
                        "en": {"paused_badge": xss_payload},
                    }
                ),
                encoding="utf-8",
            )
            out_synth = tmp_path / "xss_synth.html"
            render_wrapped_html(
                report,
                out_synth,
                templates_dir=fake_templates,
                theme="xss-theme",
                lang="en",
            )
            rendered_synth = out_synth.read_text(encoding="utf-8")
            self.assertNotIn(xss_payload, rendered_synth)
            self.assertIn(
                '<span id="badge">&lt;/script&gt;&lt;img src=x onerror=1&gt;&lt;!--</span>',
                rendered_synth,
            )
            parsed_i18n = json.loads(_extract_script_by_id(rendered_synth, "wrapped-i18n"))
            self.assertEqual(parsed_i18n["paused_badge"], xss_payload)

    def test_theme_manifest_legacy_string_i18n_dict_and_invalid_entries(self) -> None:
        """Verify ThemeManifest supports legacy string, description_i18n, dict description, and fallbacks."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            tpl_root = Path(tmp_dir)
            themes_dir = tpl_root / "themes"

            def _write_theme(theme_id: str, manifest: dict[str, Any]) -> None:
                theme_dir = themes_dir / theme_id
                theme_dir.mkdir(parents=True)
                (theme_dir / "slides.html").write_text("ok", encoding="utf-8")
                (theme_dir / "theme.json").write_text(json.dumps(manifest), encoding="utf-8")

            _write_theme(
                "legacy-only",
                {"id": "legacy-only", "name": "Legacy", "description": "Solo ES", "css": None, "js": None},
            )
            m_legacy = load_theme_manifest("legacy-only", templates_dir=tpl_root)
            self.assertEqual(m_legacy.get_description("es"), "Solo ES")
            self.assertEqual(m_legacy.get_description("en"), "Solo ES")

            _write_theme(
                "with-i18n",
                {
                    "id": "with-i18n",
                    "name": "Dual",
                    "description": "Legacy ES",
                    "description_i18n": {"es": "Desc ES", "en": "Desc EN"},
                    "css": None,
                    "js": None,
                },
            )
            m_i18n = load_theme_manifest("with-i18n", templates_dir=tpl_root)
            self.assertEqual(m_i18n.get_description("es"), "Desc ES")
            self.assertEqual(m_i18n.get_description("en"), "Desc EN")

            _write_theme(
                "dict-desc",
                {
                    "id": "dict-desc",
                    "name": "Dict",
                    "description": {"es": "Mapa ES", "en": "Map EN"},
                    "css": None,
                    "js": None,
                },
            )
            m_dict = load_theme_manifest("dict-desc", templates_dir=tpl_root)
            self.assertEqual(m_dict.description, "Mapa ES")
            self.assertEqual(m_dict.get_description("en"), "Map EN")

            _write_theme(
                "invalid-i18n",
                {
                    "id": "invalid-i18n",
                    "name": "Invalid",
                    "description": "ok",
                    "description_i18n": {"en": ["not", "a", "string"]},
                    "css": None,
                    "js": None,
                },
            )
            with self.assertRaises(ValueError):
                load_theme_manifest("invalid-i18n", templates_dir=tpl_root)

    def test_all_16_personality_archetypes_concise_en_labels_group_and_solo(self) -> None:
        """Verify all 16 group archetypes and 8 achievable solo codes stay concise and bilingual."""
        test_targets = [(code, False) for code in _ALL_16_PERSONALITY_CODES] + [
            (code, True) for code in _ALL_16_PERSONALITY_CODES if code.startswith("C")
        ]
        for code, is_solo in test_targets:
            with self.subTest(code=code, is_solo=is_solo):
                data = _build_dataset_for_personality_code(code, solo=is_solo)
                rep_es = build_wrapped_report(data, year=2026, lang="es")
                rep_en = build_wrapped_report(data, year=2026, lang="en")
                assert rep_es.personality is not None and rep_en.personality is not None

                self.assertEqual(rep_es.personality.code, code)
                self.assertEqual(rep_en.personality.code, code)
                self.assertEqual(rep_en.personality.archetype_key, rep_es.personality.archetype_key)
                self.assertEqual(rep_en.personality.aura_colors, rep_es.personality.aura_colors)
                self.assertEqual(rep_en.personality.is_solo, is_solo)
                self.assertNotEqual(rep_en.personality.title, rep_es.personality.title)
                self.assertNotIn("bizum", rep_en.personality.description.lower())
                self.assertNotIn("«", rep_en.personality.description)
                self.assertNotIn("»", rep_en.personality.description)
                if is_solo:
                    self.assertNotIn("you split", rep_en.personality.description.lower())
                    self.assertNotIn("superpower is sharing", rep_en.personality.description.lower())

                self.assertEqual(len(rep_en.personality.legend), 4)
                for card in rep_en.personality.legend:
                    self.assertLessEqual(
                        len(card.label),
                        9,
                        msg=f"{code} ({'solo' if is_solo else 'group'}) card label too long: {card.label!r}",
                    )
                self.assertEqual(len(rep_en.personality.traits), 4)
                for trait in rep_en.personality.traits:
                    self.assertEqual(trait.left_pct + trait.right_pct, 100)
                    self.assertLessEqual(
                        len(trait.left_label),
                        10,
                        msg=f"{code} ({'solo' if is_solo else 'group'}) left pole too long: {trait.left_label!r}",
                    )
                    self.assertLessEqual(
                        len(trait.right_label),
                        10,
                        msg=f"{code} ({'solo' if is_solo else 'group'}) right pole too long: {trait.right_label!r}",
                    )


class TestTier3CrossFeatureCombinations(_BilingualArtifactAssertionsMixin):
    """Tier 3: Cross-feature parity, decoupled detection, combined CLI flows, and Python-JS parity."""

    def test_es_vs_en_exact_numeric_statistical_and_personality_parity(self) -> None:
        """Verify exact parity between ES and EN for seed=42 (n=1,2,3,5) and year='all'."""
        for count in (1, 2, 3, 5):
            for year_arg in (2026, "all"):
                with self.subTest(participants_count=count, year=year_arg):
                    data_es = generate_mock_tricount(
                        year=2026, seed=42, participants_count=count, lang="es"
                    )
                    data_en = generate_mock_tricount(
                        year=2026, seed=42, participants_count=count, lang="en"
                    )
                    rep_es = build_wrapped_report(data_es, year=year_arg, lang="es")
                    rep_en = build_wrapped_report(data_en, year=year_arg, lang="en")

                    self.assertEqual(rep_es.totals.total_spent, rep_en.totals.total_spent)
                    self.assertEqual(rep_es.totals.expense_count, rep_en.totals.expense_count)
                    self.assertEqual(rep_es.totals.average_ticket, rep_en.totals.average_ticket)

                    self.assertEqual(rep_es.monthly.peak_month.year, rep_en.monthly.peak_month.year)
                    self.assertEqual(rep_es.monthly.peak_month.month, rep_en.monthly.peak_month.month)
                    self.assertEqual(rep_es.monthly.peak_month.total, rep_en.monthly.peak_month.total)

                    self.assertEqual(rep_es.habits.longest_streak.days, rep_en.habits.longest_streak.days)
                    self.assertEqual(
                        rep_es.habits.longest_streak.expense_count,
                        rep_en.habits.longest_streak.expense_count,
                    )
                    self.assertEqual(
                        rep_es.habits.longest_streak.start_date,
                        rep_en.habits.longest_streak.start_date,
                    )
                    self.assertEqual(
                        rep_es.habits.longest_streak.end_date,
                        rep_en.habits.longest_streak.end_date,
                    )

                    self.assertEqual(rep_es.rivalry.top_by_count_id, rep_en.rivalry.top_by_count_id)
                    self.assertEqual(rep_es.rivalry.top_by_amount_id, rep_en.rivalry.top_by_amount_id)
                    self.assertEqual(
                        [(p.id, p.count, p.total, p.total_pct, p.count_pct) for p in rep_es.rivalry.payers],
                        [(p.id, p.count, p.total, p.total_pct, p.count_pct) for p in rep_en.rivalry.payers],
                    )
                    self.assertEqual(
                        [(b.id, b.paid, b.owed, b.net_balance) for b in rep_es.balances.participants],
                        [(b.id, b.paid, b.owed, b.net_balance) for b in rep_en.balances.participants],
                    )
                    self.assertEqual(
                        [(s.from_id, s.to_id, s.amount) for s in rep_es.balances.settlements],
                        [(s.from_id, s.to_id, s.amount) for s in rep_en.balances.settlements],
                    )

                    assert rep_es.personality is not None and rep_en.personality is not None
                    self.assertEqual(rep_es.personality.code, rep_en.personality.code)
                    self.assertEqual(
                        [t.score for t in rep_es.personality.traits],
                        [t.score for t in rep_en.personality.traits],
                    )

    def test_foodie_archetype_parity_standard_and_custom_food_categories(self) -> None:
        """Verify Foodie classification stays identical in ES and EN even with custom food labels."""
        p1 = Participant(id="p1", name="Alex")
        cases = [
            ("standard_food", "FOOD_AND_DRINK", None, "Los Foodies Inversores", "Foodie Investors"),
            ("standard_groceries", "GROCERIES", None, "Los Foodies Inversores", "Foodie Investors"),
            (
                "custom_standard_food_en",
                "OTHER",
                "Groceries",
                "Los Foodies Inversores",
                "Foodie Investors",
            ),
            (
                "custom_standard_food_es",
                "OTHER",
                "Supermercado",
                "Los Foodies Inversores",
                "Foodie Investors",
            ),
            (
                "custom_food_override_ramen",
                "FOOD_AND_DRINK",
                "Ramen spots",
                "Socios de Planes",
                "Plan Partners",
            ),
            (
                "custom_food_override_gasoline",
                "FOOD_AND_DRINK",
                "Gasoline",
                "Socios de Planes",
                "Plan Partners",
            ),
            ("non_food_travel", "TRAVEL", None, "Socios de Planes", "Plan Partners"),
        ]
        for case_name, category, custom_label, expected_es, expected_en in cases:
            with self.subTest(case=case_name):
                data = TricountData(
                    id=f"t-{case_name}",
                    title="Archetype",
                    currency="EUR",
                    emoji=None,
                    participants=(p1,),
                    expenses=(
                        _make_expense(
                            exp_id="1",
                            description="Item",
                            raw_amount="-20.00",
                            date_str="2026-01-05 20:00:00",  # Monday avoids weekend rule
                            category=category,
                            category_custom=custom_label,
                        ),
                    ),
                )
                rep_es = build_wrapped_report(data, year=2026, lang="es")
                rep_en = build_wrapped_report(data, year=2026, lang="en")
                self.assertEqual(rep_es.summary.archetype_title, expected_es)
                self.assertEqual(rep_en.summary.archetype_title, expected_en)

    def test_multi_year_en_cli_with_parse_warnings_and_exclusions_summary(self) -> None:
        """Verify multi-year EN CLI run emits English parse warnings, exclusions, and leak-free HTML."""
        p1 = _make_membership("p1", "Alex", numeric_id=1)
        p2 = _make_membership("p2", "Lucy", numeric_id=2)
        payload = _wrap_registry(
            title="London & Lisbon Archive",
            currency="EUR",
            memberships=[p1, p2],
            entries=[
                None,
                _make_raw_entry(
                    1,
                    "u1",
                    "Coffee 2024",
                    "-5.50",
                    "2024-02-14 09:00:00",
                    p1,
                    category="FOOD_AND_DRINK",
                ),
                _make_raw_entry(
                    2,
                    "u2",
                    "SECRET_MISSING_AMOUNT",
                    None,
                    "2024-03-01 10:00:00",
                    p1,
                ),
                _make_raw_entry(
                    3,
                    "u3",
                    "SECRET_BAD_DATE",
                    "-15.00",
                    "not-a-date",
                    p2,
                ),
                _make_raw_entry(
                    4,
                    "u4",
                    "Hotel 2025",
                    "-180.00",
                    "2025-07-20 15:00:00",
                    p2,
                    category="TRAVEL",
                ),
                _make_raw_entry(
                    5,
                    "u5",
                    "Old settlement",
                    "-40.00",
                    "2025-07-21 15:00:00",
                    p1,
                    transaction_type="BALANCE",
                ),
                _make_raw_entry(
                    6,
                    "u6",
                    "Refund income",
                    "30.00",
                    "2025-07-22 15:00:00",
                    p2,
                    transaction_type="INCOME",
                ),
                _make_raw_entry(
                    7,
                    "u7",
                    "Deleted entry",
                    "-99.00",
                    "2025-07-23 15:00:00",
                    p1,
                    status="DELETED",
                ),
                _make_raw_entry(
                    8,
                    "u8",
                    "Zero entry",
                    "0.00",
                    "2025-07-24 15:00:00",
                    p1,
                ),
                _make_raw_entry(
                    9,
                    "u9",
                    "Mystery positive refund",
                    "12.00",
                    "2025-07-25 15:00:00",
                    p2,
                    transaction_type="NORMAL",
                ),
            ],
        )

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            src_json = tmp_path / "multi_warn.json"
            out_html = tmp_path / "multi_warn.html"
            src_json.write_text(json.dumps(payload), encoding="utf-8")

            proc = subprocess.run(
                [
                    sys.executable,
                    str(BUILD_SCRIPT),
                    "--input",
                    str(src_json),
                    "--year",
                    "all",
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

            # Parse warnings on stderr are English and never leak raw descriptions.
            self.assertIn("Warning: entry #1 skipped while parsing (malformed or empty entry).", proc.stderr)
            self.assertIn("Warning: entry #3 (id=2) skipped while parsing (missing amount.value).", proc.stderr)
            self.assertIn("Warning: entry #4 (id=3) skipped while parsing (invalid date).", proc.stderr)
            self.assertNotIn("SECRET_", proc.stderr)

            # Summary & exclusions on stdout are English.
            self.assertIn("Wrapped report created:", proc.stdout)
            self.assertIn("Period: All time", proc.stdout)
            self.assertIn("Expenses: 2", proc.stdout)
            self.assertIn("Total: €185.50", proc.stdout)
            self.assertIn("Excluded entries summary (8):", proc.stdout)
            self.assertIn("Malformed entries skipped while parsing: 1", proc.stdout)
            self.assertIn("Entries missing amount (amount.value): 1", proc.stdout)
            self.assertIn("Entries with invalid date (date): 1", proc.stdout)
            self.assertIn("Deleted or inactive entries (status != ACTIVE): 1", proc.stdout)
            self.assertIn("Income entries (INCOME): 1", proc.stdout)
            self.assertIn("Reimbursements / settlements (BALANCE): 1", proc.stdout)
            self.assertIn("Zero-amount entries: 1", proc.stdout)
            self.assertIn("Positive amount not marked as INCOME/BALANCE (possible refund): 1", proc.stdout)
            self._assert_no_spanish_leaks(proc.stdout, context="multi-year EN CLI stdout")
            self._assert_no_spanish_leaks(proc.stderr, context="multi-year EN CLI stderr")

            wrapped_data, _ = self._audit_en_html(out_html)
            self.assertTrue(wrapped_data["meta"]["is_all_time"])
            self.assertTrue(wrapped_data["monthly"]["is_multi_year"])
            self.assertEqual(wrapped_data["exclusions"]["total_excluded"], 8)

    def test_python_js_format_currency_and_helper_parity_via_node(self) -> None:
        """Execute real templates/player.js in Node and assert parity with src.analytics.format_currency."""
        node_bin = shutil.which("node")
        if not node_bin:
            self.skipTest("node is not installed; skipping live player.js parity test.")

        i18n_en = json.loads(I18N_JSON_PATH.read_text(encoding="utf-8"))["en"]
        currency_values = [
            "0.00",
            "-0.001",
            "-0.004",
            "0.004",
            "0.01",
            "-0.01",
            "0.85",
            "12.50",
            "-12.50",
            "42.00",
            "100.50",
            "1234.56",
            "-1234.56",
            "999999.99",
            "1000000.00",
            "-9876543.21",
            "9.999",
        ]
        currency_codes_and_symbols = [
            ("EUR", "€"),
            ("USD", "$"),
            ("GBP", "£"),
            ("JPY", "¥"),
            ("CHF", "CHF"),
            ("CAD", "CAD"),
        ]

        currency_cases: list[dict[str, Any]] = []
        expected_currency: list[str] = []
        for lang in ("es", "en"):
            for code, symbol in currency_codes_and_symbols:
                for raw_val in currency_values:
                    currency_cases.append({"value": float(raw_val), "symbol": symbol, "lang": lang})
                    expected_currency.append(format_currency(Decimal(raw_val), code, lang=lang))

        node_input = {
            "playerPath": str(PLAYER_JS_PATH),
            "lang": "en",
            "currencySymbol": "$",
            "i18n": i18n_en,
            "currencyCases": currency_cases,
            "numberCases": [
                {"value": 1234567.89, "decimals": 2, "lang": "en"},
                {"value": 1234567.89, "decimals": 2, "lang": "es"},
                {"value": 1500, "decimals": 0, "lang": "en"},
                {"value": 1500, "decimals": 0, "lang": "es"},
            ],
            "spanishNumberCases": [
                {"value": 1234.5, "decimals": 2},
                {"value": 4200, "decimals": 0},
            ],
            "pctCases": [
                {"value": 45.5, "lang": "en"},
                {"value": 45.5, "lang": "es"},
                {"value": 50, "lang": "en"},
            ],
            "joinCases": [
                {"list": [], "lang": "en"},
                {"list": [], "lang": "es"},
                {"list": ["Alex"], "lang": "en"},
                {"list": ["Alex", "Lucy"], "lang": "en"},
                {"list": ["Alex", "Lucy", "Mark"], "lang": "en"},
                {"list": ["Alex", "Lucía", "Marcos"], "lang": "es"},
            ],
        }

        harness = (
            "const fs = require('fs');"
            "const vm = require('vm');"
            "const input = JSON.parse(fs.readFileSync(0, 'utf8'));"
            "const code = fs.readFileSync(input.playerPath, 'utf8');"
            "const scripts = {"
            "  'wrapped-data': { textContent: JSON.stringify({ meta: { lang: input.lang, currency_symbol: input.currencySymbol } }) },"
            "  'wrapped-i18n': { textContent: JSON.stringify(input.i18n) }"
            "};"
            "const noop = function () {};"
            "const classStub = { add: noop, remove: noop, toggle: noop, contains: function () { return false; } };"
            "const sandbox = {"
            "  console: console, Math: Math, Number: Number, String: String, Array: Array, Object: Object,"
            "  Boolean: Boolean, JSON: JSON, RegExp: RegExp, Date: Date, Error: Error,"
            "  isFinite: isFinite, parseInt: parseInt, parseFloat: parseFloat, decodeURIComponent: decodeURIComponent,"
            "  setTimeout: function () { return 0; }, clearTimeout: noop,"
            "  requestAnimationFrame: function () { return 0; }, cancelAnimationFrame: noop,"
            "  navigator: {}, location: { search: '' },"
            "  document: {"
            "    documentElement: { getAttribute: function (n) { return n === 'lang' ? input.lang : ''; } },"
            "    getElementById: function (id) { return scripts[id] || null; },"
            "    querySelectorAll: function () { return []; },"
            "    addEventListener: noop,"
            "    body: { classList: classStub, appendChild: noop, removeChild: noop }"
            "  }"
            "};"
            "sandbox.window = sandbox;"
            "vm.runInNewContext(code, sandbox, { filename: input.playerPath });"
            "const h = sandbox.window.TricountPlayer.helpers;"
            "const out = {"
            "  hasFormatSpanishNumber: typeof h.formatSpanishNumber === 'function',"
            "  hasFormatNumber: typeof h.formatNumber === 'function',"
            "  currency: input.currencyCases.map(function (c) { return h.formatCurrency(c.value, c.symbol, c.lang); }),"
            "  numbers: input.numberCases.map(function (c) { return h.formatNumber(c.value, c.decimals, c.lang); }),"
            "  spanishNumbers: input.spanishNumberCases.map(function (c) { return h.formatSpanishNumber(c.value, c.decimals); }),"
            "  pcts: input.pctCases.map(function (c) { return h.formatPct(c.value, c.lang); }),"
            "  joined: input.joinCases.map(function (c) { return h.joinParticipants(c.list, c.lang); }),"
            "  ctxInfo: null"
            "};"
            "sandbox.window.TricountPlayer.registerTheme({"
            "  mount: function (ctx) {"
            "    out.ctxInfo = {"
            "      lang: ctx.lang,"
            "      groupFallback: ctx.i18n.group_fallback,"
            "      monthShortLen: Array.isArray(ctx.i18n.month_short) ? ctx.i18n.month_short.length : -1"
            "    };"
            "  }"
            "});"
            "process.stdout.write(JSON.stringify(out));"
        )

        proc = subprocess.run(
            [node_bin, "-e", harness],
            input=json.dumps(node_input),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
        result = json.loads(proc.stdout)

        self.assertTrue(result["hasFormatSpanishNumber"])
        self.assertTrue(result["hasFormatNumber"])
        self.assertEqual(result["currency"], expected_currency)
        self.assertEqual(
            result["numbers"],
            ["1,234,567.89", "1.234.567,89", "1,500", "1.500"],
        )
        self.assertEqual(result["spanishNumbers"], ["1.234,50", "4.200"])
        self.assertEqual(result["pcts"], ["45.5%", "45,5%", "50%"])
        self.assertEqual(
            result["joined"],
            ["The group", "El grupo", "Alex", "Alex & Lucy", "Alex, Lucy and Mark", "Alex, Lucía y Marcos"],
        )
        self.assertEqual(
            result["ctxInfo"],
            {"lang": "en", "groupFallback": "The group", "monthShortLen": 12},
        )


class TestTier4RealWorldE2EScenarios(_BilingualArtifactAssertionsMixin):
    """Tier 4: Full subprocess CLI builds audited end-to-end for contracts and zero leaks."""

    def _run_cli_build(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        """Run build_wrapped.py in a subprocess and assert exit code 0."""
        proc = subprocess.run(
            [sys.executable, str(BUILD_SCRIPT), *args],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(proc.returncode, 0, msg=f"CLI failed: {args}\nstderr={proc.stderr}")
        return proc

    def test_e2e_couple_2026_en(self) -> None:
        """Couple 2026 EN (--mock --lang en) renders cleanly with zero Spanish leaks."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            out = Path(tmp_dir) / "couple_2026_en.html"
            proc = self._run_cli_build(["--mock", "--year", "2026", "--lang", "en", "--output", str(out)])
            self.assertIn("Wrapped report created:", proc.stdout)
            data, _ = self._audit_en_html(out)
            self.assertEqual(len(data["meta"]["participants"]), 2)
            self.assertEqual(data["meta"]["title"], "Flat & Getaways")
            self.assertEqual(data["meta"]["period_label"], "2026")
            self.assertEqual(data["meta"]["currency"], "EUR")

    def test_e2e_solo_2026_en(self) -> None:
        """Solo 2026 EN (--mock --mock-participants 1 --lang en) has solo personality & no leaks."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            out = Path(tmp_dir) / "solo_2026_en.html"
            self._run_cli_build(
                ["--mock", "--mock-participants", "1", "--year", "2026", "--lang", "en", "--output", str(out)]
            )
            data, _ = self._audit_en_html(out)
            self.assertEqual(len(data["meta"]["participants"]), 1)
            self.assertEqual(data["meta"]["title"], "My Expenses")
            self.assertTrue(data["personality"]["is_solo"])

    def test_e2e_group_5_all_time_en(self) -> None:
        """Group 5 all-time EN (--mock --mock-participants 5 --year all --lang en) has zero leaks."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            out = Path(tmp_dir) / "group_5_all_en.html"
            self._run_cli_build(
                ["--mock", "--mock-participants", "5", "--year", "all", "--lang", "en", "--output", str(out)]
            )
            data, _ = self._audit_en_html(out)
            self.assertEqual(len(data["meta"]["participants"]), 5)
            self.assertEqual(data["meta"]["title"], "Group Trip & Plans")
            self.assertTrue(data["meta"]["is_all_time"])
            self.assertEqual(data["meta"]["period_label"], "All time")

    def test_e2e_couple_2026_es_default(self) -> None:
        """Couple 2026 ES default (--mock) keeps Spanish shell copy, currency, and schema v1.3."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            out = Path(tmp_dir) / "couple_2026_es.html"
            proc = self._run_cli_build(["--mock", "--year", "2026", "--output", str(out)])
            self.assertIn("Informe Wrapped creado:", proc.stdout)
            data, _ = self._audit_es_html(out)
            self.assertEqual(len(data["meta"]["participants"]), 2)
            self.assertEqual(data["meta"]["title"], "Piso y Escapadas")
            self.assertIn("€", data["totals"]["total_spent_formatted"])
            self.assertIn(",", data["totals"]["total_spent_formatted"])

    def test_e2e_usd_multi_year_en_has_no_euro_or_spanish_leaks(self) -> None:
        """USD multi-year EN report leaks neither 'euro'/'€' nor Spanish strings anywhere."""
        p1 = _make_membership("u1", "Alex", numeric_id=1)
        p2 = _make_membership("u2", "Lucy", numeric_id=2)
        payload = _wrap_registry(
            title="NYC & Austin Roadtrip",
            currency="USD",
            memberships=[p1, p2],
            entries=[
                _make_raw_entry(
                    1,
                    "e1",
                    "Morning diner coffee",
                    "-14.50",
                    "2024-11-10 08:30:00",
                    p1,
                    currency="USD",
                    category="FOOD_AND_DRINK",
                ),
                _make_raw_entry(
                    2,
                    "e2",
                    "Brooklyn groceries",
                    "-92.40",
                    "2024-12-03 18:15:00",
                    p2,
                    currency="USD",
                    category="GROCERIES",
                ),
                _make_raw_entry(
                    3,
                    "e3",
                    "Austin hotel stay",
                    "-420.00",
                    "2025-03-14 14:00:00",
                    p1,
                    currency="USD",
                    category="TRAVEL",
                ),
                _make_raw_entry(
                    4,
                    "e4",
                    "Airport cab",
                    "-48.10",
                    "2025-03-15 09:00:00",
                    p2,
                    currency="USD",
                    category="TRANSPORT",
                ),
                _make_raw_entry(
                    5,
                    "e5",
                    "Tiny soda bottle",
                    "-1.25",
                    "2025-03-16 11:00:00",
                    p2,
                    currency="USD",
                    category="FOOD_AND_DRINK",
                ),
            ],
        )

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            src_json = tmp_path / "usd_multi.json"
            out_html = tmp_path / "usd_multi_en.html"
            src_json.write_text(json.dumps(payload), encoding="utf-8")

            proc = self._run_cli_build(
                ["--input", str(src_json), "--year", "all", "--lang", "en", "--output", str(out_html)]
            )
            self.assertIn("Total: $576.25", proc.stdout)
            self.assertNotIn("€", proc.stdout)
            self.assertNotIn("euro", proc.stdout.lower())

            data, _ = self._audit_en_html(out_html, forbid_euro=True)
            self.assertEqual(data["meta"]["currency"], "USD")
            self.assertEqual(data["meta"]["currency_symbol"], "$")
            self.assertTrue(data["meta"]["is_all_time"])
            self.assertTrue(data["monthly"]["is_multi_year"])
            self.assertEqual(data["totals"]["total_spent_formatted"], "$576.25")
            self.assertEqual(data["monthly"]["months"][0]["key"], "2024-11")
            self.assertEqual(data["monthly"]["months"][-1]["key"], "2025-03")
            self.assertEqual(data["monthly"]["peak_month"]["label"], "March 2025")

    def test_default_shell_i18n_exact_value_parity_with_json(self) -> None:
        """Verify _DEFAULT_SHELL_I18N matches templates/i18n.json values 100% verbatim."""
        disk_i18n = json.loads(I18N_JSON_PATH.read_text(encoding="utf-8"))
        for locale in SUPPORTED_LANGUAGES:
            with self.subTest(locale=locale):
                self.assertEqual(_DEFAULT_SHELL_I18N[locale], disk_i18n[locale])

    def test_render_wrapped_html_rejects_mismatched_explicit_lang(self) -> None:
        """Verify render_wrapped_html raises ValueError instead of creating mixed-locale HTML."""
        mock_es = generate_mock_tricount(seed=42, participants_count=2, lang="es")
        report_es = build_wrapped_report(mock_es, year=2026, lang="es")
        mock_en = generate_mock_tricount(seed=42, participants_count=2, lang="en")
        report_en = build_wrapped_report(mock_en, year=2026, lang="en")

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            with self.assertRaises(ValueError) as ctx_es_en:
                render_wrapped_html(report_es, tmp_path / "bad_en.html", lang="en")
            self.assertIn("build_wrapped_report", str(ctx_es_en.exception))

            with self.assertRaises(ValueError) as ctx_en_es:
                render_wrapped_html(report_en, tmp_path / "bad_es.html", lang="es")
            self.assertIn("build_wrapped_report", str(ctx_en_es.exception))

            # Legacy reports lacking meta.lang still accept an explicit lang.
            legacy_dict = report_es.to_dict()
            legacy_dict["meta"].pop("lang", None)
            out_legacy = tmp_path / "legacy_ok.html"
            render_wrapped_html(legacy_dict, out_legacy, lang="es")
            self.assertIn('<html lang="es" data-theme=', out_legacy.read_text(encoding="utf-8"))

    def test_category_custom_collisions_are_locale_symmetric(self) -> None:
        """Verify custom categories matching ES or EN enum labels merge identically in both locales."""
        p1 = Participant(id="p1", name="Alex")
        expenses = (
            _make_expense(
                exp_id="1",
                description="Store A",
                raw_amount="-10.00",
                category="GROCERIES",
            ),
            _make_expense(
                exp_id="2",
                description="Store B",
                raw_amount="-15.00",
                category="OTHER",
                category_custom="GROCERIES",
            ),
            _make_expense(
                exp_id="3",
                description="Store C",
                raw_amount="-20.00",
                category="OTHER",
                category_custom="Supermercado",
            ),
            _make_expense(
                exp_id="4",
                description="Hotel",
                raw_amount="-80.00",
                category="TRAVEL",
            ),
            _make_expense(
                exp_id="5",
                description="Flight",
                raw_amount="-120.00",
                category="OTHER",
                category_custom="Travel",
            ),
            _make_expense(
                exp_id="6",
                description="Misc EN",
                raw_amount="-5.00",
                category="OTHER",
                category_custom="Other",
            ),
            _make_expense(
                exp_id="7",
                description="Misc ES",
                raw_amount="-7.00",
                category="OTHER",
                category_custom="Otro",
            ),
        )
        data = TricountData(
            id="t-cat-sym",
            title="Symmetry",
            currency="EUR",
            emoji=None,
            participants=(p1,),
            expenses=expenses,
        )
        es_cats = build_wrapped_report(data, year=2026, lang="es").categories.all_by_count
        en_cats = build_wrapped_report(data, year=2026, lang="en").categories.all_by_count

        self.assertEqual([c.count for c in es_cats], [c.count for c in en_cats])
        self.assertEqual([c.total for c in es_cats], [c.total for c in en_cats])
        self.assertEqual(es_cats[0].key, "supermercado")
        self.assertEqual(es_cats[0].count, 3)
        self.assertEqual(en_cats[0].key, "groceries")
        self.assertEqual(en_cats[0].count, 3)

        es_keys = {c.key: c.count for c in es_cats}
        en_keys = {c.key: c.count for c in en_cats}
        self.assertEqual(es_keys["otro"], 2)
        self.assertEqual(en_keys["other"], 2)
        self.assertEqual(es_keys["alojamiento"], 1)
        self.assertEqual(en_keys["accommodation"], 1)
        self.assertEqual(es_keys["travel"], 1)
        self.assertEqual(en_keys["travel"], 1)

        # Verify aliases still run before canonical bucket mapping.
        aliases = {"exact": {"mercado": "Supermercado"}, "contains": {}}
        key_es, lbl_es, _ = resolve_expense_category(
            _make_expense(exp_id="8", category="OTHER", category_custom="mercado"),
            aliases=aliases,
            lang="es",
        )
        key_en, lbl_en, _ = resolve_expense_category(
            _make_expense(exp_id="8", category="OTHER", category_custom="mercado"),
            aliases=aliases,
            lang="en",
        )
        self.assertEqual((key_es, lbl_es), ("supermercado", "Supermercado"))
        self.assertEqual((key_en, lbl_en), ("groceries", "Groceries"))

    def test_top_is_food_respects_custom_category_override(self) -> None:
        """Verify FOOD_AND_DRINK overridden by Gasoline does not classify as Foodie Investors."""
        p1 = Participant(id="p1", name="Alex")
        data = TricountData(
            id="t-gas",
            title="Road trip",
            currency="EUR",
            emoji=None,
            participants=(p1,),
            expenses=(
                _make_expense(
                    exp_id="1",
                    description="Fuel stop",
                    raw_amount="-10.00",
                    date_str="2026-01-05 12:00:00",  # Monday avoids weekend rule
                    category="FOOD_AND_DRINK",
                    category_custom="Gasoline",
                ),
            ),
        )
        self.assertEqual(
            build_wrapped_report(data, year=2026, lang="es").summary.archetype_title,
            "Socios de Planes",
        )
        self.assertEqual(
            build_wrapped_report(data, year=2026, lang="en").summary.archetype_title,
            "Plan Partners",
        )

    def test_singular_plural_grammar_and_cli_truncation_warning(self) -> None:
        """Verify singular/plural grammar for 1-expense summary, streak, fun comparison, and CLI warning."""
        self.assertEqual(_compute_fun_comparison(Decimal("0.10"), lang="en").label, "mint gum")
        self.assertEqual(_compute_fun_comparison(Decimal("0.10"), lang="es").label, "chicle de menta")
        self.assertEqual(_compute_fun_comparison(Decimal("0.60"), lang="en").label, "mint gums")
        self.assertEqual(_compute_fun_comparison(Decimal("0.60"), lang="es").label, "chicles de menta")

        p1 = Participant(id="p1", name="Alex")
        data = TricountData(
            id="t-one",
            title="One item",
            currency="EUR",
            emoji=None,
            participants=(p1,),
            expenses=(
                _make_expense(
                    exp_id="1",
                    description="Lunch",
                    raw_amount="-12.00",
                    date_str="2026-01-05 13:00:00",  # Monday
                    category="FOOD_AND_DRINK",
                ),
            ),
        )
        rep_en = build_wrapped_report(data, year=2026, lang="en")
        rep_es = build_wrapped_report(data, year=2026, lang="es")
        self.assertIn("1 shared moment,", rep_en.summary.archetype_subtitle)
        self.assertNotIn("1 shared moments", rep_en.summary.archetype_subtitle)
        self.assertIn("1 momento compartido,", rep_es.summary.archetype_subtitle)
        self.assertNotIn("1 momentos compartidos", rep_es.summary.archetype_subtitle)
        self.assertEqual(rep_en.summary.highlights[3].value, "1 day (1 expense)")
        self.assertEqual(rep_es.summary.highlights[3].value, "1 día (1 gasto)")

        # 11 malformed entries in ES CLI -> 10 individual warnings + "... y 1 entrada inválida más omitida al parsear."
        p_raw = _make_membership("p1", "Alex", numeric_id=1)
        entries: list[Any] = [None] * 11
        entries.append(
            _make_raw_entry(1, "u1", "Valid item", "-10.00", "2026-02-01 12:00:00", p_raw)
        )
        payload = _wrap_registry(title="Warn ES", currency="EUR", memberships=[p_raw], entries=entries)
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            src_json = tmp_path / "malformed.json"
            out_html = tmp_path / "malformed_es.html"
            src_json.write_text(json.dumps(payload), encoding="utf-8")
            proc = self._run_cli_build(
                ["--input", str(src_json), "--year", "2026", "--lang", "es", "--output", str(out_html)]
            )
            self.assertIn("1 entrada inválida más omitida al parsear.", proc.stderr)
            self.assertNotIn("omitidas", proc.stderr)

    def test_player_js_format_pct_normalizes_negative_zero(self) -> None:
        """Verify player.js formatPct and formatNumber never emit '-0%' or '-0.0%'."""
        if not shutil.which("node"):
            self.fail("node is required to execute player.js formatter regression checks")
        script = r"""
const fs = require("fs");
const vm = require("vm");
const source = fs.readFileSync(process.argv[1], "utf8");
const i18nData = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const report = { meta: { lang: "en", currency: "EUR", currency_symbol: "€" } };
const dom = {
  documentElement: { lang: "en", classList: { add() {}, remove() {}, contains() { return false; } } },
  getElementById(id) {
    if (id === "wrapped-data") return { textContent: JSON.stringify(report) };
    if (id === "wrapped-i18n") return { textContent: JSON.stringify(i18nData.en) };
    return null;
  },
  querySelector() { return null; },
  querySelectorAll() { return []; },
  addEventListener() {},
  createElement() { return { setAttribute() {}, appendChild() {}, style: {}, classList: { add() {} } }; },
};
const sandbox = {
  window: { addEventListener() {}, matchMedia() { return { matches: false }; }, location: { search: "" } },
  document: dom,
  navigator: {},
  console,
  setTimeout,
  clearTimeout,
  requestAnimationFrame(cb) { return 0; },
  cancelAnimationFrame() {},
};
sandbox.window.document = dom;
vm.runInNewContext(source, sandbox);
const h = sandbox.window.TricountPlayer.helpers;
console.log(JSON.stringify({
  pctEn: h.formatPct(-0.001, "en"),
  pctEs: h.formatPct(-0.001, "es"),
  pctNegZero: h.formatPct(-0, "en"),
  numEn: h.formatNumber(-0.001, 1, "en"),
  numEs: h.formatNumber(-0.001, 2, "es"),
}));
"""
        proc = subprocess.run(
            ["node", "-e", script, str(PLAYER_JS_PATH), str(I18N_JSON_PATH)],
            check=True,
            capture_output=True,
            text=True,
        )
        result = json.loads(proc.stdout)
        self.assertEqual(result["pctEn"], "0%")
        self.assertEqual(result["pctEs"], "0%")
        self.assertEqual(result["pctNegZero"], "0%")
        self.assertEqual(result["numEn"], "0.0")
        self.assertEqual(result["numEs"], "0,00")

    def test_detect_cli_lang_last_flag_wins(self) -> None:
        """Verify _detect_cli_lang in both build_wrapped.py and fetch_tricount.py uses last-flag-wins."""
        import build_wrapped
        from src import fetch_tricount

        for label, fn in (
            ("build_wrapped", build_wrapped._detect_cli_lang),
            ("fetch_tricount", fetch_tricount._detect_cli_lang),
        ):
            with self.subTest(module=label):
                self.assertEqual(fn(["--lang", "en", "--lang", "es", "--help"]), "es")
                self.assertEqual(fn(["--lang=es", "--lang=en", "--help"]), "en")
                self.assertEqual(fn(["--lang", "en", "--lang=es"]), "es")
                self.assertEqual(fn(["--lang", "en", "--", "--lang", "es"]), "en")

        proc = subprocess.run(
            [sys.executable, str(BUILD_SCRIPT), "--lang", "en", "--lang", "es", "--help"],
            check=True,
            capture_output=True,
            text=True,
            cwd=str(PROJECT_ROOT),
        )
        self.assertIn("Genera una historia HTML", proc.stdout)
        proc_fetch = subprocess.run(
            [sys.executable, str(FETCH_SCRIPT), "--lang", "en", "--lang", "es", "--help"],
            check=True,
            capture_output=True,
            text=True,
            cwd=str(PROJECT_ROOT),
        )
        self.assertIn("Descarga el JSON crudo de un Tricount", proc_fetch.stdout)


if __name__ == "__main__":
    unittest.main()
