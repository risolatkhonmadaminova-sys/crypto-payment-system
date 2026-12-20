from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait


MERCHANT_ADDRESS = "0x1111111111111111111111111111111111111111"
CUSTOMER_ADDRESS = "0x2222222222222222222222222222222222222222"


def test_merchant_refund_complete_flow(browser, frontend_url):
    """TC-E2E-006, TC-E2E-007: Complete a merchant refund and verify the refreshed dashboard."""

    browser.get(frontend_url)

    browser.execute_script(
        """
        const merchantAddress = arguments[0];
        const customerAddress = arguments[1];

        window.__walletCalls = [];
        window.__refundFetchCalls = [];

        window.ethereum = {
            request: async ({ method, params }) => {
                window.__walletCalls.push({
                    method,
                    params
                });

                if (method === "eth_requestAccounts") {
                    return [merchantAddress];
                }

                if (method === "eth_accounts") {
                    return [merchantAddress];
                }

                if (method === "eth_chainId") {
                    return "0xaa36a7";
                }

                if (method === "personal_sign") {
                    return "0xtest-merchant-signature";
                }

                if (method === "eth_sendTransaction") {
                    return "0xtest-refund-transaction-hash";
                }

                throw new Error("Unexpected wallet method: " + method);
            }
        };

        let refundCompleted = false;

        const payment = {
            payment_id: "payment-refund-001",
            customer_id: 1,
            order_id: "ORDER-REFUND-001",
            amount: "0.01",
            currency: "ETH",
            wallet_address: customerAddress,
            status: "confirmed",
            created_at: "2026-11-30T12:00:00+00:00",
            transaction_hash: "0xoriginal-payment-hash",
            network: "sepolia",
            refund_status: null,
            refund_transaction_hash: null,
            refund_created_at: null,
            can_refund: true,
            can_continue_refund: false
        };

        window.fetch = async (input, options = {}) => {
            const url = new URL(
                typeof input === "string" ? input : input.url,
                window.location.href
            );

            const method = options.method || "GET";
            const headers = options.headers || {};

            let body = null;

            if (options.body) {
                try {
                    body = JSON.parse(options.body);
                } catch {
                    body = options.body;
                }
            }

            window.__refundFetchCalls.push({
                path: url.pathname,
                method,
                authorization: headers.Authorization || null,
                body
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
                    wallet_address: merchantAddress,
                    access_token: "test-merchant-jwt",
                    token_type: "bearer",
                    message: "Merchant wallet verified successfully"
                });
            }

            if (url.pathname === "/api/payments/merchant") {
                const currentPayment = { ...payment };

                return jsonResponse({
                    items: [currentPayment],
                    total: 1,
                    skip: 0,
                    limit: 20
                });
            }

            if (
                url.pathname === "/api/refunds/" &&
                method === "POST"
            ) {
                return jsonResponse({
                    message: "Refund created successfully",
                    payment_id: payment.payment_id
                });
            }

            if (
                url.pathname ===
                "/api/refunds/payment-refund-001/prepare"
            ) {
                return jsonResponse({
                    from: merchantAddress,
                    to: customerAddress,
                    value_wei: "10000000000000000",
                    chain_id: 11155111,
                    gas: 21000,
                    network: "sepolia",
                    status: "awaiting_merchant_approval"
                });
            }

            if (
                url.pathname === "/api/refunds/save-transaction" &&
                method === "POST"
            ) {
                refundCompleted = true;

                payment.status = "refunded";
                payment.refund_status = "confirmed";
                payment.refund_transaction_hash =
                    "0xtest-refund-transaction-hash";
                payment.can_refund = false;
                payment.can_continue_refund = false;

                return jsonResponse({
                    message: "Refund confirmed successfully",
                    payment_id: payment.payment_id,
                    transaction_hash:
                        "0xtest-refund-transaction-hash",
                    status: "confirmed"
                });
            }

            return jsonResponse(
                { detail: "Unexpected test API request: " + url.pathname },
                404
            );
        };

        window.__isRefundCompleted = () => refundCompleted;
        """,
        MERCHANT_ADDRESS,
        CUSTOMER_ADDRESS,
    )

    wait = WebDriverWait(browser, 15)

    # Step 1: Authenticate merchant.

    browser.find_element(
        By.ID,
        "merchantLoginButton",
    ).click()

    wait.until(
        lambda driver: driver.find_element(
            By.ID,
            "merchantDashboard",
        ).is_displayed()
    )

    assert browser.find_element(
        By.ID,
        "merchantStatus",
    ).text == "Merchant authenticated successfully!"

    # Step 2: Verify that the confirmed payment is displayed.

    wait.until(
        lambda driver: len(
            driver.find_elements(
                By.CSS_SELECTOR,
                "#paymentsTableBody tr",
            )
        ) == 1
    )

    refund_button = browser.find_element(
        By.CSS_SELECTOR,
        'button[data-payment-id="payment-refund-001"]'
    )

    assert refund_button.text == "Refund"

    # Step 3: Start refund from the dashboard.

    refund_button.click()

    # Step 4: Wait until the refund is confirmed.

    wait.until(
        lambda driver: driver.find_element(
            By.ID,
            "refundStatus",
        ).text == "Refund confirmed successfully!"
    )

    wait.until(
        lambda driver: driver.execute_script(
            "return window.__isRefundCompleted();"
        )
    )

    # Step 5: Verify the dashboard was refreshed.

    wait.until(
        lambda driver: "refunded" in driver.find_element(
            By.CSS_SELECTOR,
            "#paymentsTableBody tr",
        ).text.lower()
    )

    refunded_row = browser.find_element(
        By.CSS_SELECTOR,
        "#paymentsTableBody tr",
    )

    assert "Refunded" in refunded_row.text

    # Step 6: Verify the API request sequence.

    api_calls = browser.execute_script(
        "return window.__refundFetchCalls;"
    )

    refund_calls = [
        call for call in api_calls
        if call["path"].startswith("/api/refunds")
    ]

    assert [call["path"] for call in refund_calls] == [
        "/api/refunds/",
        "/api/refunds/payment-refund-001/prepare",
        "/api/refunds/save-transaction",
    ]

    assert all(
        call["method"] == "POST"
        for call in refund_calls
    )

    assert all(
        call["authorization"] == "Bearer test-merchant-jwt"
        for call in refund_calls
    )

    assert refund_calls[0]["body"] == {
        "payment_id": "payment-refund-001"
    }

    assert refund_calls[2]["body"] == {
        "payment_id": "payment-refund-001",
        "transaction_hash": "0xtest-refund-transaction-hash",
    }

    # Step 7: Verify MetaMask transaction interaction.

    wallet_calls = browser.execute_script(
        "return window.__walletCalls;"
    )

    transaction_calls = [
        call for call in wallet_calls
        if call["method"] == "eth_sendTransaction"
    ]

    assert len(transaction_calls) == 1

    transaction = transaction_calls[0]["params"][0]

    assert transaction["from"].lower() == MERCHANT_ADDRESS.lower()
    assert transaction["to"].lower() == CUSTOMER_ADDRESS.lower()
    assert int(transaction["value"], 16) == 10000000000000000

    assert any(
        call["method"] == "personal_sign"
        for call in wallet_calls
    )
