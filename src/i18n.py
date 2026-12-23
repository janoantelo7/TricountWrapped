"""Lightweight, stdlib-only internationalization helpers for TricountWrapped."""

from __future__ import annotations

from typing import Literal

Language = Literal["es", "en"]

SUPPORTED_LANGUAGES: tuple[Language, ...] = ("es", "en")
DEFAULT_LANG: Language = "es"

# Shared between src.models and build_wrapped so standalone src/fetch_tricount.py
# can also import src.i18n without pulling in analytics or Jinja2 dependencies.
SKIP_REASON_DESCRIPTIONS_BY_LANG: dict[Language, dict[str, str]] = {
    "es": {
        "malformed_entry": "entrada malformada o vacía",
        "missing_amount": "falta amount.value",
        "invalid_amount": "amount.value inválido",
        "missing_date": "falta date",
        "invalid_date": "date inválida",
    },
    "en": {
        "malformed_entry": "malformed or empty entry",
        "missing_amount": "missing amount.value",
        "invalid_amount": "invalid amount.value",
        "missing_date": "missing date",
        "invalid_date": "invalid date",
    },
}


def normalize_lang(lang: str | None) -> Language:
    """Normalize and validate a locale code ('es' or 'en').

    Returns ``DEFAULT_LANG`` ('es') when ``lang`` is ``None``.
    Raises ``ValueError`` for non-string or unsupported values.
    """
    if lang is None:
        return DEFAULT_LANG
    if not isinstance(lang, str):
        supported = ", ".join(SUPPORTED_LANGUAGES)
        raise ValueError(
            f"Unsupported language {lang!r}. Supported languages: {supported}."
        )
    cleaned = lang.strip().lower()
    if cleaned in SUPPORTED_LANGUAGES:
        return cleaned  # type: ignore[return-value]
    supported = ", ".join(SUPPORTED_LANGUAGES)
    raise ValueError(
        f"Unsupported language {lang!r}. Supported languages: {supported}."
    )
