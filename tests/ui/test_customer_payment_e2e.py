from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait


CUSTOMER_ADDRESS = "0x2222222222222222222222222222222222222222"
TRANSACTION_HASH = "0x" + "a" * 64


def install_customer_mocks(browser):
    browser.execute_script(
        """
        const account = arguments[0];
        const transactionHash = arguments[1];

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
                    return "0xmock-customer-signature";
                }

                if (method === "eth_sendTransaction") {
                    return transactionHash;
                }

                throw new Error("Unexpected wallet method: " + method);
            }
        };

        window.__customerFetchCalls = [];

        window.fetch = async (input, options = {}) => {
            const url = new URL(
                typeof input === "string" ? input : input.url,
                window.location.href
            );

            const method = options.method || "GET";
            const body = options.body
                ? JSON.parse(options.body)
                : null;

            window.__customerFetchCalls.push({
                path: url.pathname,
                method,
                body,
                headers: options.headers || {}
            });

            const jsonResponse = (data, status = 200) => {
                return new Response(JSON.stringify(data), {
                    status,
                    headers: {
                        "Content-Type": "application/json"
                    }
                });
            };

            // Wallet balance
            if (
                method === "GET" &&
                url.pathname.startsWith(
                    "/api/blockchain/balance/"
                )
            ) {
                return jsonResponse({
                    balance_eth: "1.25"
                });
            }

            // Customer wallet challenge
            if (
                method === "POST" &&
                url.pathname === "/api/wallet/challenge"
            ) {
                return jsonResponse({
                    nonce: "customer-test-nonce",
                    message: "Test customer wallet verification message",
                    expires_at: "2026-12-01T12:00:00+00:00"
                });
            }

            // Customer wallet signature verification
            if (
                method === "POST" &&
                url.pathname === "/api/wallet/verify"
            ) {
                return jsonResponse({
                    verified: true,
                    wallet_address: account,
                    access_token: "test-customer-jwt",
                    token_type: "bearer",
                    message: "Wallet verified successfully"
                });
            }

            // Automatically create payment
            if (
                method === "POST" &&
                url.pathname === "/api/payments/customer"
            ) {
                return jsonResponse({
                    payment_id: "test-payment-001",
                    order_id: body.order_id,
                    amount: body.amount,
                    currency: body.currency,
                    status: "pending"
                });
            }

            // Prepare blockchain payment
            if (
                method === "POST" &&
                url.pathname ===
                    "/api/blockchain/prepare-payment/test-payment-001"
            ) {
                return jsonResponse({
                    payment_id: "test-payment-001",
                    from_address: account,
                    to_address:
                        "0x3333333333333333333333333333333333333333",
                    value_wei: "10000000000000000",
                    chain_id: 11155111,
                    gas: "21000"
                });
            }

            // Save and verify transaction
            if (
                method === "POST" &&
                url.pathname === "/api/blockchain/save-transaction"
            ) {
                return jsonResponse({
                    payment_id: body.payment_id,
                    transaction_hash: body.transaction_hash,
                    status: "confirmed",
                    message: "Payment confirmed successfully!"
                });
            }

            return jsonResponse(
                {
                    detail:
                        "Unexpected test API request: " +
                        method + " " + url.pathname
                },
                404
            );
        };
        """,
        CUSTOMER_ADDRESS,
        TRANSACTION_HASH,
    )


def test_customer_payment_complete_flow(browser, frontend_url):
    """TC-E2E-002, TC-E2E-003: Connect wallet, verify ownership and complete a customer payment."""

    browser.get(frontend_url)

    install_customer_mocks(browser)

    wait = WebDriverWait(browser, 10)

    # Step 1: Connect wallet
    browser.find_element(
        By.ID,
        "connectButton",
    ).click()

    wait.until(
        lambda driver: driver.find_element(
            By.ID,
            "status",
        ).text == "Wallet connected successfully!"
    )

    assert browser.find_element(
        By.ID,
        "address",
    ).text == f"Wallet address: {CUSTOMER_ADDRESS}"

    assert browser.find_element(
        By.ID,
        "network",
    ).text == "Network: Sepolia"

    assert browser.find_element(
        By.ID,
        "balance",
    ).text == "Balance: 1.25 ETH"

    # Step 2: Verify wallet ownership
    verify_button = browser.find_element(
        By.ID,
        "verifyButton",
    )

    assert verify_button.is_enabled()
    verify_button.click()

    wait.until(
        lambda driver: driver.find_element(
            By.ID,
            "verificationStatus",
        ).text == "Wallet ownership verified successfully!"
    )

    # Step 3: Enter payment amount
    amount_input = browser.find_element(
        By.ID,
        "paymentAmountInput",
    )

    amount_input.send_keys("0.01")

    pay_button = browser.find_element(
        By.ID,
        "payButton",
    )

    assert pay_button.is_enabled()

    # Step 4: Create payment and simulate MetaMask transaction
    pay_button.click()

    wait.until(
        lambda driver: driver.find_element(
            By.ID,
            "paymentStatus",
        ).text == "Payment confirmed successfully!"
    )

    # Verify successful checkout resets amount
    assert amount_input.get_attribute("value") == ""

    # Verify the payment controls return to their expected state
    assert amount_input.is_enabled()
    assert pay_button.is_enabled()

    # Inspect the mocked API calls made by the frontend
    calls = browser.execute_script(
        "return window.__customerFetchCalls;"
    )

    paths = [call["path"] for call in calls]

    expected_paths = [
        f"/api/blockchain/balance/{CUSTOMER_ADDRESS}",
        "/api/wallet/challenge",
        "/api/wallet/verify",
        "/api/payments/customer",
        "/api/blockchain/prepare-payment/test-payment-001",
        "/api/blockchain/save-transaction",
    ]

    assert paths == expected_paths

    # Verify wallet authentication request
    challenge_call = calls[1]
    assert challenge_call["method"] == "POST"
    assert challenge_call["body"]["customer_id"] == 1
    assert (
        challenge_call["body"]["wallet_address"]
        == CUSTOMER_ADDRESS
    )

    verification_call = calls[2]
    assert verification_call["body"]["nonce"] == (
        "customer-test-nonce"
    )
    assert verification_call["body"]["signature"] == (
        "0xmock-customer-signature"
    )

    # Verify automatically created payment
    create_call = calls[3]
    assert create_call["method"] == "POST"
    assert create_call["body"]["amount"] == "0.01"
    assert create_call["body"]["currency"] == "ETH"
    assert create_call["body"]["order_id"].startswith("ORDER-")

    assert create_call["headers"]["Authorization"] == (
        "Bearer test-customer-jwt"
    )

    assert create_call["headers"]["Idempotency-Key"]

    # Verify prepared transaction request
    prepare_call = calls[4]
    assert prepare_call["method"] == "POST"
    assert prepare_call["headers"]["Authorization"] == (
        "Bearer test-customer-jwt"
    )

    # Verify transaction hash submitted to backend
    save_call = calls[5]
    assert save_call["method"] == "POST"
    assert save_call["body"]["payment_id"] == (
        "test-payment-001"
    )
    assert save_call["body"]["transaction_hash"] == (
        TRANSACTION_HASH
    )
    assert save_call["headers"]["Authorization"] == (
        "Bearer test-customer-jwt"
    )
