"""Self-contained HTML renderer and theme-plugin loader for Tricount Wrapped reports."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from src import __version__
from src.analytics import format_currency
from src.i18n import DEFAULT_LANG, Language, normalize_lang

DEFAULT_TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
DEFAULT_OUTPUT_PATH = Path("output/tricount_wrapped.html")
DEFAULT_THEME = "2026-op-art"

THEME_MANIFEST_FILENAME = "theme.json"
DEFAULT_THEME_TEMPLATE = "slides.html"
DEFAULT_THEME_CSS = "theme.css"
DEFAULT_THEME_JS = "theme.js"
SHELL_CSS_FILENAME = "shell.css"
PLAYER_JS_FILENAME = "player.js"
SHELL_I18N_FILENAME = "i18n.json"

# Minimal Contract #5 fallback used when templates/i18n.json is absent (e.g., synthetic theme tests).
_DEFAULT_SHELL_I18N: dict[Language, dict[str, Any]] = {
    "es": {
        "story_carousel": "carrusel de historias",
        "wrapped_summary": "Resumen Tricount Wrapped",
        "story_progress": "Progreso de historias",
        "prev_story": "Historia anterior",
        "prev_title": "Anterior (←)",
        "next_story": "Siguiente historia",
        "next_title": "Siguiente (→)",
        "pause_playback": "Pausar reproducción",
        "resume_playback": "Reanudar reproducción",
        "pause_title": "Pausar / Reanudar (Espacio)",
        "enable_sound": "Activar sonido",
        "mute_sound": "Silenciar sonido",
        "sound_title": "Sonido (M)",
        "chapter_index": "Índice de capítulos",
        "chapters_title": "Capítulos",
        "paused_badge": "EN PAUSA",
        "story_index": "Índice de historias",
        "index_kicker": "ÍNDICE",
        "close_index": "Cerrar índice",
        "close_index_btn": "Cerrar ×",
        "default_download_png": "Guardar resumen PNG",
        "share_png_aria": "Compartir imagen PNG",
        "share_title": "Compartir",
        "share_btn": "Compartir",
        "share_img_aria": "Compartir imagen",
        "copy_png_aria": "Copiar imagen PNG al portapapeles",
        "copy_btn": "Copiar",
        "copy_img_aria": "Copiar imagen al portapapeles",
        "replay_title": "Volver al principio",
        "replay_btn": "Repetir",
        "hint_navigate": "← → Navegar",
        "hint_pause": "Espacio / P Pausa",
        "hint_sound": "M Sonido",
        "hint_index": "C Índice",
        "chapter_story_singular": "Historia",
        "chapter_story_plural": "Historias",
        "chapter_story_prefix": "Historia",
        "chapter_current": "Actual",
        "chapter_go": "Ir",
        "group_fallback": "El grupo",
        "join_and": " y ",
        "month_short": ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"],
        "cal_title_prefix": "Mapa diario de",
        "cal_active_day_singular": "día activo",
        "cal_active_day_plural": "días activos",
        "cal_active_total_suffix": "en total",
        "cal_aria_prefix": "Calendario anual de gastos",
        "cal_expense_singular": "gasto",
        "cal_expense_plural": "gastos",
        "cal_in_streak_suffix": "· en tu racha récord",
        "persona_kicker": "PERSONALIDAD FINANCIERA",
        "persona_fallback_title": "Vuestro Estilo Tricount",
        "persona_code_aria": "Código financiero",
    },
    "en": {
        "story_carousel": "story carousel",
        "wrapped_summary": "Tricount Wrapped summary",
        "story_progress": "Story progress",
        "prev_story": "Previous story",
        "prev_title": "Previous (←)",
        "next_story": "Next story",
        "next_title": "Next (→)",
        "pause_playback": "Pause playback",
        "resume_playback": "Resume playback",
        "pause_title": "Pause / Resume (Space)",
        "enable_sound": "Enable sound",
        "mute_sound": "Mute sound",
        "sound_title": "Sound (M)",
        "chapter_index": "Chapter index",
        "chapters_title": "Chapters",
        "paused_badge": "PAUSED",
        "story_index": "Story index",
        "index_kicker": "INDEX",
        "close_index": "Close index",
        "close_index_btn": "Close ×",
        "default_download_png": "Save summary PNG",
        "share_png_aria": "Share PNG image",
        "share_title": "Share",
        "share_btn": "Share",
        "share_img_aria": "Share image",
        "copy_png_aria": "Copy PNG image to clipboard",
        "copy_btn": "Copy",
        "copy_img_aria": "Copy image to clipboard",
        "replay_title": "Back to start",
        "replay_btn": "Replay",
        "hint_navigate": "← → Navigate",
        "hint_pause": "Space / P Pause",
        "hint_sound": "M Sound",
        "hint_index": "C Index",
        "chapter_story_singular": "Story",
        "chapter_story_plural": "Stories",
        "chapter_story_prefix": "Story",
        "chapter_current": "Current",
        "chapter_go": "Go",
        "group_fallback": "The group",
        "join_and": " and ",
        "month_short": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        "cal_title_prefix": "Daily map for",
        "cal_active_day_singular": "active day",
        "cal_active_day_plural": "active days",
        "cal_active_total_suffix": "total",
        "cal_aria_prefix": "Annual expense calendar",
        "cal_expense_singular": "expense",
        "cal_expense_plural": "expenses",
        "cal_in_streak_suffix": "· in your record streak",
        "persona_kicker": "FINANCIAL PERSONALITY",
        "persona_fallback_title": "Your Tricount Style",
        "persona_code_aria": "Financial code",
    },
}

# Legacy vendor load order kept for flat-directory fallback templates.
VENDOR_JS_FILES: tuple[str, ...] = (
    "gsap.min.js",
    "SplitText.min.js",
    "DrawSVGPlugin.min.js",
    "CustomEase.min.js",
)


@dataclass(frozen=True)
class ThemeManifest:
    """Metadata and asset entrypoints declared by a theme's ``theme.json``."""

    id: str
    name: str
    year: int | None
    description: str
    template: str
    css: str
    js: str
    vendor_js: tuple[str, ...]
    directory: Path
    description_i18n: dict[str, str] = field(default_factory=dict)

    def get_description(self, lang: str | None = DEFAULT_LANG) -> str:
        """Return the localized theme description with fallback to ``description``."""
        resolved_lang = normalize_lang(lang)
        localized = self.description_i18n.get(resolved_lang)
        if localized:
            return localized
        return self.description


