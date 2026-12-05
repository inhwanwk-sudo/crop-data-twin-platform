"""Pure-rule tests need no database: override the autouse close-period cleanup of the parent conftest."""
import pytest


@pytest.fixture(autouse=True)
def _no_close_periods_left_over():
    yield
