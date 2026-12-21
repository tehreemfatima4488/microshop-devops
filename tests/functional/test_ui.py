import os
import time

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

BASE_URL = os.environ.get("BASE_URL", "http://frontend:5000")


def wait_for(driver, locator, timeout=10):
    return WebDriverWait(driver, timeout).until(EC.presence_of_element_located(locator))


def message_text(driver):
    return driver.find_element(By.ID, "message").text


def test_home_page_loads_and_lists_products(driver):
    driver.get(BASE_URL)
    assert driver.find_element(By.ID, "title").text == "MicroShop"
    rows = driver.find_elements(By.CSS_SELECTOR, "#products .product-row")
    assert len(rows) >= 3
    assert "Laptop" in driver.find_element(By.ID, "products").text


def test_add_product_through_ui(driver):
    name = "Monitor-" + str(int(time.time()))
    driver.get(BASE_URL)
    driver.find_element(By.ID, "name").send_keys(name)
    driver.find_element(By.ID, "price").send_keys("199.99")
    driver.find_element(By.ID, "add-product").click()
    wait_for(driver, (By.ID, "message"))
    assert message_text(driver) == "Product added"
    assert name in driver.find_element(By.ID, "products").text


def test_place_order_shows_success_and_total(driver):
    driver.get(BASE_URL)
    driver.find_element(By.ID, "product_id").send_keys("1")
    quantity = driver.find_element(By.ID, "quantity")
    quantity.clear()
    quantity.send_keys("2")
    driver.find_element(By.ID, "place-order").click()
    wait_for(driver, (By.ID, "message"))
    assert message_text(driver) == "Order placed successfully"
    orders = driver.find_element(By.ID, "orders").text
    assert "Laptop" in orders
    assert "1900.0" in orders


def test_order_for_unknown_product_shows_error(driver):
    driver.get(BASE_URL)
    driver.find_element(By.ID, "product_id").send_keys("99999")
    driver.find_element(By.ID, "place-order").click()
    wait_for(driver, (By.ID, "message"))
    assert "product not found" in message_text(driver)


def test_page_shows_version(driver):
    driver.get(BASE_URL)
    assert driver.find_element(By.ID, "version").text.startswith("Version:")
