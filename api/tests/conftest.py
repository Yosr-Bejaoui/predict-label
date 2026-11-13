# Shared pytest fixtures.

import pytest
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright


@pytest.fixture(scope="session")
def require_chromium():
    """Skip browser tests if Chromium is not installed (for example in CI)."""
    try:
        with sync_playwright() as playwright:
            playwright.chromium.launch().close()
    except PlaywrightError:
        pytest.skip("Chromium is not installed: run 'playwright install chromium'")
