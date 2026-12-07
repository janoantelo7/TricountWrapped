"""CLI entrypoint for building the self-contained Tricount Wrapped HTML report."""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path
from typing import Literal, TextIO

from src import __version__
from src.analytics import (
    EmptyPeriodError,
    ExclusionsSummary,
    build_wrapped_report,
    load_aliases,
)
from src.fetch_tricount import TricountFetchError, fetch_tricount_data
from src.mock_data import generate_mock_tricount
from src.models import (
    SKIP_REASON_DESCRIPTIONS_ES,
    SkippedEntry,
    TricountData,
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


def _parse_year(raw_year: str) -> int | Literal["all"]:
    """Parse the --year CLI option into an integer year or 'all'."""
    cleaned = raw_year.strip()
    if cleaned.lower() == "all":
        return "all"
    try:
        parsed = int(cleaned)
    except ValueError as exc:
        raise ValueError(
            f"Invalid --year value {raw_year!r}. Expected an integer year (e.g. 2026) or 'all'."
        ) from exc
    if parsed <= 0:
        raise ValueError(
            f"Invalid --year value {raw_year!r}. Expected a positive integer year or 'all'."
        )
    return parsed


def build_arg_parser() -> argparse.ArgumentParser:
    """Create and configure the CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="Build a self-contained Tricount Wrapped HTML story."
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
        help="Public Tricount share URL to fetch before building the report.",
    )
    source_group.add_argument(
        "--key",
        help="Public Tricount identifier key to fetch before building the report.",
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT_PATH,
        help=f"Path to raw Tricount JSON (default: {DEFAULT_INPUT_PATH}).",
    )
    parser.add_argument(
        "--year",
        type=str,
        default=str(date.today().year),
        help="Target year (e.g. 2026) or 'all' for full history (default: current year).",
    )
    parser.add_argument(
        "--aliases",
        type=Path,
        default=None,
        help="Optional path to an aliases JSON file for normalizing custom expense categories.",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Generate deterministic mock shared expenses without calling the API or reading --input.",
    )
    parser.add_argument(
        "--mock-participants",
        type=int,
        default=2,
        help="Number of participants to generate in --mock mode (default: 2; e.g. 3 for group demo).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help=f"Output HTML file path (default: {DEFAULT_OUTPUT_PATH}).",
    )
    parser.add_argument(
        "--theme",
        type=str,
        default=DEFAULT_THEME,
        help=(
            "Theme ID under templates/themes/ to render the Wrapped story "
            f"(default: {DEFAULT_THEME})."
        ),
    )
    parser.add_argument(
        "--list-themes",
        action="store_true",
        help="List available themes under templates/themes/ and exit without loading Tricount data.",
    )
    return parser


def _load_source_data(
    args: argparse.Namespace,
    parsed_year: int | Literal["all"],
) -> TricountData:
    """Fetch, load, or mock TricountData according to CLI options."""
    url_or_key: str | None = args.url or args.key

    if args.mock:
        if url_or_key is not None:
            raise ValueError("--mock cannot be used together with --url or --key.")
        mock_year = None if parsed_year == "all" else parsed_year
        return generate_mock_tricount(
            year=mock_year,
            participants_count=args.mock_participants,
        )

    if url_or_key is not None:
        fetch_tricount_data(url_or_key, args.input)

    if not args.input.is_file():
        raise FileNotFoundError(
            f"Raw Tricount JSON file not found at '{args.input}'. "
            "Pass --url / --key to download it or use --mock to generate sample data."
        )

    return load_tricount_json(args.input)


def _print_parse_warnings(
    skipped_entries: tuple[SkippedEntry, ...],
    *,
    stream: TextIO = sys.stderr,
) -> None:
    """Print privacy-safe Spanish warnings for malformed entries skipped during parsing."""
    if not skipped_entries:
        return

    for item in skipped_entries[:_MAX_PARSE_WARNINGS_DISPLAYED]:
        reason_text = SKIP_REASON_DESCRIPTIONS_ES.get(item.reason, item.detail)
        id_suffix = f" (id={item.entry_id})" if item.entry_id else ""
        print(
            f"Aviso: entrada #{item.index + 1}{id_suffix} omitida al parsear ({reason_text}).",
            file=stream,
        )

    remaining = len(skipped_entries) - _MAX_PARSE_WARNINGS_DISPLAYED
    if remaining > 0:
        noun = "entrada inválida más" if remaining == 1 else "entradas inválidas más"
        print(
            f"Aviso: ... y {remaining} {noun} omitidas al parsear.",
            file=stream,
        )


def _print_exclusions_summary(
    exclusions: ExclusionsSummary | None,
    *,
    stream: TextIO = sys.stdout,
) -> None:
    """Print a Spanish breakdown of excluded entries grouped by reason."""
    if exclusions is None or exclusions.total_excluded <= 0:
        return

    print(
        f"Resumen de entradas excluidas ({exclusions.total_excluded}):",
        file=stream,
    )
    for stat in exclusions.by_reason:
        print(f"  - {stat.label}: {stat.count}", file=stream)


def _print_available_themes(*, stream: TextIO = sys.stdout) -> None:
    """Print available theme plugins discovered under templates/themes/."""
    themes = list_available_themes()
    if not themes:
        print(
            "No se encontraron temas disponibles en templates/themes/.",
            file=stream,
        )
        return

    print("Temas disponibles:", file=stream)
    for manifest in themes:
        year_part = f" ({manifest.year})" if manifest.year is not None else ""
        default_tag = " [por defecto]" if manifest.id == DEFAULT_THEME else ""
        desc_part = f": {manifest.description}" if manifest.description else ""
        print(
            f"  - {manifest.id}{year_part}{default_tag} — {manifest.name}{desc_part}",
            file=stream,
        )


def main(argv: list[str] | None = None) -> int:
    """Run the Tricount Wrapped CLI workflow and return a process exit code."""
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.list_themes:
        try:
            _print_available_themes()
        except (ValueError, OSError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        return 0

    try:
        parsed_year = _parse_year(args.year)

        aliases: dict[str, dict[str, str]] | None = None
        if args.aliases is not None:
            if not args.aliases.is_file():
                raise FileNotFoundError(
                    f"Aliases file not found at '{args.aliases}'."
                )
            aliases = load_aliases(args.aliases)

        tricount_data = _load_source_data(args, parsed_year)
        _print_parse_warnings(tricount_data.skipped_entries)
        report = build_wrapped_report(
            tricount_data,
            year=parsed_year,
            aliases=aliases,
        )
        written_path = render_wrapped_html(
            report,
            args.output,
            theme=args.theme,
        )
    except EmptyPeriodError as exc:
        _print_exclusions_summary(exc.exclusions, stream=sys.stderr)
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except (TricountFetchError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    payload = report.to_dict()
    meta = payload.get("meta", {})
    totals = payload.get("totals", {})
    print(
        f"Wrapped report created: {written_path} | "
        f"Theme: {args.theme} | "
        f"Title: {meta.get('title', 'Tricount')} | "
        f"Period: {meta.get('period_label', parsed_year)} | "
        f"Expenses: {totals.get('expense_count', 0)} | "
        f"Total: {totals.get('total_spent_formatted', '0,00 €')}"
    )
    _print_exclusions_summary(report.exclusions, stream=sys.stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
