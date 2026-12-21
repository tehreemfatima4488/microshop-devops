import os


def test_deliberate_ui_failure(driver):
    driver.get(os.environ.get("BASE_URL", "http://frontend:5000"))
    assert "This heading does not exist" in driver.find_element("id", "title").text
