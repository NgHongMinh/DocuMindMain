"""Smoke test: the package is installed and importable."""

import re

import documind


def test_package_exposes_semantic_version() -> None:
    assert re.fullmatch(r"\d+\.\d+\.\d+", documind.__version__)
