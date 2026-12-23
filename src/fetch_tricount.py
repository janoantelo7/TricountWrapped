"""Tricount data fetcher using the bunq anonymous session flow."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urljoin, urlparse

import requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

try:
    from src.i18n import DEFAULT_LANG, SUPPORTED_LANGUAGES, Language, normalize_lang
    from src.models import unwrap_entry as _unwrap_entry
except ImportError:  # Direct script execution: uv run src/fetch_tricount.py
    from i18n import DEFAULT_LANG, SUPPORTED_LANGUAGES, Language, normalize_lang  # type: ignore[import-not-found,no-redef]
    from models import unwrap_entry as _unwrap_entry  # type: ignore[import-not-found,no-redef]

BASE_URL = "https://api.tricount.bunq.com"
USER_AGENT = "com.bunq.tricount.android:RELEASE:14.10.1:500004160:ANDROID:15:C"
FALLBACK_USER_AGENTS: tuple[str, ...] = (
    USER_AGENT,
    "com.bunq.tricount.android:RELEASE:14.10.1:4160:ANDROID:15:C",
    "com.bunq.tricount.android:RELEASE:14.10.1:14101:ANDROID:15:C",
)
DEFAULT_TIMEOUT: tuple[float, float] = (10.0, 30.0)
DEFAULT_OUTPUT_PATH = Path("data/raw_tricount.json")
REGISTRY_ENTRY_PAGE_SIZE = 200
MAX_PAGINATION_PAGES = 100

_RESERVED_PATH_SEGMENTS = {"en", "es", "fr", "de", "nl", "it", "pt", "s"}
_OPTIONAL_PAGINATION_IGNORED_STATUSES = {400, 401, 403, 404, 405}
_SAFE_CATEGORICAL_FIELDS = {
    "status",
    "type",
    "type_transaction",
    "sub_type",
    "category",
    "currency",
    "allocation_type",
    "share_ratio",
    "membership_type",
    "registry_type",
    "setting_type",
}
_DATE_KEY_MARKERS = ("date", "time", "created", "updated", "deleted")
_YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")

_MESSAGES: dict[Language, dict[str, str]] = {
    "es": {
        "empty_url_or_key": "La URL o clave pública de Tricount no puede estar vacía.",
        "no_key_in_url": "No se encontró ninguna clave pública en la URL: {url_or_key!r}",
        "invalid_key": "Clave pública de Tricount inválida: {url_or_key!r}",
        "url_missing_key": "La URL no contiene la clave pública del Tricount: {url_or_key!r}",
        "timeout": "Tiempo de espera agotado al conectar con {url}.",
        "connection_error": "No se pudo conectar con la API de Tricount ({url}): {exc}",
        "network_error": "Error de red al consultar {url}: {exc}",
        "http_no_detail": "Error HTTP sin detalle",
        "http_error": "La API de Tricount devolvió HTTP {status_code}: {detail}",
        "invalid_json": "Respuesta JSON inválida desde {url} (se esperaba un objeto JSON).",
        "missing_session_fields": (
            "No se pudo obtener Token.token o UserPerson.id en /v1/session-registry-installation."
        ),
        "registry_not_found": "No se encontró ningún Tricount para la clave pública {public_key!r}.",
        "cli_desc": "Descarga el JSON crudo de un Tricount público e inspecciona su esquema.",
        "help_url_or_key": "URL pública de Tricount (https://tricount.com/<CLAVE>) o clave pública.",
        "help_output": "Ruta donde guardar el JSON crudo (por defecto: {default}).",
        "help_timeout": "Timeout de lectura HTTP en segundos (por defecto: 30).",
        "help_user_agent": (
            "Cabecera User-Agent personalizada (también admite la variable de entorno TRICOUNT_USER_AGENT)."
        ),
        "help_inspect": "Muestra un resumen anonimizado del esquema JSON tras descargar.",
        "help_inspect_only": "Inspecciona el JSON existente en --output sin llamar a la API.",
        "help_lang": "Idioma de la salida CLI y mensajes de error: es o en (por defecto: es).",
        "inspect_missing_file": "Error: no existe el archivo {path} para inspeccionar.",
        "inspect_read_error": "Error al leer {path}: {exc}",
        "missing_url_arg": "Debes indicar 'url_or_key' salvo que uses --inspect-only.",
        "error_prefix": "Error: {exc}",
        "saved_summary": (
            "JSON guardado en {path} "
            "(moneda: {currency}, participantes: {members}, registros: {entries})."
        ),
    },
    "en": {
        "empty_url_or_key": "The Tricount URL or public key cannot be empty.",
        "no_key_in_url": "No public key found in URL: {url_or_key!r}",
        "invalid_key": "Invalid Tricount public key: {url_or_key!r}",
        "url_missing_key": "The URL does not contain the Tricount public key: {url_or_key!r}",
        "timeout": "Connection timed out while contacting {url}.",
        "connection_error": "Could not connect to the Tricount API ({url}): {exc}",
        "network_error": "Network error while querying {url}: {exc}",
        "http_no_detail": "HTTP error with no details",
        "http_error": "The Tricount API returned HTTP {status_code}: {detail}",
        "invalid_json": "Invalid JSON response from {url} (expected a JSON object).",
        "missing_session_fields": (
            "Could not retrieve Token.token or UserPerson.id from /v1/session-registry-installation."
        ),
        "registry_not_found": "No Tricount found for public key {public_key!r}.",
        "cli_desc": "Download raw JSON from a public Tricount and inspect its schema.",
        "help_url_or_key": "Public Tricount URL (https://tricount.com/<KEY>) or public key.",
        "help_output": "Destination path for the raw JSON file (default: {default}).",
        "help_timeout": "HTTP read timeout in seconds (default: 30).",
        "help_user_agent": (
            "Custom User-Agent header (also supports the TRICOUNT_USER_AGENT environment variable)."
        ),
        "help_inspect": "Print an anonymized JSON schema summary after downloading.",
        "help_inspect_only": "Inspect the existing JSON file at --output without calling the API.",
        "help_lang": "Language for CLI output and error messages: es or en (default: es).",
        "inspect_missing_file": "Error: file {path} does not exist to inspect.",
        "inspect_read_error": "Error reading {path}: {exc}",
        "missing_url_arg": "You must provide 'url_or_key' unless using --inspect-only.",
        "error_prefix": "Error: {exc}",
        "saved_summary": (
            "JSON saved to {path} "
            "(currency: {currency}, participants: {members}, entries: {entries})."
        ),
    },
}


def _msg(lang: str | None, key: str, **kwargs: Any) -> str:
    """Format a localized fetcher message."""
    resolved = normalize_lang(lang)
    template = _MESSAGES[resolved][key]
    return template.format(**kwargs) if kwargs else template


def _detect_cli_lang(argv: list[str] | None) -> Language:
    """Pre-parse --lang from argv so argparse help text matches the chosen locale."""
    args_list = sys.argv[1:] if argv is None else list(argv)
    detected: Language = DEFAULT_LANG
    for idx, token in enumerate(args_list):
        if token == "--":
            break
        raw_value: str | None = None
        if token == "--lang" and idx + 1 < len(args_list):
            raw_value = args_list[idx + 1]
        elif token.startswith("--lang="):
            raw_value = token.split("=", 1)[1]
        if raw_value is not None:
            try:
                detected = normalize_lang(raw_value)
            except ValueError:
                detected = DEFAULT_LANG
    return detected


class TricountFetchError(RuntimeError):
    """Base error raised when downloading or inspecting a Tricount."""


class TricountAPIError(TricountFetchError):
    """HTTP or contract error returned by the Tricount/bunq API."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        api_messages: list[str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.api_messages: list[str] = list(api_messages or [])


