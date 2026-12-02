
import asyncio
import json
import os
import sys
import requests

from pymt5 import MT5WebClient, AuthenticationError

# ==========================================
# CONFIGURATION
# ==========================================

NTFY_TOPIC = "https://ntfy.sh/Weltradesyntxalerts"

ALERT_STATE_FILE = "alerts.json"

MT5_URI = "wss://web.metatrader.app/terminal"

WELTRADE_LOGIN = os.environ.get("WELTRADE_LOGIN", "").strip()
WELTRADE_PASSWORD = os.environ.get("WELTRADE_PASSWORD", "")

# ==========================================
# NOTIFICATION FUNCTION
# ==========================================

def send_persistent_notification(message):

    headers = {
        "Title": "Weltrade SyntX Price Alert",
        "Priority": "urgent",
        "Tags": "rotating_light"
    }

    response = requests.post(
        NTFY_TOPIC,
        data=message.encode("utf-8"),
        headers=headers,
        timeout=15
    )

    response.raise_for_status()

    print("Notification successfully sent to ntfy.")

# ==========================================
# LOAD ALERT CONFIGURATION
# ==========================================

def load_alerts():

    if not os.path.exists(ALERT_STATE_FILE):
        raise FileNotFoundError(
            "alerts.json was not found."
        )

    with open(ALERT_STATE_FILE, "r") as file:
        alerts = json.load(file)

    if not isinstance(alerts, list):
        raise ValueError(
            "alerts.json must contain a JSON list."
        )

    for alert in alerts:
        if alert.get("direction") not in ("above", "below"):
            raise ValueError(
                f"Invalid direction in alert: {alert.get('id')}"
            )

        if alert.get("active", False):
            if alert.get("target") is None:
                raise ValueError(
                    f"Set a target price for {alert.get('symbol')}."
                )

    return alerts

# ==========================================
# MAIN PRICE CHECKING FUNCTION
# ==========================================

async def check_prices():

    print("===================================")
    print("WELTRADE SYNTX PRICE ALERT SYSTEM")
    print("===================================")

    # Check credentials

    if not WELTRADE_LOGIN or not WELTRADE_PASSWORD:
        raise ValueError(
            "Missing WELTRADE_LOGIN or WELTRADE_PASSWORD GitHub Secrets."
        )

    if not WELTRADE_LOGIN.isdigit():
        raise ValueError(
            "WELTRADE_LOGIN must contain your numeric MT5 account number."
        )

    alerts = load_alerts()

    active_alerts = [
        alert for alert in alerts
        if alert.get("active", False)
    ]

    print(f"Configured instruments: {len(alerts)}")
    print(f"Active price alerts: {len(active_alerts)}")

    # ======================================
    # INITIALIZE MT5 CONNECTION
    # ======================================

    client = MT5WebClient(
        uri=MT5_URI,
        timeout=30,
        auto_reconnect=False
    )

    async with client:

        print("Connecting to MT5 Web Terminal...")

        print("WebSocket connected.")
        print(f"MT5 server build: {client.server_build}")

        try:

            await client.login(
                login=int(WELTRADE_LOGIN),
                password=WELTRADE_PASSWORD
            )

        except AuthenticationError as exc:

            print("MT5 AUTHENTICATION FAILED.")
            print(f"Server response: {exc}")

            print(
                "Check your MT5 trading credentials, "
                "account type and Web Terminal server."
            )

            raise

        print("MT5 AUTHENTICATION SUCCESSFUL.")

        # ==================================
        # LOAD AVAILABLE SYMBOLS
        # ==================================

        symbols = await client.load_symbols()

        if not symbols:
            raise RuntimeError(
                "MT5 returned an empty symbol list."
            )

        print(f"Successfully loaded {len(symbols)} symbols.")

        available_symbols = set(symbols.keys())

        # Verify requested instruments

        valid_alerts = []
        missing_symbols = []

        for alert in active_alerts:

            symbol = alert["symbol"]

            if symbol in available_symbols:
                valid_alerts.append(alert)
                print(f"FOUND: {symbol}")

            else:
                missing_symbols.append(symbol)
                print(f"NOT FOUND: {symbol}")

        # Report missing instruments

        if missing_symbols:

            print("\nMissing configured instruments:")

            for symbol in missing_symbols:
                print(f"- {symbol}")

            print(
                "\nCheck the exact names returned by "
                "your Weltrade MT5 account."
            )

        # If no alerts are active, stop after
        # successful authentication and symbol discovery.

        if not active_alerts:

            print("\nNo active alerts.")
            print("MT5 connection and symbol discovery completed.")
            return

        if not valid_alerts:

            raise RuntimeError(
                "None of the active alert symbols are available."
            )

        # ==================================
        # SUBSCRIBE TO LIVE TICKS
        # ==================================

        latest_ticks = {}

        def on_ticks(ticks):

            for tick in ticks:

                symbol = tick.get("symbol")

                if symbol:
                    latest_ticks[symbol] = tick

        client.on_tick(on_ticks)

        symbol_ids = [
            symbols[alert["symbol"]].symbol_id
            for alert in valid_alerts
        ]

        print("\nSubscribing to live price feeds...")

        subscription = await client.subscribe_ticks_managed(
            symbol_ids
        )

        async with subscription:

            # Allow time for initial ticks

            await asyncio.sleep(5)

            # ==================================
            # CHECK EACH ACTIVE ALERT
            # ==================================

            for alert in valid_alerts:

                symbol = alert["symbol"]
                target = float(alert["target"])
                direction = alert["direction"]

                tick = latest_ticks.get(symbol)

                if not tick:
                    tick = client.symbol_info_tick(symbol)

                if not tick:

                    print(
                        f"No live tick received for {symbol}. "
                        "Skipping."
                    )

                    continue

                # Use last price when available.
                # Otherwise use the bid/ask midpoint.

                last = float(tick.get("last") or 0)
                bid = float(tick.get("bid") or 0)
                ask = float(tick.get("ask") or 0)

                if last > 0:
                    current_price = last

                elif bid > 0 and ask > 0:
                    current_price = (bid + ask) / 2

                elif bid > 0:
                    current_price = bid

                elif ask > 0:
                    current_price = ask

                else:
                    print(
                        f"No usable price for {symbol}. Skipping."
                    )
                    continue

                # Compare current price with target

                triggered = (
                    direction == "above"
                    and current_price >= target
                ) or (
                    direction == "below"
                    and current_price <= target
                )

                if triggered:

                    message = (
                        f"🚨 {symbol}\n"
                        f"Current price: {current_price}\n"
                        f"Target: {direction} {target}"
                    )

                    print(message)

                    send_persistent_notification(message)

                else:

                    print(
                        f"CHECKED: {symbol} | "
                        f"Current: {current_price} | "
                        f"Target: {direction} {target} | "
                        f"NOT TRIGGERED"
                    )

        print("\nPrice checking completed.")

# ==========================================
# EXECUTION
# ==========================================

if __name__ == "__main__":

    try:
        asyncio.run(check_prices())

    except Exception as exc:

        print(f"\nSYSTEM ERROR: {type(exc).__name__}: {exc}")

        sys.exit(1)
