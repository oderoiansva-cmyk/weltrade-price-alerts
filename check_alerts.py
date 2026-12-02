
import asyncio
import json
import os
import sys
import requests

from pymt5 import MT5WebClient

# ==================================================
# CONFIGURATION
# ==================================================

MT5_SERVER = os.getenv(
    "PYMT5_SERVER",
    "wss://web.metatrader.app/terminal"
)

NTFY_TOPIC = os.getenv("NTFY_TOPIC", "").strip()

ALERT_STATE_FILE = "alerts.json"

WELTRADE_LOGIN = os.getenv("WELTRADE_LOGIN", "").strip()
WELTRADE_PASSWORD = os.getenv("WELTRADE_PASSWORD", "")

# Allow a few seconds for live tick updates.
TICK_WAIT_SECONDS = 8

# ==================================================
# NOTIFICATION SYSTEM
# ==================================================

def send_persistent_notification(message):
    """Send an urgent ntfy notification."""

    if not NTFY_TOPIC:
        raise RuntimeError("NTFY_TOPIC GitHub Secret is missing.")

    headers = {
        "Title": "Weltrade SyntX Price Alert",
        "Priority": "urgent",
        "Tags": "rotating_light",
    }

    response = requests.post(
        NTFY_TOPIC,
        data=message.encode("utf-8"),
        headers=headers,
        timeout=15
    )

    response.raise_for_status()

    print("Notification successfully sent to ntfy.")

# ==================================================
# LOAD ALERT CONFIGURATION
# ==================================================

def load_alerts():

    if not os.path.exists(ALERT_STATE_FILE):
        raise FileNotFoundError(
            f"{ALERT_STATE_FILE} was not found."
        )

    with open(ALERT_STATE_FILE, "r", encoding="utf-8") as file:
        alerts = json.load(file)

    if not isinstance(alerts, list):
        raise ValueError("alerts.json must contain a JSON list.")

    for alert in alerts:
        if alert.get("direction") not in ("above", "below"):
            raise ValueError(
                f"Invalid direction in alert {alert.get('id')}"
            )

        if "symbol" not in alert or "target" not in alert:
            raise ValueError(
                f"Alert {alert.get('id')} is missing symbol or target."
            )

        alert["target"] = float(alert["target"])

    return alerts

# ==================================================
# MAIN PRICE CHECKING SYSTEM
# ==================================================

