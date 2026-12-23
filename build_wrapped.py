"""CLI entrypoint for building the self-contained Tricount Wrapped HTML report."""

from __future__ import annotations

import argparse
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Literal, TextIO

from src import __version__
from src.analytics import (
    EmptyPeriodError,
    ExclusionsSummary,
    build_wrapped_report,
    format_currency,
    load_aliases,
)
from src.fetch_tricount import TricountFetchError, fetch_tricount_data
from src.i18n import DEFAULT_LANG, SUPPORTED_LANGUAGES, Language, normalize_lang
from src.mock_data import generate_mock_tricount
from src.models import (
    SkippedEntry,
    TricountData,
    get_skip_reason_description,
    load_tricount_json,
)
from src.renderer import (
    DEFAULT_THEME,
    list_available_themes,
    render_wrapped_html,
)

DEFAULT_INPUT_PATH = Path("data/raw_tricount.json")
DEFAULT_OUTPUT_PATH = Path("output/tricount_wrapped.html")
_MAX_PARSE_WARNINGS_DISPLAYED = 10

_CLI_MESSAGES: dict[Language, dict[str, str]] = {
    "es": {
        "desc": "Genera una historia HTML autocontenida de Tricount Wrapped.",
        "help_url": "URL pública compartida de Tricount para descargar antes de generar el informe.",
        "help_key": "Clave pública de Tricount para descargar antes de generar el informe.",
        "help_input": "Ruta al JSON crudo de Tricount (por defecto: {default}).",
        "help_year": "Año objetivo (ej. 2026) o 'all' para todo el histórico (por defecto: año actual).",
        "help_aliases": "Ruta opcional a un JSON de alias para normalizar categorías personalizadas.",
        "help_mock": "Genera gastos compartidos simulados sin llamar a la API ni leer --input.",
        "help_mock_participants": "Número de participantes en modo --mock (por defecto: 2; ej. 3 para demo grupal).",
        "help_output": "Ruta de salida del archivo HTML (por defecto: {default}).",
        "help_theme": "ID del tema en templates/themes/ para renderizar la historia (por defecto: {default}).",
        "help_list_themes": "Lista los temas disponibles en templates/themes/ y sale sin cargar datos.",
        "help_lang": "Idioma del informe Wrapped y la salida CLI: es o en (por defecto: es).",
        "invalid_year_format": "Valor inválido para --year: {raw!r}. Se esperaba un año entero (ej. 2026) o 'all'.",
        "invalid_year_positive": "Valor inválido para --year: {raw!r}. Se esperaba un año entero positivo o 'all'.",
        "mock_with_remote": "--mock no puede usarse junto con --url o --key.",
        "input_not_found": (
            "No se encontró el JSON crudo de Tricount en '{path}'. "
            "Usa --url / --key para descargarlo o --mock para generar datos de ejemplo."
        ),
        "aliases_not_found": "No se encontró el archivo de alias en '{path}'.",
        "parse_warning": "Aviso: entrada #{num}{id_suffix} omitida al parsear ({reason}).",
        "parse_warning_more_one": "entrada inválida más omitida",
        "parse_warning_more_many": "entradas inválidas más omitidas",
        "parse_warning_more": "Aviso: ... y {count} {noun} al parsear.",
        "exclusions_header": "Resumen de entradas excluidas ({total}):",
        "themes_empty": "No se encontraron temas disponibles en templates/themes/.",
        "themes_header": "Temas disponibles:",
        "theme_default_tag": " [por defecto]",
        "error_prefix": "Error: {exc}",
        "report_created": (
            "Informe Wrapped creado: {path} | "
            "Tema: {theme} | "
            "Título: {title} | "
            "Periodo: {period} | "
            "Gastos: {count} | "
            "Total: {total}"
        ),
    },
    "en": {
        "desc": "Build a self-contained Tricount Wrapped HTML story.",
        "help_url": "Public Tricount share URL to fetch before building the report.",
        "help_key": "Public Tricount identifier key to fetch before building the report.",
        "help_input": "Path to raw Tricount JSON (default: {default}).",
        "help_year": "Target year (e.g. 2026) or 'all' for full history (default: current year).",
        "help_aliases": "Optional path to an aliases JSON file for normalizing custom expense categories.",
        "help_mock": "Generate deterministic mock shared expenses without calling the API or reading --input.",
        "help_mock_participants": "Number of participants to generate in --mock mode (default: 2; e.g. 3 for group demo).",
        "help_output": "Output HTML file path (default: {default}).",
        "help_theme": "Theme ID under templates/themes/ to render the Wrapped story (default: {default}).",
        "help_list_themes": "List available themes under templates/themes/ and exit without loading Tricount data.",
        "help_lang": "Language for the Wrapped report and CLI output: es or en (default: es).",
        "invalid_year_format": "Invalid --year value {raw!r}. Expected an integer year (e.g. 2026) or 'all'.",
        "invalid_year_positive": "Invalid --year value {raw!r}. Expected a positive integer year or 'all'.",
        "mock_with_remote": "--mock cannot be used together with --url or --key.",
        "input_not_found": (
            "Raw Tricount JSON file not found at '{path}'. "
            "Pass --url / --key to download it or use --mock to generate sample data."
        ),
        "aliases_not_found": "Aliases file not found at '{path}'.",
        "parse_warning": "Warning: entry #{num}{id_suffix} skipped while parsing ({reason}).",
        "parse_warning_more_one": "more invalid entry",
        "parse_warning_more_many": "more invalid entries",
        "parse_warning_more": "Warning: ... and {count} {noun} skipped while parsing.",
        "exclusions_header": "Excluded entries summary ({total}):",
        "themes_empty": "No available themes found in templates/themes/.",
        "themes_header": "Available themes:",
        "theme_default_tag": " [default]",
        "error_prefix": "Error: {exc}",
        "report_created": (
            "Wrapped report created: {path} | "
            "Theme: {theme} | "
            "Title: {title} | "
            "Period: {period} | "
            "Expenses: {count} | "
            "Total: {total}"
        ),
    },
}