def extract_public_key(url_or_key: str, *, lang: str | None = DEFAULT_LANG) -> str:
    """Extract the public key from a shared Tricount URL or validate a direct key."""
    resolved_lang = normalize_lang(lang)
    raw = url_or_key.strip()
    if not raw:
        raise ValueError(_msg(resolved_lang, "empty_url_or_key"))

    looks_like_url = (
        raw.startswith(("http://", "https://"))
        or "tricount.com" in raw.lower()
        or "/" in raw
        or "?" in raw
    )

    if not looks_like_url:
        candidate = raw
    else:
        normalized = raw if raw.startswith(("http://", "https://")) else f"https://{raw}"
        parsed = urlparse(normalized)
        query_params = parse_qs(parsed.query)
        token_values = query_params.get("public_identifier_token")
        if token_values and token_values[0].strip():
            candidate = token_values[0].strip()
        else:
            segments = [seg.strip() for seg in parsed.path.split("/") if seg.strip()]
            if not segments:
                raise ValueError(
                    _msg(resolved_lang, "no_key_in_url", url_or_key=url_or_key)
                )
            candidate = segments[-1]

    if not candidate or any(ch.isspace() for ch in candidate):
        raise ValueError(_msg(resolved_lang, "invalid_key", url_or_key=url_or_key))

    if candidate.lower() in _RESERVED_PATH_SEGMENTS:
        raise ValueError(
            _msg(resolved_lang, "url_missing_key", url_or_key=url_or_key)
        )

    return candidate