def _resolve_within_directory(
    base_dir: Path,
    relative_path: str,
    *,
    field_name: str,
) -> Path:
    """Resolve a relative asset path while preventing directory traversal."""
    cleaned = relative_path.strip()
    candidate_rel = Path(cleaned)
    if not cleaned or candidate_rel.is_absolute():
        raise ValueError(f"Invalid relative path for '{field_name}': {relative_path!r}")

    resolved_base = base_dir.resolve()
    resolved_target = (resolved_base / candidate_rel).resolve()
    if not resolved_target.is_relative_to(resolved_base):
        raise ValueError(
            f"Path traversal is not allowed for '{field_name}': {relative_path!r}"
        )
    return resolved_target


def _parse_i18n_string_map(
    raw_value: Any,
    *,
    manifest_path: Path,
    field_name: str,
) -> dict[str, str]:
    """Validate a JSON object mapping locale codes to strings."""
    if not isinstance(raw_value, dict):
        raise ValueError(
            f"Theme manifest '{manifest_path}' field '{field_name}' must be a JSON object of strings."
        )
    parsed: dict[str, str] = {}
    for key, val in raw_value.items():
        if not isinstance(key, str) or not key.strip() or not isinstance(val, str):
            raise ValueError(
                f"Theme manifest '{manifest_path}' field '{field_name}' must map string locale codes to strings."
            )
        cleaned_val = val.strip()
        if cleaned_val:
            parsed[key.strip().lower()] = cleaned_val
    return parsed


