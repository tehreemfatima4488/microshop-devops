import os

import pytest
from selenium import webdriver

SELENIUM_URL = os.environ.get("SELENIUM_URL", "http://selenium:4444/wd/hub")
SCREENSHOT_DIR = os.environ.get("SCREENSHOT_DIR", "reports/screenshots")


@pytest.fixture
def driver():
    options = webdriver.ChromeOptions()
    options.add_argument("--window-size=1280,900")
    drv = webdriver.Remote(command_executor=SELENIUM_URL, options=options)
    drv.implicitly_wait(2)
    yield drv
    drv.quit()


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Save a browser screenshot whenever a UI test fails."""
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" and report.failed:
        drv = item.funcargs.get("driver")
        if drv is not None:
            os.makedirs(SCREENSHOT_DIR, exist_ok=True)
            drv.save_screenshot(os.path.join(SCREENSHOT_DIR, item.name + ".png"))
