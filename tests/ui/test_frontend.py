
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait


def test_frontend_loads(browser, frontend_url):
    """TC-E2E-001: Open the customer payment interface."""

    browser.get(frontend_url)

    heading = browser.find_element(By.TAG_NAME, "h1")

    assert heading.text == "Crypto Payment System"


def test_customer_payment_controls_initial_state(
    browser,
    frontend_url,
):
    """TC-E2E-001: Payment controls are disabled before wallet verification."""

    browser.get(frontend_url)

    connect_button = browser.find_element(
        By.ID,
        "connectButton",
    )
    verify_button = browser.find_element(
        By.ID,
        "verifyButton",
    )
    pay_button = browser.find_element(
        By.ID,
        "payButton",
    )

    assert connect_button.is_displayed()
    assert connect_button.is_enabled()

    assert verify_button.is_displayed()
    assert verify_button.get_attribute("disabled") is not None

    assert pay_button.is_displayed()
    assert pay_button.get_attribute("disabled") is not None


def test_merchant_dashboard_is_hidden_initially(
    browser,
    frontend_url,
):
    """TC-E2E-008: Merchant dashboard is hidden before authentication."""

    browser.get(frontend_url)

    dashboard = browser.find_element(
        By.ID,
        "merchantDashboard",
    )

    assert not dashboard.is_displayed()


def test_customer_connect_without_metamask(
    browser,
    frontend_url,
):
    """TC-E2E-002 (negative): Connecting without MetaMask shows an error."""

    browser.get(frontend_url)

    browser.find_element(
        By.ID,
        "connectButton",
    ).click()

    status = WebDriverWait(browser, 5).until(
        lambda driver: driver.find_element(
            By.ID,
            "status",
        ).text
    )

    assert status == (
        "Connection error: MetaMask is not installed."
    )


def test_merchant_login_without_metamask(
    browser,
    frontend_url,
):
    """TC-E2E-008: Merchant login without MetaMask keeps the dashboard hidden."""

    browser.get(frontend_url)

    browser.find_element(
        By.ID,
        "merchantLoginButton",
    ).click()

    status = WebDriverWait(browser, 5).until(
        lambda driver: driver.find_element(
            By.ID,
            "merchantStatus",
        ).text
    )

    assert status == (
        "Merchant login failed: MetaMask is not installed."
    )

    dashboard = browser.find_element(
        By.ID,
        "merchantDashboard",
    )

    assert not dashboard.is_displayed()