def _parse_theme_manifest(theme_dir: Path) -> ThemeManifest:
    """Read and validate a theme directory's ``theme.json`` manifest."""
    manifest_path = theme_dir / THEME_MANIFEST_FILENAME
    raw_text = manifest_path.read_text(encoding="utf-8")
    try:
        raw = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in theme manifest '{manifest_path}': {exc}") from exc

    if not isinstance(raw, dict):
        raise ValueError(f"Theme manifest '{manifest_path}' must contain a JSON object.")

    dir_id = theme_dir.name
    raw_id = raw.get("id", dir_id)
    if not isinstance(raw_id, str) or not raw_id.strip():
        raise ValueError(f"Theme manifest '{manifest_path}' must define a non-empty string 'id'.")
    theme_id = raw_id.strip()
    if theme_id != dir_id:
        raise ValueError(
            f"Theme manifest '{manifest_path}' id {theme_id!r} does not match directory {dir_id!r}."
        )

    raw_name = raw.get("name")
    if not isinstance(raw_name, str) or not raw_name.strip():
        raise ValueError(f"Theme manifest '{manifest_path}' must define a non-empty string 'name'.")
    name = raw_name.strip()

    raw_year = raw.get("year")
    if raw_year is None:
        year: int | None = None
    elif isinstance(raw_year, bool) or not isinstance(raw_year, int):
        raise ValueError(f"Theme manifest '{manifest_path}' field 'year' must be an integer or null.")
    else:
        year = raw_year

    description_i18n: dict[str, str] = {}
    raw_description = raw.get("description", "")
    if raw_description is None:
        description = ""
    elif isinstance(raw_description, str):
        description = raw_description.strip()
    elif isinstance(raw_description, dict):
        description_i18n.update(
            _parse_i18n_string_map(
                raw_description,
                manifest_path=manifest_path,
                field_name="description",
            )
        )
        description = description_i18n.get(DEFAULT_LANG) or next(
            iter(description_i18n.values()),
            "",
        )
    else:
        raise ValueError(
            f"Theme manifest '{manifest_path}' field 'description' must be a string or object of strings."
        )

    raw_description_i18n = raw.get("description_i18n")
    if raw_description_i18n is not None:
        description_i18n.update(
            _parse_i18n_string_map(
                raw_description_i18n,
                manifest_path=manifest_path,
                field_name="description_i18n",
            )
        )
        if not description:
            description = description_i18n.get(DEFAULT_LANG) or next(
                iter(description_i18n.values()),
                "",
            )

    raw_template = raw.get("template", DEFAULT_THEME_TEMPLATE)
    if not isinstance(raw_template, str) or not raw_template.strip():
        raise ValueError(
            f"Theme manifest '{manifest_path}' field 'template' must be a non-empty string."
        )
    template = raw_template.strip()
    _resolve_within_directory(theme_dir, template, field_name="template")

    if "css" not in raw:
        css = DEFAULT_THEME_CSS
    elif raw["css"] is None:
        css = ""
    elif isinstance(raw["css"], str):
        css = raw["css"].strip()
    else:
        raise ValueError(f"Theme manifest '{manifest_path}' field 'css' must be a string or null.")
    if css:
        _resolve_within_directory(theme_dir, css, field_name="css")

    if "js" not in raw:
        js = DEFAULT_THEME_JS
    elif raw["js"] is None:
        js = ""
    elif isinstance(raw["js"], str):
        js = raw["js"].strip()
    else:
        raise ValueError(f"Theme manifest '{manifest_path}' field 'js' must be a string or null.")
    if js:
        _resolve_within_directory(theme_dir, js, field_name="js")

    raw_vendor = raw.get("vendor_js", [])
    if raw_vendor is None:
        vendor_list: list[str] = []
    elif isinstance(raw_vendor, list):
        vendor_list = []
        for entry in raw_vendor:
            if not isinstance(entry, str) or not entry.strip():
                raise ValueError(
                    f"Theme manifest '{manifest_path}' field 'vendor_js' must contain non-empty strings."
                )
            cleaned_entry = entry.strip()
            # Ensure vendor paths stay relative filenames without parent traversal.
            _resolve_within_directory(theme_dir, cleaned_entry, field_name="vendor_js")
            vendor_list.append(cleaned_entry)
    else:
        raise ValueError(
            f"Theme manifest '{manifest_path}' field 'vendor_js' must be a list of strings."
        )

    return ThemeManifest(
        id=theme_id,
        name=name,
        year=year,
        description=description,
        description_i18n=description_i18n,
        template=template,
        css=css,
        js=js,
        vendor_js=tuple(vendor_list),
        directory=theme_dir.resolve(),
    )


