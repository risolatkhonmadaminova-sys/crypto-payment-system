"""
Asynchronous blockchain confirmation in the browser.

TC-E2E-009: The customer payment waits for blockchain confirmation
            (status polling) and then shows the confirmed payment.
TC-E2E-010: "Check Refund Status" for a refund that was already sent
            confirms it without sending a second refund transaction.

The browser wallet and the backend API are mocked.
"""

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait


CUSTOMER_ADDRESS = "0x2222222222222222222222222222222222222222"
MERCHANT_ADDRESS = "0x1111111111111111111111111111111111111111"
TRANSACTION_HASH = "0x" + "b" * 64


INSTALL_MOCKS = """
const account = arguments[0];
const transactionHash = arguments[1];
const pendingChecks = arguments[2];

window.__calls = [];
window.__walletCalls = [];

window.ethereum = {
    request: async ({ method }) => {
        window.__walletCalls.push(method);

        if (method === "eth_requestAccounts" || method === "eth_accounts") {
            return [account];
        }
        if (method === "eth_chainId") {
            return "0xaa36a7";
        }
        if (method === "personal_sign") {
            return "0xmock-signature";
        }
        if (method === "eth_sendTransaction") {
            return transactionHash;
        }
        throw new Error("Unexpected wallet method: " + method);
    }
};

let statusChecks = 0;

const refundPayment = {
    payment_id: "payment-check-001",
    customer_id: 1,
    order_id: "ORDER-CHECK-001",
    amount: "0.01",
    currency: "ETH",
    wallet_address: "0x2222222222222222222222222222222222222222",
    status: "confirmed",
    created_at: "2026-12-20T12:00:00+00:00",
    transaction_hash: null,
    network: null,
    refund_status: "pending_confirmation",
    refund_transaction_hash: transactionHash,
    refund_created_at: "2026-12-20T12:05:00+00:00",
    can_refund: false,
    can_continue_refund: false,
    can_check_refund: true
};

window.fetch = async (input, options = {}) => {
    const url = new URL(
        typeof input === "string" ? input : input.url,
        window.location.href
    );
    const method = options.method || "GET";
    const body = options.body ? JSON.parse(options.body) : null;

    window.__calls.push(method + " " + url.pathname);

    const json = (data, status = 200) => new Response(
        JSON.stringify(data),
        { status, headers: { "Content-Type": "application/json" } }
    );

    // ---------- customer ----------
    if (url.pathname.startsWith("/api/blockchain/balance/")) {
        return json({ balance_eth: "1.25" });
    }
    if (url.pathname === "/api/wallet/challenge") {
        return json({ nonce: "nonce-1", message: "Sign me", expires_at: "x" });
    }
    if (url.pathname === "/api/wallet/verify") {
        return json({ verified: true, access_token: "customer-jwt" });
    }
    if (url.pathname === "/api/payments/customer") {
        return json({
            payment_id: "payment-async-001",
            status: "awaiting_customer_approval"
        }, 201);
    }
    if (url.pathname === "/api/blockchain/prepare-payment/payment-async-001") {
        return json({
            from_address: account,
            to_address: "0x1111111111111111111111111111111111111111",
            value_wei: "10000000000000000",
            chain_id: 11155111
        });
    }
    if (url.pathname === "/api/blockchain/save-transaction") {
        // Not mined yet: the backend answers immediately
        return json({
            payment_id: body.payment_id,
            transaction_hash: body.transaction_hash,
            status: "pending_confirmation",
            transaction_status: "pending",
            network: "sepolia"
        });
    }
    if (url.pathname === "/api/blockchain/payment-status/payment-async-001") {
        statusChecks += 1;
        const confirmed = statusChecks > pendingChecks;
        return json({
            payment_id: "payment-async-001",
            transaction_hash: transactionHash,
            status: confirmed ? "confirmed" : "pending_confirmation",
            transaction_status: confirmed ? "confirmed" : "pending",
            network: "sepolia"
        });
    }

    // ---------- merchant ----------
    if (url.pathname === "/api/merchant/auth/challenge") {
        return json({ nonce: "m-nonce", message: "Sign me", expires_at: "x" });
    }
    if (url.pathname === "/api/merchant/auth/verify") {
        return json({ verified: true, access_token: "merchant-jwt" });
    }
    if (url.pathname === "/api/payments/merchant") {
        return json({ items: [refundPayment], total: 1, skip: 0, limit: 20 });
    }
    if (url.pathname === "/api/refunds/payment-check-001/status") {
        statusChecks += 1;
        const confirmed = statusChecks > pendingChecks;

        if (confirmed) {
            refundPayment.status = "refunded";
            refundPayment.refund_status = "confirmed";
            refundPayment.can_check_refund = false;
        }

        return json({
            payment_id: "payment-check-001",
            transaction_hash: transactionHash,
            amount: "0.01",
            from_address: "0x1111111111111111111111111111111111111111",
            to_address: "0x2222222222222222222222222222222222222222",
            status: confirmed ? "confirmed" : "pending_confirmation",
            payment_status: confirmed ? "refunded" : "confirmed",
            network: "sepolia"
        });
    }

    return json({ detail: "Unexpected test API request: " + url.pathname }, 404);
};
"""


