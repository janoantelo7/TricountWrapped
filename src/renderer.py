"""Self-contained HTML renderer for Tricount Wrapped reports."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from src import __version__

DEFAULT_TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
DEFAULT_OUTPUT_PATH = Path("output/tricount_wrapped.html")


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
    app_version: str = __version__,
) -> Path:
    """Render a self-contained HTML Wrapped story from a report object or dict.

    Args:
        report: A WrappedReport instance (with ``to_dict()``) or a plain dict.
        output_path: Destination HTML file path.
        templates_dir: Directory containing ``base.html``, ``styles.css``, and ``app.js``.
        app_version: Project version string embedded in metadata and the receipt footer.

    Returns:
        The destination ``Path`` written on disk.
    """
    report_dict = _coerce_report_dict(report)
    templates_path = Path(templates_dir)
    target_path = Path(output_path)

    env = Environment(
        loader=FileSystemLoader(str(templates_path)),
        autoescape=select_autoescape(["html"]),
    )
    template = env.get_template("base.html")

    inline_css = (templates_path / "styles.css").read_text(encoding="utf-8")
    inline_js = (templates_path / "app.js").read_text(encoding="utf-8")
    report_json = _serialize_report_json(report_dict)
    report_title = _build_report_title(report_dict)

    rendered_html = template.render(
        report_title=report_title,
        inline_css=inline_css,
        inline_js=inline_js,
        report_json=report_json,
        app_version=app_version,
    )

    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(rendered_html, encoding="utf-8")
    return target_path
