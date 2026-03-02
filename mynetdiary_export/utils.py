"""Shared utilities: paths, filename builder, logging setup."""

import logging
from datetime import datetime
from pathlib import Path


def get_project_root() -> Path:
    """Return the project root directory (parent of mynetdiary_export/)."""
    return Path(__file__).parent.parent


def get_raw_data_dir() -> Path:
    """Return the raw data directory, creating it if necessary."""
    raw_dir = get_project_root() / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    return raw_dir


def build_output_filename(year: int) -> str:
    """Build the output filename for a downloaded XLS file.

    Format: mynetdiary_{year}_downloaded_{YYYYMMDD}_{HHMMSS}.xls

    Args:
        year: The data year being exported.

    Returns:
        Filename string (not a full path).
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"mynetdiary_{year}_downloaded_{timestamp}.xls"


def setup_logging(verbose: bool = False) -> None:
    """Configure root logger.

    Args:
        verbose: If True, set level to DEBUG; otherwise INFO.
    """
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    # Quiet down noisy libraries
    logging.getLogger("playwright").setLevel(logging.WARNING)
