"""
TC-E2E-008: Attempt to access the merchant dashboard
without successful authentication.

The browser wallet and the backend API are mocked.
In each scenario the merchant login is rejected, so the
dashboard must stay hidden and no payment data may be requested.
"""

import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait


WALLET_ADDRESS = "0x3333333333333333333333333333333333333333"


def install_rejecting_mocks(browser, failing_path, error_detail):
    browser.execute_script(
        """
        const account = arguments[0];
        const failingPath = arguments[1];
        const errorDetail = arguments[2];

        window.ethereum = {
            request: async ({ method }) => {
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

        window.__deniedFetchCalls = [];

        window.fetch = async (input, options = {}) => {
            const url = new URL(
                typeof input === "string" ? input : input.url,
                window.location.href
            );

            window.__deniedFetchCalls.push(url.pathname);

            const jsonResponse = (data, status = 200) => {
                return new Response(JSON.stringify(data), {
                    status,
                    headers: {
                        "Content-Type": "application/json"
                    }
                });
            };

            if (url.pathname === failingPath) {
                return jsonResponse({ detail: errorDetail }, 400);
            }

            if (url.pathname === "/api/merchant/auth/challenge") {
                return jsonResponse({
                    nonce: "test-merchant-nonce",
                    message: "Test merchant verification message",
                    expires_at: "2026-12-01T12:00:00+00:00"
                });
            }

            return jsonResponse(
                { detail: "Unexpected test API request" },
                404
            );
        };
        """,
        WALLET_ADDRESS,
        failing_path,
        error_detail,
    )


@pytest.mark.parametrize(
    "failing_path, error_detail",
    [
        # Wallet is not the configured merchant wallet
        (
            "/api/merchant/auth/challenge",
            "Wallet is not the configured merchant wallet",
        ),
        # Signature does not belong to the merchant wallet
        (
            "/api/merchant/auth/verify",
            "Signature does not belong to merchant wallet",
        ),
    ],
)
def test_tc_e2e_008_dashboard_stays_hidden_when_login_rejected(
    browser,
    frontend_url,
    failing_path,
    error_detail,
):
    browser.get(frontend_url)

    install_rejecting_mocks(browser, failing_path, error_detail)

    browser.find_element(
        By.ID,
        "merchantLoginButton",
    ).click()

    WebDriverWait(browser, 10).until(
        lambda driver: driver.find_element(
            By.ID,
            "merchantStatus",
        ).text == "Merchant login failed: " + error_detail
    )

    dashboard = browser.find_element(
        By.ID,
        "merchantDashboard",
    )

    assert not dashboard.is_displayed()

    calls = browser.execute_script(
        "return window.__deniedFetchCalls;"
    )

    # Payment data must never be requested without a Merchant JWT.
    assert "/api/payments/merchant" not in calls