def _cli_msg(lang: str | None, key: str, **kwargs: object) -> str:
    """Format a localized CLI message."""
    resolved = normalize_lang(lang)
    template = _CLI_MESSAGES[resolved][key]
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


def _parse_year(raw_year: str, *, lang: str | None = DEFAULT_LANG) -> int | Literal["all"]:
    """Parse the --year CLI option into an integer year or 'all'."""
    cleaned = raw_year.strip()
    if cleaned.lower() == "all":
        return "all"
    try:
        parsed = int(cleaned)
    except ValueError as exc:
        raise ValueError(
            _cli_msg(lang, "invalid_year_format", raw=raw_year)
        ) from exc
    if parsed <= 0:
        raise ValueError(
            _cli_msg(lang, "invalid_year_positive", raw=raw_year)
        )
    return parsed


def build_arg_parser(lang: str | None = DEFAULT_LANG) -> argparse.ArgumentParser:
    """Create and configure the CLI argument parser."""
    resolved_lang = normalize_lang(lang)
    parser = argparse.ArgumentParser(
        description=_cli_msg(resolved_lang, "desc")
    )
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version=f"tricount-wrapped {__version__}",
    )
    source_group = parser.add_mutually_exclusive_group()
    source_group.add_argument(
        "--url",
        help=_cli_msg(resolved_lang, "help_url"),
    )
    source_group.add_argument(
        "--key",
        help=_cli_msg(resolved_lang, "help_key"),
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT_PATH,
        help=_cli_msg(resolved_lang, "help_input", default=DEFAULT_INPUT_PATH),
    )
    parser.add_argument(
        "--year",
        type=str,
        default=str(date.today().year),
        help=_cli_msg(resolved_lang, "help_year"),
    )
    parser.add_argument(
        "--aliases",
        type=Path,
        default=None,
        help=_cli_msg(resolved_lang, "help_aliases"),
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help=_cli_msg(resolved_lang, "help_mock"),
    )
    parser.add_argument(
        "--mock-participants",
        type=int,
        default=2,
        help=_cli_msg(resolved_lang, "help_mock_participants"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help=_cli_msg(resolved_lang, "help_output", default=DEFAULT_OUTPUT_PATH),
    )
    parser.add_argument(
        "--theme",
        type=str,
        default=DEFAULT_THEME,
        help=_cli_msg(resolved_lang, "help_theme", default=DEFAULT_THEME),
    )
    parser.add_argument(
        "--list-themes",
        action="store_true",
        help=_cli_msg(resolved_lang, "help_list_themes"),
    )
    parser.add_argument(
        "--lang",
        choices=SUPPORTED_LANGUAGES,
        default=DEFAULT_LANG,
        help=_cli_msg(resolved_lang, "help_lang"),
    )
    return parser


def _load_source_data(
    args: argparse.Namespace,
    parsed_year: int | Literal["all"],
    *,
    lang: str | None = DEFAULT_LANG,
) -> TricountData:
    """Fetch, load, or mock TricountData according to CLI options."""
    resolved_lang = normalize_lang(lang)
    url_or_key: str | None = args.url or args.key

    if args.mock:
        if url_or_key is not None:
            raise ValueError(_cli_msg(resolved_lang, "mock_with_remote"))
        mock_year = None if parsed_year == "all" else parsed_year
        return generate_mock_tricount(
            year=mock_year,
            participants_count=args.mock_participants,
            lang=resolved_lang,
        )

    if url_or_key is not None:
        fetch_tricount_data(url_or_key, args.input, lang=resolved_lang)

    if not args.input.is_file():
        raise FileNotFoundError(
            _cli_msg(resolved_lang, "input_not_found", path=args.input)
        )

    return load_tricount_json(args.input, lang=resolved_lang)


def _print_parse_warnings(
    skipped_entries: tuple[SkippedEntry, ...],
    *,
    lang: str | None = DEFAULT_LANG,
    stream: TextIO = sys.stderr,
) -> None:
    """Print privacy-safe localized warnings for malformed entries skipped during parsing."""
    if not skipped_entries:
        return

    resolved_lang = normalize_lang(lang)
    for item in skipped_entries[:_MAX_PARSE_WARNINGS_DISPLAYED]:
        reason_text = get_skip_reason_description(
            item.reason,
            lang=resolved_lang,
            fallback=item.detail,
        )
        id_suffix = f" (id={item.entry_id})" if item.entry_id else ""
        print(
            _cli_msg(
                resolved_lang,
                "parse_warning",
                num=item.index + 1,
                id_suffix=id_suffix,
                reason=reason_text,
            ),
            file=stream,
        )

    remaining = len(skipped_entries) - _MAX_PARSE_WARNINGS_DISPLAYED
    if remaining > 0:
        noun = _cli_msg(
            resolved_lang,
            "parse_warning_more_one" if remaining == 1 else "parse_warning_more_many",
        )
        print(
            _cli_msg(resolved_lang, "parse_warning_more", count=remaining, noun=noun),
            file=stream,
        )


def _print_exclusions_summary(
    exclusions: ExclusionsSummary | None,
    *,
    lang: str | None = DEFAULT_LANG,
    stream: TextIO = sys.stdout,
) -> None:
    """Print a localized breakdown of excluded entries grouped by reason."""
    if exclusions is None or exclusions.total_excluded <= 0:
        return

    resolved_lang = normalize_lang(lang)
    print(
        _cli_msg(resolved_lang, "exclusions_header", total=exclusions.total_excluded),
        file=stream,
    )
    for stat in exclusions.by_reason:
        print(f"  - {stat.label}: {stat.count}", file=stream)


def _print_available_themes(
    *,
    lang: str | None = DEFAULT_LANG,
    stream: TextIO = sys.stdout,
) -> None:
    """Print available theme plugins discovered under templates/themes/."""
    resolved_lang = normalize_lang(lang)
    themes = list_available_themes()
    if not themes:
        print(
            _cli_msg(resolved_lang, "themes_empty"),
            file=stream,
        )
        return

    print(_cli_msg(resolved_lang, "themes_header"), file=stream)
    for manifest in themes:
        year_part = f" ({manifest.year})" if manifest.year is not None else ""
        default_tag = (
            _cli_msg(resolved_lang, "theme_default_tag")
            if manifest.id == DEFAULT_THEME
            else ""
        )
        description = manifest.get_description(resolved_lang)
        desc_part = f": {description}" if description else ""
        print(
            f"  - {manifest.id}{year_part}{default_tag} — {manifest.name}{desc_part}",
            file=stream,
        )


def main(argv: list[str] | None = None) -> int:
    """Run the Tricount Wrapped CLI workflow and return a process exit code."""
    detected_lang = _detect_cli_lang(argv)
    parser = build_arg_parser(lang=detected_lang)
    args = parser.parse_args(argv)
    resolved_lang = normalize_lang(args.lang)

    if args.list_themes:
        try:
            _print_available_themes(lang=resolved_lang)
        except (ValueError, OSError) as exc:
            print(_cli_msg(resolved_lang, "error_prefix", exc=exc), file=sys.stderr)
            return 1
        return 0

    try:
        parsed_year = _parse_year(args.year, lang=resolved_lang)

        aliases: dict[str, dict[str, str]] | None = None
        if args.aliases is not None:
            if not args.aliases.is_file():
                raise FileNotFoundError(
                    _cli_msg(resolved_lang, "aliases_not_found", path=args.aliases)
                )
            aliases = load_aliases(args.aliases)

        tricount_data = _load_source_data(args, parsed_year, lang=resolved_lang)
        _print_parse_warnings(tricount_data.skipped_entries, lang=resolved_lang)
        report = build_wrapped_report(
            tricount_data,
            year=parsed_year,
            aliases=aliases,
            lang=resolved_lang,
        )
        written_path = render_wrapped_html(
            report,
            args.output,
            theme=args.theme,
            lang=resolved_lang,
        )
    except EmptyPeriodError as exc:
        _print_exclusions_summary(exc.exclusions, lang=resolved_lang, stream=sys.stderr)
        print(_cli_msg(resolved_lang, "error_prefix", exc=exc), file=sys.stderr)
        return 1
    except (TricountFetchError, ValueError, OSError) as exc:
        print(_cli_msg(resolved_lang, "error_prefix", exc=exc), file=sys.stderr)
        return 1

    payload = report.to_dict()
    meta = payload.get("meta", {})
    totals = payload.get("totals", {})
    zero_fallback = format_currency(
        Decimal("0.00"),
        str(meta.get("currency") or "EUR"),
        lang=resolved_lang,
    )
    print(
        _cli_msg(
            resolved_lang,
            "report_created",
            path=written_path,
            theme=args.theme,
            title=meta.get("title", "Tricount"),
            period=meta.get("period_label", parsed_year),
            count=totals.get("expense_count", 0),
            total=totals.get("total_spent_formatted", zero_fallback),
        )
    )
    _print_exclusions_summary(report.exclusions, lang=resolved_lang, stream=sys.stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
