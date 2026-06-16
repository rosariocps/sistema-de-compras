"""
conftest.py — Shared pytest fixtures.

The models in app.models receive a Database instance via dependency injection,
so unit tests can run against a mocked database without a real MySQL server.
"""

import os
import sys
from unittest.mock import MagicMock

import pytest

# Make the project root importable (so `import app.models` works under pytest).
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


@pytest.fixture
def mock_db():
    """Return a MagicMock standing in for the Database wrapper.

    Tests set `mock_db.query_one.return_value` / `mock_db.query.return_value`
    as needed and assert on `mock_db.execute` calls.
    """
    return MagicMock()