def list_available_themes(
    templates_dir: Path = DEFAULT_TEMPLATES_DIR,
) -> tuple[ThemeManifest, ...]:
    """Discover and return all valid themes under ``<templates_dir>/themes/``."""
    themes_dir = Path(templates_dir) / "themes"
    if not themes_dir.is_dir():
        return ()

    manifests: list[ThemeManifest] = []
    for entry in sorted(themes_dir.iterdir(), key=lambda p: p.name):
        if not entry.is_dir():
            continue
        if not (entry / THEME_MANIFEST_FILENAME).is_file():
            continue
        manifests.append(_parse_theme_manifest(entry))
    return tuple(manifests)


def load_theme_manifest(
    theme_id: str,
    templates_dir: Path = DEFAULT_TEMPLATES_DIR,
) -> ThemeManifest:
    """Load a theme manifest by ID, raising a clear ValueError if unknown."""
    templates_path = Path(templates_dir)
    themes_dir = templates_path / "themes"

    cleaned_id = theme_id.strip() if isinstance(theme_id, str) else ""
    is_simple_id = (
        bool(cleaned_id)
        and "/" not in cleaned_id
        and "\\" not in cleaned_id
        and cleaned_id not in {".", ".."}
    )

    if is_simple_id and themes_dir.is_dir():
        theme_dir = themes_dir / cleaned_id
        if theme_dir.is_dir() and (theme_dir / THEME_MANIFEST_FILENAME).is_file():
            return _parse_theme_manifest(theme_dir)

    available_ids = [item.id for item in list_available_themes(templates_path)]
    if available_ids:
        available_text = ", ".join(available_ids)
        raise ValueError(
            f"Unknown theme {theme_id!r}. Available themes: {available_text}."
        )
    raise ValueError(
        f"Unknown theme {theme_id!r}. No themes found in '{themes_dir}'."
    )


def _load_vendor_js(
    templates_path: Path,
    vendor_files: Sequence[str] = VENDOR_JS_FILES,
) -> str:
    """Read requested vendored offline JS libraries from ``templates/vendor`` in order."""
    if not vendor_files:
        return ""
    vendor_dir = templates_path / "vendor"
    if not vendor_dir.is_dir():
        return ""

    chunks: list[str] = []
    for filename in vendor_files:
        file_path = _resolve_within_directory(vendor_dir, filename, field_name="vendor_js")
        if file_path.is_file():
            chunks.append(file_path.read_text(encoding="utf-8"))
    return "\n;\n".join(chunks)


def _read_optional_theme_asset(
    theme_dir: Path,
    relative_path: str,
    *,
    default_filename: str,
    field_name: str,
) -> str:
    """Read a theme CSS/JS asset; allow omitting untouched default files."""
    if not relative_path:
        return ""
    asset_path = _resolve_within_directory(theme_dir, relative_path, field_name=field_name)
    if asset_path.is_file():
        return asset_path.read_text(encoding="utf-8")
    if relative_path == default_filename:
        return ""
    raise FileNotFoundError(f"Theme asset '{relative_path}' not found at '{asset_path}'.")


