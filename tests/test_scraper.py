import os
import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from ingestion.scraper import scrape_ohio_dps, setup_browser, solve_captcha

@pytest.mark.asyncio
async def test_scraper_fallback_on_exception():
    # Set TESTING environment variable
    with patch.dict(os.environ, {"TESTING": "true"}):
        # Mock async_playwright to throw an exception
        with patch("ingestion.scraper.async_playwright") as mock_ap:
            mock_ap.side_effect = Exception("Playwright Error")
            
            records = []
            async for record in scrape_ohio_dps(start_date="2026-06-01", county="Franklin"):
                records.append(record)
            
            # Verify it falls back to mock records (exactly once)
            assert len(records) == 4
            assert records[0]["report_id"] == "OH-2026-90001"
            assert records[0]["county"] == "Franklin"

@pytest.mark.asyncio
async def test_scraper_success_path():
    # Mock playwright elements
    mock_row = MagicMock()
    mock_row.locator.side_effect = lambda selector: MagicMock(
        inner_text=AsyncMock(return_value="OH-2026-12345" if "1" in selector else "2026-06-01")
    )

    # Locator mocks
    mock_locator = MagicMock()
    mock_locator.all = AsyncMock(return_value=[mock_row])

    mock_page = AsyncMock()
    mock_page.wait_for_selector = AsyncMock(return_value=None)
    mock_page.locator = MagicMock(return_value=mock_locator)

    mock_context = AsyncMock()
    mock_context.new_page = AsyncMock(return_value=mock_page)

    mock_browser = AsyncMock()
    mock_browser.new_context = AsyncMock(return_value=mock_context)

    # Playwright entry
    mock_p = MagicMock()
    mock_p.chromium.launch = AsyncMock(return_value=mock_browser)

    with patch("ingestion.scraper.async_playwright") as mock_ap:
        # We need mock_ap() to return an async context manager
        # that yields mock_p
        mock_cm = AsyncMock()
        mock_cm.__aenter__.return_value = mock_p
        mock_ap.return_value = mock_cm

        records = []
        async for record in scrape_ohio_dps(start_date="2026-06-01", county="Franklin"):
            records.append(record)

        # Check records extracted
        assert len(records) == 1
        assert records[0]["report_id"] == "OH-2026-12345"
        assert records[0]["crash_date"] == "2026-06-01"

@pytest.mark.asyncio
async def test_setup_browser_and_captcha():
    # Setup test browser mock
    mock_browser = AsyncMock()
    mock_p = MagicMock()
    mock_p.chromium.launch = AsyncMock(return_value=mock_browser)

    with patch("ingestion.scraper.PROXY_URL", "http://user:pass@proxy.testproxy.org:8080"):
        await setup_browser(mock_p)
        # Verify proxy was passed to launch
        mock_p.chromium.launch.assert_called_once()
        kwargs = mock_p.chromium.launch.call_args[1]
        assert "proxy" in kwargs
        assert kwargs["proxy"]["server"] == "http://user:pass@proxy.testproxy.org:8080"

    # Test solve_captcha
    mock_element = AsyncMock()
    mock_page = AsyncMock()
    mock_page.wait_for_selector = AsyncMock(return_value=mock_element)

    with patch("ingestion.scraper.solver") as mock_solver:
        mock_solver.normal = MagicMock(return_value={"code": "XYZ123"})
        await solve_captcha(mock_page)
        # Verify solver called
        mock_solver.normal.assert_called_once()
        # Verify input was filled
        mock_page.fill.assert_called_once_with("input#captcha_input", "XYZ123")