def test_tc_e2e_009_payment_waits_for_blockchain_confirmation(
    browser,
    frontend_url,
):
    """TC-E2E-009: Payment waits for blockchain confirmation, then is confirmed."""

    browser.get(frontend_url)
    browser.execute_script(INSTALL_MOCKS, CUSTOMER_ADDRESS, TRANSACTION_HASH, 1)

    wait = WebDriverWait(browser, 20)

    # Step 1: Connect and verify wallet
    browser.find_element(By.ID, "connectButton").click()
    wait.until(
        lambda driver: driver.find_element(By.ID, "status").text
        == "Wallet connected successfully!"
    )

    browser.find_element(By.ID, "verifyButton").click()
    wait.until(
        lambda driver: driver.find_element(By.ID, "verificationStatus").text
        == "Wallet ownership verified successfully!"
    )

    # Step 2: Pay
    browser.find_element(By.ID, "paymentAmountInput").send_keys("0.01")
    browser.find_element(By.ID, "payButton").click()

    # Step 3: The page shows that it waits for the blockchain
    wait.until(
        lambda driver: "Waiting for blockchain confirmation"
        in driver.find_element(By.ID, "paymentStatus").text
    )

    # Step 4: After the transaction is mined the payment is confirmed
    wait.until(
        lambda driver: driver.find_element(By.ID, "paymentStatus").text
        == "Payment confirmed successfully!"
    )

    calls = browser.execute_script("return window.__calls;")
    status_calls = [
        call for call in calls
        if call == "GET /api/blockchain/payment-status/payment-async-001"
    ]

    # One check while pending, one that returns "confirmed"
    assert len(status_calls) == 2

    wallet_calls = browser.execute_script("return window.__walletCalls;")
    assert wallet_calls.count("eth_sendTransaction") == 1


def test_tc_e2e_010_check_refund_status_sends_no_new_transaction(
    browser,
    frontend_url,
):
    """TC-E2E-010: Checking a sent refund never sends a second refund transaction."""

    browser.get(frontend_url)
    browser.execute_script(INSTALL_MOCKS, MERCHANT_ADDRESS, TRANSACTION_HASH, 1)

    wait = WebDriverWait(browser, 20)

    # Step 1: Merchant login
    browser.find_element(By.ID, "merchantLoginButton").click()
    wait.until(
        lambda driver: driver.find_element(
            By.ID,
            "merchantDashboard",
        ).is_displayed()
    )

    # Step 2: The refund that was already sent offers only a status check
    check_button = wait.until(
        lambda driver: driver.find_element(
            By.CSS_SELECTOR,
            'button[data-refund-action="check"]',
        )
    )
    assert check_button.text == "Check Refund Status"
    assert browser.find_element(By.ID, "pendingRefunds").text == "1"

    # Step 3: Check the status until the refund is confirmed
    check_button.click()

    wait.until(
        lambda driver: driver.find_element(By.ID, "refundStatus").text
        == "Refund confirmed successfully!"
    )

    wait.until(
        lambda driver: "Refunded" in driver.find_element(
            By.CSS_SELECTOR,
            "#paymentsTableBody tr",
        ).text
    )

    # Step 4: No refund transaction was prepared or sent again
    calls = browser.execute_script("return window.__calls;")
    wallet_calls = browser.execute_script("return window.__walletCalls;")

    assert "eth_sendTransaction" not in wallet_calls
    assert not any(call.endswith("/prepare") for call in calls)
    assert "POST /api/refunds/save-transaction" not in calls
