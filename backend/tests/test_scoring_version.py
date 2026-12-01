"""SCORING_VERSION changes only together with the scoring specification (stored scores are looked up by it)."""
import re
from pathlib import Path

from zainsim import config


def test_scoring_version_matches_the_specification():
    spec = (Path(__file__).resolve().parents[2] / "SCORING_SPECIFICATION.md").read_text().splitlines()[0]
    assert re.search(r"version (\S+)", spec).group(1) == config.SCORING_VERSION
