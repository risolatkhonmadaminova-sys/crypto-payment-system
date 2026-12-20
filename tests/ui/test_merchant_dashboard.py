from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait


MERCHANT_ADDRESS = "0x1111111111111111111111111111111111111111"


def make_payment(
    payment_id,
    order_id,
    status="pending",
    refund_status=None,
    can_refund=False,
    can_continue_refund=False,
):
    return {
        "payment_id": payment_id,
        "customer_id": 1,
        "order_id": order_id,
        "amount": "0.01",
        "currency": "ETH",
        "wallet_address": MERCHANT_ADDRESS,
        "status": status,
        "created_at": "2026-11-30T12:00:00+00:00",
        "transaction_hash": None,
        "network": None,
        "refund_status": refund_status,
        "refund_transaction_hash": None,
        "refund_created_at": None,
        "can_refund": can_refund,
        "can_continue_refund": can_continue_refund,
    }


def make_payments():
    payments = [
        make_payment(
            "payment-001",
            "ORDER-001",
            status="confirmed",
            can_refund=True,
        ),
        make_payment(
            "payment-002",
            "ORDER-002",
            status="refunded",
            refund_status="confirmed",
        ),
        make_payment(
            "payment-003",
            "ORDER-003",
            status="confirmed",
            refund_status="pending",
            can_continue_refund=True,
        ),
        make_payment(
            "payment-004",
            "ORDER-004",
            status="failed",
        ),
    ]

    for number in range(5, 25):
        payments.append(
            make_payment(
                f"payment-{number:03d}",
                f"ORDER-{number:03d}",
                status="pending",
            )
        )

    return payments


def install_merchant_mocks(browser, payments):
    browser.execute_script(
        """
        const account = arguments[0];
        const allPayments = arguments[1];

        window.ethereum = {
            request: async ({ method, params }) => {
                if (method === "eth_requestAccounts") {
                    return [account];
                }

                if (method === "eth_accounts") {
                    return [account];
                }

                if (method === "eth_chainId") {
                    return "0xaa36a7";
                }

                if (method === "personal_sign") {
                    return "0xtest-signature";
                }

                throw new Error("Unexpected wallet method: " + method);
            }
        };

        window.__merchantFetchCalls = [];

        window.fetch = async (input, options = {}) => {
            const url = new URL(
                typeof input === "string" ? input : input.url,
                window.location.href
            );

            window.__merchantFetchCalls.push({
                url: url.href,
                method: options.method || "GET",
                authorization:
                    options.headers?.Authorization || null
            });

            const jsonResponse = (data, status = 200) => {
                return new Response(JSON.stringify(data), {
                    status,
                    headers: {
                        "Content-Type": "application/json"
                    }
                });
            };

            if (url.pathname === "/api/merchant/auth/challenge") {
                return jsonResponse({
                    nonce: "test-merchant-nonce",
                    message: "Test merchant verification message",
                    expires_at: "2026-12-01T12:00:00+00:00"
                });
            }

            if (url.pathname === "/api/merchant/auth/verify") {
                return jsonResponse({
                    verified: true,
                    wallet_address: account,
                    access_token: "test-merchant-jwt",
                    token_type: "bearer",
                    message: "Merchant wallet verified successfully"
                });
            }

            if (url.pathname === "/api/payments/merchant") {
                const skip = Number(url.searchParams.get("skip") || 0);
                const limit = Number(url.searchParams.get("limit") || 20);
                const search = (
                    url.searchParams.get("search") || ""
                ).toLowerCase();

                const filtered = allPayments.filter(payment => {
                    return (
                        payment.payment_id.toLowerCase().includes(search) ||
                        payment.order_id.toLowerCase().includes(search)
                    );
                });

                return jsonResponse({
                    items: filtered.slice(skip, skip + limit),
                    total: filtered.length,
                    skip,
                    limit
                });
            }

            return jsonResponse(
                { detail: "Unexpected test API request" },
                404
            );
        };
        """,
        MERCHANT_ADDRESS,
        payments,
    )


