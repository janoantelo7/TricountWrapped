"""Main package for Tricount Wrapped."""

from __future__ import annotations

from importlib import metadata
from pathlib import Path
import tomllib

_PYPROJECT_PATH = Path(__file__).resolve().parent.parent / "pyproject.toml"
_PACKAGE_NAME = "tricount-wrapped"


def get_project_version() -> str:
    """Return the project version from pyproject.toml (single source of truth)."""
    if _PYPROJECT_PATH.is_file():
        with _PYPROJECT_PATH.open("rb") as handle:
            data = tomllib.load(handle)
        project = data.get("project")
        if isinstance(project, dict):
            version = project.get("version")
            if isinstance(version, str) and version.strip():
                return version.strip()

    try:
        return metadata.version(_PACKAGE_NAME)
    except metadata.PackageNotFoundError:
        return "0.0.0"


__version__ = get_project_version()

__all__ = ["__version__", "get_project_version"]