async def check_prices():

    print("=" * 50)
    print("WELTRADE SYNTX PRICE ALERT SYSTEM")
    print("=" * 50)

    # Check credentials before connecting.

    if not WELTRADE_LOGIN or not WELTRADE_LOGIN.isdigit():
        raise ValueError(
            "WELTRADE_LOGIN is missing or is not numeric."
        )

    if not WELTRADE_PASSWORD:
        raise ValueError(
            "WELTRADE_PASSWORD GitHub Secret is missing."
        )

    if not NTFY_TOPIC:
        raise ValueError(
            "NTFY_TOPIC GitHub Secret is missing."
        )

    # Load alerts.

    alerts = load_alerts()

    active_alerts = [
        alert for alert in alerts
        if alert.get("active", False)
    ]

    if not active_alerts:
        print("No active alerts. Exiting.")
        return

    print(f"Active alerts: {len(active_alerts)}")

    symbols_to_watch = sorted({
        alert["symbol"] for alert in active_alerts
    })

    print("Symbols requested:", symbols_to_watch)

    # Store incoming ticks.

    latest_ticks = {}

    # ==================================================
    # CONNECT TO MT5
    # ==================================================

    client = MT5WebClient(
        uri=MT5_SERVER,
        timeout=30,
        auto_reconnect=False
    )

    async with client:

        print("\nConnecting to MT5 Web Terminal...")

        # Authenticate.

        try:
            await client.login(
                login=int(WELTRADE_LOGIN),
                password=WELTRADE_PASSWORD
            )

        except Exception as exc:
            print("\nMT5 AUTHENTICATION FAILED")
            print("Exception:", type(exc).__name__)
            print("Details:", str(exc))
            raise

        print("MT5 authentication successful!")

        # Retrieve account information.

        account = await client.get_account()

        print("MT5 account connection verified.")

        if isinstance(account, dict):
            print(
                "Account currency:",
                account.get("currency", "Not provided")
            )

        # ==================================================
        # LOAD SYMBOLS
        # ==================================================

        print("\nLoading available MT5 symbols...")

        symbols = await client.load_symbols()

        if not symbols:
            raise RuntimeError(
                "MT5 returned an empty symbol list."
            )

        print(f"Available symbols loaded: {len(symbols)}")

        available_names = set(symbols.keys())

        valid_symbols = [
            symbol for symbol in symbols_to_watch
            if symbol in available_names
        ]

        missing_symbols = [
            symbol for symbol in symbols_to_watch
            if symbol not in available_names
        ]

        if missing_symbols:
            print("\nWARNING: Symbols not found:")
            for symbol in missing_symbols:
                print(" -", symbol)

        if not valid_symbols:
            print("\nNo configured symbols were found.")

            print("\nSimilar available symbols:")

            for name in list(symbols.keys())[:40]:
                print(" -", name)

            raise RuntimeError(
                "No valid alert symbols. "
                "Check the exact names in alerts.json."
            )

        print("\nValid symbols:", valid_symbols)

        # ==================================================
        # SUBSCRIBE TO LIVE TICKS
        # ==================================================

        symbol_id_to_name = {
            symbols[name].symbol_id: name
            for name in valid_symbols
        }

        def on_ticks(ticks):

            for tick in ticks:

                symbol_id = tick.get("symbol_id")

                symbol_name = (
                    tick.get("symbol")
                    or symbol_id_to_name.get(symbol_id)
                )

                if symbol_name:
                    latest_ticks[symbol_name] = tick

        # Register callback before subscribing.

        client.on_tick(on_ticks)

        print("\nSubscribing to live price updates...")

        subscription_ids = await client.subscribe_symbols(
            valid_symbols
        )

        print("Subscription request completed.")
        print("Subscribed symbol IDs:", subscription_ids)

        # Wait for live ticks.

        print(
            f"\nWaiting {TICK_WAIT_SECONDS} seconds for price updates..."
        )

        await asyncio.sleep(TICK_WAIT_SECONDS)

        # ==================================================
        # CHECK PRICE CONDITIONS
        # ==================================================

        print("\nChecking configured alerts...")

        for alert in active_alerts:

            symbol = alert["symbol"]
            target = alert["target"]
            direction = alert["direction"]

            tick = latest_ticks.get(symbol)

            if not tick:
                print(
                    f"WARNING: No live tick received for {symbol}."
                )
                continue

            # Prefer last price when supplied.
            # Otherwise use bid as the comparison price.

            current_price = tick.get("last")

            if not current_price:
                current_price = tick.get("bid")

            if not current_price:
                print(
                    f"No usable price received for {symbol}."
                )
                continue

            current_price = float(current_price)

            triggered = (
                direction == "above"
                and current_price >= target
            ) or (
                direction == "below"
                and current_price <= target
            )

            print(
                f"\n{symbol}: {current_price} | "
                f"Target: {direction} {target}"
            )

            if triggered:

                message = (
                    f"🚨 {symbol}\n"
                    f"Current price: {current_price}\n"
                    f"Target: {direction} {target}\n"
                    f"Alert ID: {alert['id']}"
                )

                print("\n🚨 PRICE ALERT TRIGGERED!")

                send_persistent_notification(message)

            else:

                print("Condition not reached.")

        print("\nPrice checking completed successfully.")

# ==================================================
# EXECUTION
# ==================================================

if __name__ == "__main__":

    try:
        asyncio.run(check_prices())

    except Exception as exc:

        print("\nPRICE ALERT SYSTEM FAILED")
        print("Error type:", type(exc).__name__)
        print("Error details:", str(exc))

        sys.exit(1)
