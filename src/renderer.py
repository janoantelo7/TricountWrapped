"""Self-contained HTML renderer and theme-plugin loader for Tricount Wrapped reports."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from src import __version__

DEFAULT_TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
DEFAULT_OUTPUT_PATH = Path("output/tricount_wrapped.html")
DEFAULT_THEME = "2026-op-art"

THEME_MANIFEST_FILENAME = "theme.json"
DEFAULT_THEME_TEMPLATE = "slides.html"
DEFAULT_THEME_CSS = "theme.css"
DEFAULT_THEME_JS = "theme.js"
SHELL_CSS_FILENAME = "shell.css"
PLAYER_JS_FILENAME = "player.js"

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

    raw_description = raw.get("description", "")
    if raw_description is None:
        description = ""
    elif not isinstance(raw_description, str):
        raise ValueError(f"Theme manifest '{manifest_path}' field 'description' must be a string.")
    else:
        description = raw_description.strip()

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


def render_wrapped_html(
    report: Any,
    output_path: Path = DEFAULT_OUTPUT_PATH,
    *,
    templates_dir: Path = DEFAULT_TEMPLATES_DIR,
    theme: str = DEFAULT_THEME,
    app_version: str = __version__,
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

    Returns:
        The destination ``Path`` written on disk.
    """
    report_dict = _coerce_report_dict(report)
    templates_path = Path(templates_dir)
    target_path = Path(output_path)
    report_json = _serialize_report_json(report_dict)
    report_title = _build_report_title(report_dict)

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
