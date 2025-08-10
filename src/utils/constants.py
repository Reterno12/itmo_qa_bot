"""Константы для проекта."""

from pathlib import Path

PARSING_DIR: Path = Path("data") / "parsed"
PREPARED_DIR: Path = Path("data") / "prepared"
STUDYPLANS_DIR: Path = Path("data") / "studyplans"

__all__ = ["PARSING_DIR", "PREPARED_DIR", "STUDYPLANS_DIR"]
