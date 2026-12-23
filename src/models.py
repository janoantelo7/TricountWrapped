"""Domain models and parser for Tricount/bunq JSON payloads."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

try:
    from src.i18n import (
        DEFAULT_LANG,
        SKIP_REASON_DESCRIPTIONS_BY_LANG,
        normalize_lang,
    )
except ImportError:  # Direct script execution: uv run src/fetch_tricount.py
    from i18n import (  # type: ignore[import-not-found,no-redef]
        DEFAULT_LANG,
        SKIP_REASON_DESCRIPTIONS_BY_LANG,
        normalize_lang,
    )

logger = logging.getLogger(__name__)

_DATETIME_FORMATS: tuple[str, ...] = (
    "%Y-%m-%d %H:%M:%S.%f",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d",
)

SKIP_REASON_MALFORMED_ENTRY = "malformed_entry"
SKIP_REASON_MISSING_AMOUNT = "missing_amount"
SKIP_REASON_INVALID_AMOUNT = "invalid_amount"
SKIP_REASON_MISSING_DATE = "missing_date"
SKIP_REASON_INVALID_DATE = "invalid_date"

SKIP_REASON_DESCRIPTIONS_ES: dict[str, str] = SKIP_REASON_DESCRIPTIONS_BY_LANG["es"]

_PARTICIPANT_FALLBACK_BY_LANG: dict[str, str] = {
    "es": "Participante",
    "en": "Participant",
}


def get_skip_reason_description(
    reason: str,
    lang: str | None = DEFAULT_LANG,
    fallback: str | None = None,
) -> str:
    """Return a localized human-readable description for a parse skip reason."""
    resolved_lang = normalize_lang(lang)
    default_text = reason if fallback is None else fallback
    return SKIP_REASON_DESCRIPTIONS_BY_LANG[resolved_lang].get(reason, default_text)


@dataclass(frozen=True)
class SkippedEntry:
    """Record of a raw registry entry skipped during tolerant JSON parsing."""

    index: int
    entry_id: str | None
    reason: str
    detail: str


@dataclass(frozen=True)
class Participant:
    """Participant in a Tricount group."""

    id: str
    name: str
    status: str = "ACTIVE"


@dataclass(frozen=True)
class Allocation:
    """Expense split allocation assigned to a participant."""

    participant_id: str
    amount: Decimal
    allocation_type: str
    share_ratio: int | None = None


@dataclass(frozen=True)
class Expense:
    """Single registry entry parsed from Tricount."""

    id: str
    uuid: str
    description: str
    amount: Decimal
    raw_amount: Decimal
    currency: str
    date: datetime
    created: datetime | None
    payer_id: str
    payer_name: str
    status: str
    entry_type: str
    transaction_type: str
    category: str
    category_custom: str | None
    allocations: tuple[Allocation, ...] = ()


@dataclass(frozen=True)
class TricountData:
    """Normalized Tricount registry containing participants and entries."""

    id: str
    title: str
    currency: str
    emoji: str | None
    participants: tuple[Participant, ...]
    expenses: tuple[Expense, ...]
    skipped_entries: tuple[SkippedEntry, ...] = ()


def _find_registry(raw_data: dict[str, Any]) -> dict[str, Any]:
    """Locate and return the first Registry object inside raw_data['Response']."""
    if not isinstance(raw_data, dict):
        raise ValueError("Invalid Tricount JSON: root payload must be a JSON object.")

    response_items = raw_data.get("Response")
    if not isinstance(response_items, list):
        raise ValueError("Invalid Tricount JSON: missing 'Response' list.")

    for item in response_items:
        if isinstance(item, dict) and isinstance(item.get("Registry"), dict):
            return item["Registry"]

    raise ValueError("Invalid Tricount JSON: no 'Registry' object found in 'Response'.")


def _unwrap_membership(raw_membership: Any) -> dict[str, Any]:
    """Unwrap any RegistryMembership* wrapper into its inner membership dictionary."""
    if not isinstance(raw_membership, dict):
        return {}

    for key in ("RegistryMembershipNonUser", "RegistryMembershipUser"):
        inner = raw_membership.get(key)
        if isinstance(inner, dict):
            return inner

    for key, value in raw_membership.items():
        if key.startswith("RegistryMembership") and isinstance(value, dict):
            return value

    return raw_membership


def unwrap_entry(raw_entry: Any) -> tuple[dict[str, Any], bool]:
    """Unwrap a RegistryEntry wrapper into ``(inner_dict, was_wrapped)``."""
    if isinstance(raw_entry, dict) and isinstance(raw_entry.get("RegistryEntry"), dict):
        return raw_entry["RegistryEntry"], True
    if isinstance(raw_entry, dict):
        return raw_entry, False
    return {}, False


def _unwrap_entry(raw_entry: Any) -> dict[str, Any]:
    """Unwrap a RegistryEntry wrapper into its inner entry dictionary."""
    inner, _ = unwrap_entry(raw_entry)
    return inner


def _extract_participant_id(membership: dict[str, Any]) -> str:
    """Extract participant identifier from uuid with str(id) fallback."""
    raw_uuid = membership.get("uuid")
    if isinstance(raw_uuid, str) and raw_uuid.strip():
        return raw_uuid.strip()
    raw_id = membership.get("id")
    if raw_id is not None:
        return str(raw_id)
    return ""


def _extract_participant_name(
    membership: dict[str, Any],
    lang: str | None = DEFAULT_LANG,
) -> str:
    """Extract participant display name with a localized fallback."""
    resolved_lang = normalize_lang(lang)
    alias = membership.get("alias")
    if isinstance(alias, dict):
        display_name = alias.get("display_name")
        if isinstance(display_name, str) and display_name.strip():
            return display_name.strip()
    return _PARTICIPANT_FALLBACK_BY_LANG[resolved_lang]


def _parse_datetime(value: Any) -> datetime | None:
    """Parse Tricount/bunq timestamp strings or ISO-8601 datetimes."""
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    for fmt in _DATETIME_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _parse_decimal(value: Any, *, field_name: str) -> Decimal:
    """Parse a numeric or string monetary value into a finite Decimal."""
    if value is None or isinstance(value, bool):
        raise ValueError(f"Invalid or missing decimal value for {field_name}.")
    try:
        parsed = Decimal(str(value).strip())
    except InvalidOperation as exc:
        raise ValueError(f"Invalid decimal value for {field_name}: {value!r}") from exc
    if not parsed.is_finite():
        raise ValueError(f"Non-finite decimal value for {field_name}: {value!r}")
    return parsed


def _parse_allocations(raw_allocations: Any) -> tuple[Allocation, ...]:
    """Parse entry allocations into a tuple of Allocation objects."""
    if not isinstance(raw_allocations, list):
        return ()

    parsed: list[Allocation] = []
    for item in raw_allocations:
        if not isinstance(item, dict):
            continue
        membership = _unwrap_membership(item.get("membership"))
        participant_id = _extract_participant_id(membership)

        amount_obj = item.get("amount")
        if isinstance(amount_obj, dict) and amount_obj.get("value") is not None:
            try:
                alloc_amount = abs(
                    _parse_decimal(
                        amount_obj.get("value"),
                        field_name="allocations[].amount.value",
                    )
                )
            except ValueError:
                logger.warning(
                    "Skipping malformed allocation amount for participant %s.",
                    participant_id or "unknown",
                )
                continue
        else:
            alloc_amount = Decimal("0")

        allocation_type = str(item.get("type") or "")
        raw_ratio = item.get("share_ratio")
        share_ratio: int | None
        if raw_ratio is None or isinstance(raw_ratio, bool):
            share_ratio = None
        else:
            try:
                share_ratio = int(raw_ratio)
            except (ValueError, TypeError):
                share_ratio = None

        parsed.append(
            Allocation(
                participant_id=participant_id,
                amount=alloc_amount,
                allocation_type=allocation_type,
                share_ratio=share_ratio,
            )
        )

    return tuple(parsed)


def _record_skipped_entry(
    skipped_entries: list[SkippedEntry],
    *,
    index: int,
    entry_id: str | None,
    reason: str,
    detail: str,
) -> None:
    """Append a SkippedEntry record and emit a privacy-safe warning log."""
    skipped = SkippedEntry(
        index=index,
        entry_id=entry_id,
        reason=reason,
        detail=detail,
    )
    skipped_entries.append(skipped)
    if entry_id:
        logger.warning(
            "Skipping registry entry #%d (id=%s): %s (%s)",
            index + 1,
            entry_id,
            reason,
            detail,
        )
    else:
        logger.warning(
            "Skipping registry entry #%d: %s (%s)",
            index + 1,
            reason,
            detail,
        )


def parse_tricount_json(
    raw_data: dict[str, Any],
    lang: str | None = DEFAULT_LANG,
) -> TricountData:
    """Parse a raw Tricount/bunq API JSON payload into a TricountData domain object."""
    resolved_lang = normalize_lang(lang)
    registry = _find_registry(raw_data)

    raw_reg_id = registry.get("id")
    registry_id = (
        str(raw_reg_id)
        if raw_reg_id is not None
        else str(registry.get("uuid") or "")
    )
    title_raw = registry.get("title")
    title = (
        title_raw.strip()
        if isinstance(title_raw, str) and title_raw.strip()
        else "Tricount"
    )
    currency_raw = registry.get("currency")
    registry_currency = (
        currency_raw.strip()
        if isinstance(currency_raw, str) and currency_raw.strip()
        else "EUR"
    )
    emoji_raw = registry.get("emoji")
    emoji = (
        emoji_raw.strip()
        if isinstance(emoji_raw, str) and emoji_raw.strip()
        else None
    )

    participants_by_id: dict[str, Participant] = {}
    raw_memberships = registry.get("memberships")
    if isinstance(raw_memberships, list):
        for raw_membership in raw_memberships:
            membership = _unwrap_membership(raw_membership)
            participant_id = _extract_participant_id(membership)
            if not participant_id:
                continue
            name = _extract_participant_name(membership, lang=resolved_lang)
            status = str(membership.get("status") or "ACTIVE").strip() or "ACTIVE"
            if participant_id not in participants_by_id:
                participants_by_id[participant_id] = Participant(
                    id=participant_id,
                    name=name,
                    status=status,
                )

    expenses: list[Expense] = []
    skipped_entries: list[SkippedEntry] = []
    raw_entries = registry.get("all_registry_entry")
    if isinstance(raw_entries, list):
        for entry_index, raw_entry in enumerate(raw_entries):
            entry = _unwrap_entry(raw_entry)
            if not entry:
                _record_skipped_entry(
                    skipped_entries,
                    index=entry_index,
                    entry_id=None,
                    reason=SKIP_REASON_MALFORMED_ENTRY,
                    detail="Entry is empty or not a JSON object.",
                )
                continue

            raw_entry_id = entry.get("id")
            entry_id = (
                str(raw_entry_id)
                if raw_entry_id is not None
                else str(entry.get("uuid") or "")
            )
            entry_id_or_none = entry_id or None

            amount_obj = entry.get("amount")
            raw_amount_value = (
                amount_obj.get("value") if isinstance(amount_obj, dict) else None
            )
            if (
                not isinstance(amount_obj, dict)
                or raw_amount_value is None
                or (isinstance(raw_amount_value, str) and not raw_amount_value.strip())
            ):
                _record_skipped_entry(
                    skipped_entries,
                    index=entry_index,
                    entry_id=entry_id_or_none,
                    reason=SKIP_REASON_MISSING_AMOUNT,
                    detail="Missing 'amount.value'.",
                )
                continue

            try:
                raw_amount = _parse_decimal(
                    raw_amount_value,
                    field_name="RegistryEntry.amount.value",
                )
            except ValueError:
                _record_skipped_entry(
                    skipped_entries,
                    index=entry_index,
                    entry_id=entry_id_or_none,
                    reason=SKIP_REASON_INVALID_AMOUNT,
                    detail="Invalid decimal in 'amount.value'.",
                )
                continue

            amount = abs(raw_amount)
            entry_currency_raw = amount_obj.get("currency")
            entry_currency = (
                entry_currency_raw.strip()
                if isinstance(entry_currency_raw, str) and entry_currency_raw.strip()
                else registry_currency
            )

            raw_date = entry.get("date")
            if raw_date is None or (isinstance(raw_date, str) and not raw_date.strip()):
                _record_skipped_entry(
                    skipped_entries,
                    index=entry_index,
                    entry_id=entry_id_or_none,
                    reason=SKIP_REASON_MISSING_DATE,
                    detail="Missing 'date'.",
                )
                continue

            expense_date = _parse_datetime(raw_date)
            if expense_date is None:
                _record_skipped_entry(
                    skipped_entries,
                    index=entry_index,
                    entry_id=entry_id_or_none,
                    reason=SKIP_REASON_INVALID_DATE,
                    detail="Invalid or unparseable 'date'.",
                )
                continue
            created_date = _parse_datetime(entry.get("created"))

            owner = _unwrap_membership(entry.get("membership_owned"))
            payer_id = _extract_participant_id(owner)
            owner_name = _extract_participant_name(owner, lang=resolved_lang)
            if payer_id in participants_by_id:
                payer_name = participants_by_id[payer_id].name
            else:
                payer_name = owner_name
                if payer_id:
                    owner_status = (
                        str(owner.get("status") or "ACTIVE").strip() or "ACTIVE"
                    )
                    participants_by_id[payer_id] = Participant(
                        id=payer_id,
                        name=payer_name,
                        status=owner_status,
                    )

            entry_uuid = str(entry.get("uuid") or "")
            description = str(entry.get("description") or "").strip()
            status = str(entry.get("status") or "ACTIVE").strip() or "ACTIVE"
            entry_type = str(entry.get("type") or "").strip()
            transaction_type = str(entry.get("type_transaction") or "").strip()
            category = str(entry.get("category") or "OTHER").strip() or "OTHER"
            raw_category_custom = entry.get("category_custom")
            category_custom = (
                raw_category_custom.strip()
                if isinstance(raw_category_custom, str) and raw_category_custom.strip()
                else None
            )
            allocations = _parse_allocations(entry.get("allocations"))

            expenses.append(
                Expense(
                    id=entry_id,
                    uuid=entry_uuid,
                    description=description,
                    amount=amount,
                    raw_amount=raw_amount,
                    currency=entry_currency,
                    date=expense_date,
                    created=created_date,
                    payer_id=payer_id,
                    payer_name=payer_name,
                    status=status,
                    entry_type=entry_type,
                    transaction_type=transaction_type,
                    category=category,
                    category_custom=category_custom,
                    allocations=allocations,
                )
            )

    return TricountData(
        id=registry_id,
        title=title,
        currency=registry_currency,
        emoji=emoji,
        participants=tuple(participants_by_id.values()),
        expenses=tuple(expenses),
        skipped_entries=tuple(skipped_entries),
    )


def load_tricount_json(path: Path, lang: str | None = DEFAULT_LANG) -> TricountData:
    """Load a raw Tricount JSON file from disk and parse it into TricountData."""
    file_path = Path(path)
    raw_text = file_path.read_text(encoding="utf-8")
    raw_data = json.loads(raw_text)
    return parse_tricount_json(raw_data, lang=lang)