def login_merchant(browser, frontend_url):
    payments = make_payments()

    browser.get(frontend_url)

    install_merchant_mocks(browser, payments)

    browser.find_element(
        By.ID,
        "merchantLoginButton",
    ).click()

    wait = WebDriverWait(browser, 10)

    wait.until(
        lambda driver: driver.find_element(
            By.ID,
            "merchantDashboard",
        ).is_displayed()
    )

    wait.until(
        lambda driver: driver.find_element(
            By.ID,
            "dashboardStatus",
        ).text == "Showing 20 of 24 payments."
    )

    return payments


def test_merchant_login_and_dashboard_display(
    browser,
    frontend_url,
):
    """TC-E2E-004: Merchant logs in and the dashboard is displayed."""

    login_merchant(browser, frontend_url)

    assert browser.find_element(
        By.ID,
        "merchantStatus",
    ).text == "Merchant authenticated successfully!"

    assert browser.find_element(
        By.ID,
        "totalPayments",
    ).text == "24"

    assert browser.find_element(
        By.ID,
        "confirmedPayments",
    ).text == "2"

    assert browser.find_element(
        By.ID,
        "refundedPayments",
    ).text == "1"

    assert browser.find_element(
        By.ID,
        "pendingRefunds",
    ).text == "1"

    rows = browser.find_elements(
        By.CSS_SELECTOR,
        "#paymentsTableBody tr",
    )

    assert len(rows) == 20


def test_merchant_payment_statuses_and_refund_actions(
    browser,
    frontend_url,
):
    """TC-E2E-005: Payment statuses and refund actions are displayed correctly."""

    login_merchant(browser, frontend_url)

    refund_button = browser.find_element(
        By.CSS_SELECTOR,
        'button[data-payment-id="payment-001"]',
    )

    assert refund_button.text == "Refund"

    continue_button = browser.find_element(
        By.CSS_SELECTOR,
        'button[data-payment-id="payment-003"]',
    )

    assert continue_button.text == "Continue Refund"

    refunded_row = browser.find_element(
        By.XPATH,
        "//tr[td[contains(text(), 'payment-002')]]",
    )

    assert "Refunded" in refunded_row.text

    failed_row = browser.find_element(
        By.XPATH,
        "//tr[td[contains(text(), 'payment-004')]]",
    )

    assert "Not available" in failed_row.text


def test_merchant_dashboard_search(
    browser,
    frontend_url,
):
    """TC-E2E-005: Search payment records by order ID or payment ID."""

    login_merchant(browser, frontend_url)

    search_input = browser.find_element(
        By.ID,
        "paymentSearchInput",
    )

    search_input.send_keys("ORDER-003")

    WebDriverWait(browser, 10).until(
        lambda driver: driver.find_element(
            By.ID,
            "dashboardStatus",
        ).text == "Showing 1 of 1 payments."
    )

    rows = browser.find_elements(
        By.CSS_SELECTOR,
        "#paymentsTableBody tr",
    )

    assert len(rows) == 1
    assert "payment-003" in rows[0].text
    assert "ORDER-003" in rows[0].text


def test_merchant_dashboard_pagination(
    browser,
    frontend_url,
):
    """TC-E2E-005: Navigate payment records with pagination."""

    login_merchant(browser, frontend_url)

    next_button = browser.find_element(
        By.ID,
        "nextPaymentsButton",
    )

    assert next_button.is_enabled()

    next_button.click()

    WebDriverWait(browser, 10).until(
        lambda driver: driver.find_element(
            By.ID,
            "paginationInfo",
        ).text == "Page 2 of 2"
    )

    rows = browser.find_elements(
        By.CSS_SELECTOR,
        "#paymentsTableBody tr",
    )

    assert len(rows) == 4

    previous_button = browser.find_element(
        By.ID,
        "previousPaymentsButton",
    )

    assert previous_button.is_enabled()

    assert browser.find_element(
        By.ID,
        "nextPaymentsButton",
    ).get_attribute("disabled") is not None