def _generate_rsa_public_key_pem() -> str:
    """Generate a 2048-bit RSA key pair and return its public key in PEM format."""
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )
    public_bytes = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return public_bytes.decode("utf-8")


def _build_headers(
    app_installation_id: str,
    session_token: str | None = None,
    *,
    user_agent: str = USER_AGENT,
) -> dict[str, str]:
    """Build the HTTP headers required by the Tricount/bunq API."""
    headers = {
        "User-Agent": user_agent,
        "app-id": app_installation_id,
        "X-Bunq-Client-Request-Id": str(uuid.uuid4()),
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Cache-Control": "no-cache",
    }
    if session_token is not None:
        headers["X-Bunq-Client-Authentication"] = session_token
    return headers


def _extract_bunq_error_messages(payload: Any) -> list[str]:
    """Extract error descriptions from a bunq-formatted JSON response."""
    if not isinstance(payload, dict):
        return []

    errors = payload.get("Error")
    if not isinstance(errors, list):
        return []

    messages: list[str] = []
    for item in errors:
        if not isinstance(item, dict):
            continue
        desc = item.get("error_description_translated") or item.get("error_description")
        if isinstance(desc, str) and desc.strip():
            messages.append(desc.strip())
    return messages


def _request_json(
    session: requests.Session,
    method: str,
    url: str,
    *,
    headers: dict[str, str],
    timeout: float | tuple[float, float],
    params: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
    lang: str | None = DEFAULT_LANG,
) -> dict[str, Any]:
    """Execute an HTTP request and return the validated JSON body."""
    resolved_lang = normalize_lang(lang)
    try:
        response = session.request(
            method=method,
            url=url,
            headers=headers,
            params=params,
            json=json_body,
            timeout=timeout,
        )
    except requests.Timeout as exc:
        raise TricountFetchError(
            _msg(resolved_lang, "timeout", url=url)
        ) from exc
    except requests.ConnectionError as exc:
        raise TricountFetchError(
            _msg(resolved_lang, "connection_error", url=url, exc=exc)
        ) from exc
    except requests.RequestException as exc:
        raise TricountFetchError(
            _msg(resolved_lang, "network_error", url=url, exc=exc)
        ) from exc

    parsed_payload: Any = None
    try:
        parsed_payload = response.json()
    except ValueError:
        parsed_payload = None

    if response.status_code >= 400:
        api_messages = _extract_bunq_error_messages(parsed_payload)
        if api_messages:
            detail = "; ".join(api_messages)
        else:
            text_snippet = (getattr(response, "text", "") or "").strip()[:300]
            detail = text_snippet or _msg(resolved_lang, "http_no_detail")
        raise TricountAPIError(
            _msg(
                resolved_lang,
                "http_error",
                status_code=response.status_code,
                detail=detail,
            ),
            status_code=response.status_code,
            api_messages=api_messages,
        )

    if not isinstance(parsed_payload, dict):
        raise TricountAPIError(
            _msg(resolved_lang, "invalid_json", url=url),
            status_code=response.status_code,
        )

    return parsed_payload


