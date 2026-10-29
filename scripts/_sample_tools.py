"""Shared path validation for local sample-inspection scripts."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
from types import ModuleType


def add_sample_directory_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "sample_dir",
        nargs="?",
        metavar="SAMPLE_DIR",
        help="directory containing PDFs (or set SAMPLES_DIR)",
    )


def resolve_sample_directory(parser: argparse.ArgumentParser, argument: str | None) -> Path:
    value = argument or os.environ.get("SAMPLES_DIR")
    if not value:
        parser.error("provide SAMPLE_DIR or set SAMPLES_DIR")
    path = Path(value).expanduser().resolve()
    if not path.is_dir():
        parser.error("sample directory must be an existing directory")
    return path


def print_and_validate_extraction_path(module: ModuleType, repository_root: Path) -> Path:
    module_file = getattr(module, "__file__", None)
    if not module_file:
        raise SystemExit("core.extraction has no resolved file path")
    module_path = Path(module_file).resolve()
    print(module_path)
    try:
        module_path.relative_to(repository_root.resolve())
    except ValueError:
        raise SystemExit("core.extraction resolved outside the repository root") from None
    return module_path
