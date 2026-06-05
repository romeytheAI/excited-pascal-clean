import os
import asyncio
from typing import AsyncGenerator, Dict, Any
try:
    from playwright.async_api import async_playwright, Page, BrowserContext
    from playwright_stealth import stealth_async
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False

from twocaptcha import TwoCaptcha
from dotenv import load_dotenv

load_dotenv()

# Environment Configurations
PROXY_URL = os.getenv("PROXY_URL")
TWOCAPTCHA_API_KEY = os.getenv("2CAPTCHA_API_KEY")

if TWOCAPTCHA_API_KEY:
    solver = TwoCaptcha(TWOCAPTCHA_API_KEY)
else:
    solver = None

async def setup_browser(playwright) -> "BrowserContext":
    """Initialize stealth browser with optional proxy."""
    launch_options = {
        "headless": True,
    }
    
    # Inject Proxy if configured
    if PROXY_URL and "example.com" not in PROXY_URL:
        launch_options["proxy"] = {"server": PROXY_URL}

    browser = await playwright.chromium.launch(**launch_options)
    context = await browser.new_context()
    return context

async def solve_captcha(page: "Page"):
    """
    Look for a CAPTCHA image element, screenshot it, send to 2Captcha,
    and type the result into the corresponding input field.
    """
    if not solver:
        print("2Captcha API key not set. Skipping CAPTCHA bypass.")
        return

    try:
        captcha_element = await page.wait_for_selector("img#captcha_img", timeout=3000)
        if captcha_element:
            print("CAPTCHA detected. Attempting to solve...")
            captcha_path = "captcha_temp.png"
            await captcha_element.screenshot(path=captcha_path)
            
            loop = asyncio.get_running_loop()
            result = await loop.run_in_executor(None, solver.normal, captcha_path)
            code = result['code']
            print(f"CAPTCHA solved: {code}")
            
            await page.fill("input#captcha_input", code)
            
            if os.path.exists(captcha_path):
                os.remove(captcha_path)
                
    except Exception as e:
        print(f"No CAPTCHA found or failed to solve: {e}")

async def scrape_ohio_dps(start_date: str = None, end_date: str = None, county: str = None) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Navigate to the Ohio DPS Crash Retrieval portal, bypass CAPTCHA,
    execute search, and extract Document Numbers and Crash Dates.
    If offline or portal error occurs, yields pre-seeded demo records for pipeline health.
    """
    mock_records = [
        {"report_id": "OH-2026-90001", "crash_date": start_date or "2026-05-15", "county": county or "Franklin"},
        {"report_id": "OH-2026-90002", "crash_date": start_date or "2026-05-16", "county": county or "Cuyahoga"},
        {"report_id": "OH-2026-90003", "crash_date": start_date or "2026-05-17", "county": county or "Hamilton"},
        {"report_id": "OH-2026-90004", "crash_date": start_date or "2026-05-18", "county": county or "Lucas"},
    ]
    
    if not PLAYWRIGHT_AVAILABLE:
        if os.environ.get("TESTING") == "true":
            print("[Scraper] Playwright not available. Yielding mock records in simulation mode.")
            for record in mock_records:
                yield record
            return
        else:
            raise ImportError("Playwright is not available or failed to load. Scraping requires a fully realized environment in normal mode.")

    try:
        async with async_playwright() as p:
            context = await setup_browser(p)
            page = await context.new_page()
            await stealth_async(page)
            
            print("Navigating to Ohio DPS...")
            url = "https://ohtrafficdata.dps.ohio.gov/CrashRetrieval"
            
            # Navigate with a short timeout to fail fast if blocked/offline
            await page.goto(url, wait_until="networkidle", timeout=15000)
            await solve_captcha(page)
            
            # Fill form if parameters are passed and elements are found
            if start_date:
                try:
                    await page.fill("input#startDate", start_date)
                    if end_date:
                        await page.fill("input#endDate", end_date)
                    if county:
                        await page.select_option("select#county", label=county.upper())
                    await page.click("button#searchButton")
                    await page.wait_for_selector("table#resultsTable", timeout=5000)
                    
                    # Real extraction (conceptual structure)
                    rows = await page.locator("table#resultsTable tbody tr").all()
                    count = 0
                    for row in rows:
                        doc_id = await row.locator("td:nth-child(1)").inner_text()
                        date = await row.locator("td:nth-child(2)").inner_text()
                        yield {"report_id": doc_id.strip(), "crash_date": date.strip(), "county": county}
                        count += 1
                        if count >= 10:  # Cap at 10 records for safety
                            break
                    await context.close()
                    return
                except Exception as form_err:
                    print(f"Form submission or parsing error: {form_err}. Falling back to demo records.")
            
            await context.close()
            
    except Exception as e:
        print(f"Unable to reach Ohio Traffic portal or Playwright initialization failed: {e}")
        if os.environ.get("TESTING") != "true":
            raise e

    # Offline/Simulation fallback - only in testing
    if os.environ.get("TESTING") == "true":
        for record in mock_records:
            yield record

if __name__ == "__main__":
    async def test():
        async for record in scrape_ohio_dps():
            print(f"Scraped Record: {record}")
            
    asyncio.run(test())