def _create_anonymous_session(
    session: requests.Session,
    app_installation_id: str,
    timeout: float | tuple[float, float],
    *,
    user_agent: str | None = None,
    lang: str | None = DEFAULT_LANG,
) -> tuple[str, int, str]:
    """Register an anonymous installation and return (session_token, user_id, user_agent)."""
    resolved_lang = normalize_lang(lang)
    explicit_ua = (
        user_agent.strip()
        if isinstance(user_agent, str) and user_agent.strip()
        else os.environ.get("TRICOUNT_USER_AGENT", "").strip()
    )
    candidates = [explicit_ua] if explicit_ua else list(FALLBACK_USER_AGENTS)

    payload = {
        "app_installation_uuid": app_installation_id,
        "client_public_key": _generate_rsa_public_key_pem(),
        "device_description": "Android",
    }

    data: dict[str, Any] | None = None
    accepted_ua = candidates[0]
    for index, candidate_ua in enumerate(candidates):
        try:
            data = _request_json(
                session,
                "POST",
                f"{BASE_URL}/v1/session-registry-installation",
                headers=_build_headers(app_installation_id, user_agent=candidate_ua),
                timeout=timeout,
                json_body=payload,
                lang=resolved_lang,
            )
            accepted_ua = candidate_ua
            break
        except TricountAPIError as exc:
            is_last_candidate = index == len(candidates) - 1
            if exc.status_code == 422 and not is_last_candidate:
                continue
            raise

    assert data is not None
    session_token: str | None = None
    user_id: int | None = None

    for item in data.get("Response", []):
        if not isinstance(item, dict):
            continue
        if "Token" in item and isinstance(item["Token"], dict):
            token = item["Token"].get("token")
            if isinstance(token, str) and token:
                session_token = token
        for user_key in ("UserPerson", "UserCompany", "UserApiKey"):
            if user_key in item and isinstance(item[user_key], dict):
                uid = item[user_key].get("id")
                if isinstance(uid, int):
                    user_id = uid
                    break

    if not session_token or user_id is None:
        raise TricountAPIError(
            _msg(resolved_lang, "missing_session_fields")
        )

    return session_token, user_id, accepted_ua


def _entry_identity(entry: Any) -> str | None:
    """Return a stable unique identifier for deduplicating entries."""
    inner, _ = _unwrap_entry(entry)
    entry_id = inner.get("id")
    if entry_id is not None:
        return f"id:{entry_id}"
    entry_uuid = inner.get("uuid")
    if isinstance(entry_uuid, str) and entry_uuid:
        return f"uuid:{entry_uuid}"
    return None


def _merge_entries(
    existing: list[Any],
    incoming: list[Any],
    *,
    wrap_as_registry_entry: bool,
) -> list[Any]:
    """Merge entries while avoiding duplicates by id or uuid."""
    merged: list[Any] = []
    seen_keys: set[str] = set()

    for raw_item in existing:
        identity = _entry_identity(raw_item)
        if identity is not None:
            if identity in seen_keys:
                continue
            seen_keys.add(identity)
        merged.append(raw_item)

    for raw_item in incoming:
        identity = _entry_identity(raw_item)
        if identity is not None:
            if identity in seen_keys:
                continue
            seen_keys.add(identity)

        inner, is_wrapped = _unwrap_entry(raw_item)
        if wrap_as_registry_entry and not is_wrapped and inner:
            merged.append({"RegistryEntry": inner})
        elif not wrap_as_registry_entry and is_wrapped:
            merged.append(inner)
        else:
            merged.append(raw_item)

    return merged