def _coerce_report_dict(report: Any) -> dict[str, Any]:
    """Convert a WrappedReport instance or plain mapping into a JSON-serializable dict."""
    if hasattr(report, "to_dict") and callable(report.to_dict):
        report_dict = report.to_dict()
    else:
        report_dict = report

    if not isinstance(report_dict, dict):
        raise TypeError(
            "report must be a dict or an object exposing a to_dict() method."
        )
    return report_dict


def _serialize_report_json(report_dict: dict[str, Any]) -> str:
    """Serialize report data to JSON escaped for safe inline <script> embedding."""
    raw_json = json.dumps(report_dict, ensure_ascii=False)
    # Escape closing script sequences and HTML comment openers while preserving valid JSON.
    return raw_json.replace("</", "<\\/").replace("<!--", "\\u003c!--")


def _build_report_title(report_dict: dict[str, Any]) -> str:
    """Build the HTML <title> text from report metadata."""
    meta = report_dict.get("meta")
    if not isinstance(meta, dict):
        return "Tricount Wrapped"

    title = str(meta.get("title") or "Tricount").strip() or "Tricount"
    period_label = str(meta.get("period_label") or "").strip()
    if period_label:
        return f"{title} · Tricount Wrapped {period_label}"
    return f"{title} · Tricount Wrapped"


