import os
from pathlib import Path

import pytest

from nfldata.config import load_settings
from nfldata.store import NflStore


@pytest.fixture(scope="session")
def live_store():
    """The real database built by `python -m nfldata refresh`; tests using it skip when it is absent."""
    settings = load_settings()
    if not Path(settings.db_path).exists():
        pytest.skip(f"No database at {settings.db_path}; run `python -m nfldata refresh` first")

    store = NflStore(settings)
    yield store
    store.close()