def _find_registry_object(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Locate the first Registry object inside Response."""
    response_items = payload.get("Response")
    if not isinstance(response_items, list):
        return None
    for item in response_items:
        if isinstance(item, dict) and isinstance(item.get("Registry"), dict):
            return item["Registry"]
    return None


def _fetch_registry_with_pagination(
    session: requests.Session,
    *,
    user_id: int,
    public_key: str,
    app_installation_id: str,
    session_token: str,
    timeout: float | tuple[float, float],
    user_agent: str = USER_AGENT,
    lang: str | None = DEFAULT_LANG,
) -> dict[str, Any]:
    """Fetch the primary registry following Pagination.older_url if present."""
    resolved_lang = normalize_lang(lang)
    initial_url = f"{BASE_URL}/v1/user/{user_id}/registry"
    base_payload = _request_json(
        session,
        "GET",
        initial_url,
        headers=_build_headers(
            app_installation_id,
            session_token=session_token,
            user_agent=user_agent,
        ),
        timeout=timeout,
        params={"public_identifier_token": public_key},
        lang=resolved_lang,
    )

    primary_registry = _find_registry_object(base_payload)
    if primary_registry is None:
        raise TricountAPIError(
            _msg(resolved_lang, "registry_not_found", public_key=public_key)
        )

    entries = primary_registry.get("all_registry_entry")
    if not isinstance(entries, list):
        entries = []
    wrap_as_registry_entry = any(
        isinstance(e, dict) and "RegistryEntry" in e for e in entries
    )
    if not entries:
        wrap_as_registry_entry = True

    merged_entries = _merge_entries(
        [],
        entries,
        wrap_as_registry_entry=wrap_as_registry_entry,
    )

    # Level 1: paginate directly on the /registry endpoint if Pagination.older_url exists.
    visited_urls: set[str] = {initial_url}
    pagination = base_payload.get("Pagination")
    next_older = (
        pagination.get("older_url") if isinstance(pagination, dict) else None
    )
    pages_fetched = 1

    while isinstance(next_older, str) and next_older.strip():
        if pages_fetched >= MAX_PAGINATION_PAGES:
            break
        next_url = urljoin(BASE_URL, next_older.strip())
        if next_url in visited_urls:
            break
        visited_urls.add(next_url)
        pages_fetched += 1

        page_payload = _request_json(
            session,
            "GET",
            next_url,
            headers=_build_headers(
                app_installation_id,
                session_token=session_token,
                user_agent=user_agent,
            ),
            timeout=timeout,
            lang=resolved_lang,
        )
        page_registry = _find_registry_object(page_payload)
        if page_registry is not None:
            page_entries = page_registry.get("all_registry_entry")
            if isinstance(page_entries, list):
                merged_entries = _merge_entries(
                    merged_entries,
                    page_entries,
                    wrap_as_registry_entry=wrap_as_registry_entry,
                )
        page_pagination = page_payload.get("Pagination")
        next_older = (
            page_pagination.get("older_url")
            if isinstance(page_pagination, dict)
            else None
        )

    # Level 2 (defensive): attempt the paginated /registry-entry endpoint if registry_id is available.
    registry_id = primary_registry.get("id")
    if isinstance(registry_id, int):
        extra_entries = _fetch_registry_entries_fallback(
            session,
            user_id=user_id,
            registry_id=registry_id,
            public_key=public_key,
            app_installation_id=app_installation_id,
            session_token=session_token,
            timeout=timeout,
            user_agent=user_agent,
            lang=resolved_lang,
        )
        if extra_entries:
            merged_entries = _merge_entries(
                merged_entries,
                extra_entries,
                wrap_as_registry_entry=wrap_as_registry_entry,
            )

    primary_registry["all_registry_entry"] = merged_entries
    return base_payload


def _fetch_registry_entries_fallback(
    session: requests.Session,
    *,
    user_id: int,
    registry_id: int,
    public_key: str,
    app_installation_id: str,
    session_token: str,
    timeout: float | tuple[float, float],
    user_agent: str = USER_AGENT,
    lang: str | None = DEFAULT_LANG,
) -> list[Any]:
    """Query /registry-entry if the anonymous session has access; ignore 400-405."""
    resolved_lang = normalize_lang(lang)
    entry_url = f"{BASE_URL}/v1/user/{user_id}/registry/{registry_id}/registry-entry"
    try:
        payload = _request_json(
            session,
            "GET",
            entry_url,
            headers=_build_headers(
                app_installation_id,
                session_token=session_token,
                user_agent=user_agent,
            ),
            timeout=timeout,
            params={
                "count": REGISTRY_ENTRY_PAGE_SIZE,
                "public_identifier_token": public_key,
            },
            lang=resolved_lang,
        )
    except TricountAPIError as exc:
        if exc.status_code in _OPTIONAL_PAGINATION_IGNORED_STATUSES:
            return []
        raise

    collected: list[Any] = []
    visited_urls: set[str] = {entry_url}

    def _extract_page_items(page_data: dict[str, Any]) -> list[Any]:
        items: list[Any] = []
        for item in page_data.get("Response", []):
            if isinstance(item, dict) and "RegistryEntry" in item:
                items.append(item)
        return items

    collected.extend(_extract_page_items(payload))
    pagination = payload.get("Pagination")
    next_older = (
        pagination.get("older_url") if isinstance(pagination, dict) else None
    )
    pages_fetched = 1

    while isinstance(next_older, str) and next_older.strip():
        if pages_fetched >= MAX_PAGINATION_PAGES:
            break
        next_url = urljoin(BASE_URL, next_older.strip())
        if next_url in visited_urls:
            break
        visited_urls.add(next_url)
        pages_fetched += 1

        page_payload = _request_json(
            session,
            "GET",
            next_url,
            headers=_build_headers(
                app_installation_id,
                session_token=session_token,
                user_agent=user_agent,
            ),
            timeout=timeout,
            lang=resolved_lang,
        )
        collected.extend(_extract_page_items(page_payload))
        page_pagination = page_payload.get("Pagination")
        next_older = (
            page_pagination.get("older_url")
            if isinstance(page_pagination, dict)
            else None
        )

    return collected


def fetch_tricount_data(
    url_or_key: str,
    output_path: Path = DEFAULT_OUTPUT_PATH,
    *,
    timeout: float | tuple[float, float] = DEFAULT_TIMEOUT,
    user_agent: str | None = None,
    lang: str | None = DEFAULT_LANG,
) -> dict[str, Any]:
    """Download raw JSON for a public Tricount and save it to output_path."""
    resolved_lang = normalize_lang(lang)
    public_key = extract_public_key(url_or_key, lang=resolved_lang)
    target_path = Path(output_path)
    app_installation_id = str(uuid.uuid4())

    with requests.Session() as session:
        session_token, user_id, accepted_user_agent = _create_anonymous_session(
            session,
            app_installation_id,
            timeout,
            user_agent=user_agent,
            lang=resolved_lang,
        )
        raw_data = _fetch_registry_with_pagination(
            session,
            user_id=user_id,
            public_key=public_key,
            app_installation_id=app_installation_id,
            session_token=session_token,
            timeout=timeout,
            user_agent=accepted_user_agent,
            lang=resolved_lang,
        )

    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(
        json.dumps(raw_data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return raw_data


def _collect_key_types(
    items: list[Any],
    *,
    max_depth: int = 3,
    depth: int = 0,
) -> dict[str, Any]:
    """Summarize keys and types found in a list of objects without exposing values."""
    if depth >= max_depth:
        return {}

    summary: dict[str, dict[str, Any]] = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        for key, value in item.items():
            entry = summary.setdefault(key, {"types": set(), "nested_items": []})
            entry["types"].add(type(value).__name__)
            if isinstance(value, dict):
                entry["nested_items"].append(value)
            elif isinstance(value, list):
                dict_elements = [el for el in value if isinstance(el, dict)]
                if dict_elements:
                    entry["nested_items"].extend(dict_elements)
                elif value:
                    elem_types = sorted({type(el).__name__ for el in value})
                    entry["types"].add(f"list[{', '.join(elem_types)}]")

    formatted: dict[str, Any] = {}
    for key in sorted(summary):
        types_sorted = sorted(summary[key]["types"])
        nested = summary[key]["nested_items"]
        if nested and depth + 1 < max_depth:
            formatted[key] = {
                "types": types_sorted,
                "fields": _collect_key_types(
                    nested,
                    max_depth=max_depth,
                    depth=depth + 1,
                ),
            }
        else:
            formatted[key] = types_sorted
    return formatted


def _collect_safe_categoricals_and_dates(
    node: Any,
    path_prefix: str,
    categoricals: dict[str, set[str]],
    date_stats: dict[str, dict[str, Any]],
) -> None:
    """Traverse objects collecting only whitelisted categorical values and date patterns."""
    if isinstance(node, list):
        for item in node:
            _collect_safe_categoricals_and_dates(
                item,
                f"{path_prefix}[]",
                categoricals,
                date_stats,
            )
        return

    if not isinstance(node, dict):
        return

    for key, value in node.items():
        current_path = f"{path_prefix}.{key}" if path_prefix else key
        lower_key = key.lower()

        if lower_key in _SAFE_CATEGORICAL_FIELDS and value is not None:
            if isinstance(value, (str, int, float, bool)):
                categoricals.setdefault(current_path, set()).add(str(value))

        if any(marker in lower_key for marker in _DATE_KEY_MARKERS):
            stat = date_stats.setdefault(
                current_path,
                {"non_null_count": 0, "patterns": set(), "years": set()},
            )
            if isinstance(value, str) and value.strip():
                stat["non_null_count"] += 1
                masked = re.sub(r"\d", "0", value.strip())
                stat["patterns"].add(masked)
                for match in _YEAR_RE.findall(value):
                    stat["years"].add(int(match))

        if isinstance(value, (dict, list)):
            _collect_safe_categoricals_and_dates(
                value,
                current_path,
                categoricals,
                date_stats,
            )


def summarize_schema(raw_data: dict[str, Any]) -> dict[str, Any]:
    """Generate an anonymized summary of the Tricount JSON schema for validation."""
    registry = _find_registry_object(raw_data) or {}
    memberships = registry.get("memberships")
    if not isinstance(memberships, list):
        memberships = []
    entries = registry.get("all_registry_entry")
    if not isinstance(entries, list):
        entries = []

    categoricals: dict[str, set[str]] = {}
    date_stats: dict[str, dict[str, Any]] = {}

    _collect_safe_categoricals_and_dates(
        registry,
        "Registry",
        categoricals,
        date_stats,
    )

    formatted_dates: dict[str, Any] = {}
    for field_path, stat in sorted(date_stats.items()):
        years = sorted(stat["years"])
        formatted_dates[field_path] = {
            "non_null_count": stat["non_null_count"],
            "patterns": sorted(stat["patterns"]),
            "year_range": [years[0], years[-1]] if years else None,
        }

    pagination = raw_data.get("Pagination")
    pagination_summary = (
        {
            key: (value is not None)
            for key, value in pagination.items()
        }
        if isinstance(pagination, dict)
        else None
    )

    registry_currency = registry.get("currency")
    return {
        "top_level_keys": sorted(raw_data.keys()),
        "pagination_has_values": pagination_summary,
        "registry_keys": sorted(registry.keys()),
        "currency": registry_currency if isinstance(registry_currency, str) else None,
        "membership_count": len(memberships),
        "entry_count": len(entries),
        "membership_schema": _collect_key_types(memberships, max_depth=3),
        "entry_schema": _collect_key_types(entries, max_depth=3),
        "safe_categorical_values": {
            k: sorted(v) for k, v in sorted(categoricals.items())
        },
        "date_fields": formatted_dates,
    }


def _build_arg_parser(lang: str | None = DEFAULT_LANG) -> argparse.ArgumentParser:
    resolved_lang = normalize_lang(lang)
    parser = argparse.ArgumentParser(
        description=_msg(resolved_lang, "cli_desc")
    )
    parser.add_argument(
        "url_or_key",
        nargs="?",
        help=_msg(resolved_lang, "help_url_or_key"),
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help=_msg(resolved_lang, "help_output", default=DEFAULT_OUTPUT_PATH),
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=30.0,
        help=_msg(resolved_lang, "help_timeout"),
    )
    parser.add_argument(
        "--user-agent",
        default=None,
        help=_msg(resolved_lang, "help_user_agent"),
    )
    parser.add_argument(
        "--inspect",
        action="store_true",
        help=_msg(resolved_lang, "help_inspect"),
    )
    parser.add_argument(
        "--inspect-only",
        action="store_true",
        help=_msg(resolved_lang, "help_inspect_only"),
    )
    parser.add_argument(
        "--lang",
        choices=SUPPORTED_LANGUAGES,
        default=DEFAULT_LANG,
        help=_msg(resolved_lang, "help_lang"),
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for fetch_tricount."""
    detected_lang = _detect_cli_lang(argv)
    parser = _build_arg_parser(lang=detected_lang)
    args = parser.parse_args(argv)
    resolved_lang = normalize_lang(args.lang)

    if args.inspect_only:
        if not args.output.exists():
            print(
                _msg(resolved_lang, "inspect_missing_file", path=args.output),
                file=sys.stderr,
            )
            return 1
        try:
            raw_data = json.loads(args.output.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            print(
                _msg(resolved_lang, "inspect_read_error", path=args.output, exc=exc),
                file=sys.stderr,
            )
            return 1
        print(json.dumps(summarize_schema(raw_data), indent=2, ensure_ascii=False))
        return 0

    if not args.url_or_key:
        parser.error(_msg(resolved_lang, "missing_url_arg"))

    try:
        raw_data = fetch_tricount_data(
            args.url_or_key,
            args.output,
            timeout=(10.0, args.timeout),
            user_agent=args.user_agent,
            lang=resolved_lang,
        )
    except (ValueError, TricountFetchError) as exc:
        print(_msg(resolved_lang, "error_prefix", exc=exc), file=sys.stderr)
        return 1

    registry = _find_registry_object(raw_data) or {}
    currency = registry.get("currency") or "?"
    memberships = registry.get("memberships")
    entries = registry.get("all_registry_entry")
    member_count = len(memberships) if isinstance(memberships, list) else 0
    entry_count = len(entries) if isinstance(entries, list) else 0

    print(
        _msg(
            resolved_lang,
            "saved_summary",
            path=args.output,
            currency=currency,
            members=member_count,
            entries=entry_count,
        )
    )
    if args.inspect:
        print(json.dumps(summarize_schema(raw_data), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