def _load_shell_i18n(templates_path: Path, lang: Language) -> dict[str, Any]:
    """Load shared shell UI translations from ``templates/i18n.json`` with safe defaults."""
    defaults = dict(_DEFAULT_SHELL_I18N[lang])
    i18n_path = templates_path / SHELL_I18N_FILENAME
    if not i18n_path.is_file():
        return defaults

    try:
        raw = json.loads(i18n_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in shell i18n file '{i18n_path}': {exc}") from exc

    if not isinstance(raw, dict):
        raise ValueError(f"Shell i18n file '{i18n_path}' must contain a JSON object.")

    locale_entries = raw.get(lang)
    if not isinstance(locale_entries, dict):
        raise ValueError(
            f"Shell i18n file '{i18n_path}' must define a JSON object for locale {lang!r}."
        )

    merged = dict(defaults)
    merged.update(locale_entries)
    return merged


def render_wrapped_html(
    report: Any,
    output_path: Path = DEFAULT_OUTPUT_PATH,
    *,
    templates_dir: Path = DEFAULT_TEMPLATES_DIR,
    theme: str = DEFAULT_THEME,
    app_version: str = __version__,
    lang: str | None = None,
) -> Path:
    """Render a self-contained HTML Wrapped story from a report object or dict.

    Supports both the modular theme-plugin layout (``templates/themes/<id>/``)
    and legacy flat template directories containing ``base.html``.

    Args:
        report: A WrappedReport instance (with ``to_dict()``) or a plain dict.
        output_path: Destination HTML file path.
        templates_dir: Root templates directory.
        theme: Theme ID under ``<templates_dir>/themes/`` (default: ``2026-op-art``).
        app_version: Project version string embedded in metadata and the footer.
        lang: Optional locale ('es' or 'en'). Defaults to ``meta.lang`` or 'es'.
            Raises ``ValueError`` if explicitly provided and mismatched with
            ``meta.lang`` so callers rebuild the report in the requested locale.

    Returns:
        The destination ``Path`` written on disk.
    """
    report_dict = _coerce_report_dict(report)
    meta = report_dict.get("meta")
    meta_lang = meta.get("lang") if isinstance(meta, dict) else None
    if lang is not None:
        resolved_lang = normalize_lang(lang)
        if meta_lang is not None and str(meta_lang).strip() != "":
            resolved_meta_lang = normalize_lang(str(meta_lang))
            if resolved_lang != resolved_meta_lang:
                raise ValueError(
                    f"Language mismatch: render_wrapped_html received lang={resolved_lang!r} "
                    f"but report meta.lang is {resolved_meta_lang!r}. "
                    f"Rebuild the report with build_wrapped_report(..., lang={resolved_lang!r}) "
                    "to avoid mixed-locale HTML output."
                )
    else:
        resolved_lang = normalize_lang(meta_lang or DEFAULT_LANG)
    currency = (
        str(meta.get("currency") or "EUR").strip().upper() or "EUR"
        if isinstance(meta, dict)
        else "EUR"
    )

    templates_path = Path(templates_dir)
    target_path = Path(output_path)
    report_json = _serialize_report_json(report_dict)
    report_title = _build_report_title(report_dict)
    shell_i18n = _load_shell_i18n(templates_path, resolved_lang)
    shell_i18n_json = _serialize_report_json(shell_i18n)
    zero_currency = format_currency(Decimal("0.00"), currency, lang=resolved_lang)

    themes_dir = templates_path / "themes"
    legacy_base = templates_path / "base.html"

    if themes_dir.is_dir():
        manifest = load_theme_manifest(theme, templates_dir=templates_path)

        shell_css_path = templates_path / SHELL_CSS_FILENAME
        shell_css = (
            shell_css_path.read_text(encoding="utf-8")
            if shell_css_path.is_file()
            else ""
        )
        theme_css = _read_optional_theme_asset(
            manifest.directory,
            manifest.css,
            default_filename=DEFAULT_THEME_CSS,
            field_name="css",
        )
        inline_css = "\n\n".join(part for part in (shell_css, theme_css) if part)

        inline_vendor_js = _load_vendor_js(templates_path, manifest.vendor_js)

        player_js_path = templates_path / PLAYER_JS_FILENAME
        inline_player_js = (
            player_js_path.read_text(encoding="utf-8")
            if player_js_path.is_file()
            else ""
        )
        inline_theme_js = _read_optional_theme_asset(
            manifest.directory,
            manifest.js,
            default_filename=DEFAULT_THEME_JS,
            field_name="js",
        )
        inline_js = "\n;\n".join(
            part for part in (inline_player_js, inline_theme_js) if part
        )

        env = Environment(
            loader=FileSystemLoader([str(manifest.directory), str(templates_path)]),
            autoescape=select_autoescape(["html"]),
        )
        template = env.get_template(manifest.template)
        rendered_html = template.render(
            report_title=report_title,
            app_version=app_version,
            theme_id=manifest.id,
            theme_name=manifest.name,
            lang=resolved_lang,
            t=shell_i18n,
            shell_i18n_json=shell_i18n_json,
            zero_currency=zero_currency,
            inline_css=inline_css,
            inline_vendor_js=inline_vendor_js,
            inline_player_js=inline_player_js,
            inline_theme_js=inline_theme_js,
            inline_js=inline_js,
            report_json=report_json,
        )
    elif legacy_base.is_file():
        env = Environment(
            loader=FileSystemLoader(str(templates_path)),
            autoescape=select_autoescape(["html"]),
        )
        template = env.get_template("base.html")

        inline_css = (templates_path / "styles.css").read_text(encoding="utf-8")
        inline_vendor_js = _load_vendor_js(templates_path, VENDOR_JS_FILES)
        inline_js = (templates_path / "app.js").read_text(encoding="utf-8")

        rendered_html = template.render(
            report_title=report_title,
            app_version=app_version,
            theme_id=theme,
            theme_name=theme,
            lang=resolved_lang,
            t=shell_i18n,
            shell_i18n_json=shell_i18n_json,
            zero_currency=zero_currency,
            inline_css=inline_css,
            inline_vendor_js=inline_vendor_js,
            inline_player_js="",
            inline_theme_js=inline_js,
            inline_js=inline_js,
            report_json=report_json,
        )
    else:
        raise FileNotFoundError(
            f"No 'themes/' directory or legacy 'base.html' found in '{templates_path}'."
        )

    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(rendered_html, encoding="utf-8")
    return target_path
