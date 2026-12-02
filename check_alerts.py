
import os
import json
import time
from datetime import datetime, timezone

import MetaTrader5 as mt5
import requests


# ==========================================
# CONFIGURATION
# ==========================================

LOGIN = int(os.environ["WELTRADE_LOGIN"])
PASSWORD = os.environ["WELTRADE_PASSWORD"]
SERVER = os.environ["WELTRADE_SERVER"]

TERMINAL_PATH = r"C:\MT5\terminal64.exe"

ALERTS_FILE = "alerts.json"
NTFY_TOPIC = "https://ntfy.sh/AetherPulse-7Q9M4X"

PRICE_WAIT_SECONDS = 30
PRICE_POLL_INTERVAL = 2


# ==========================================
# LOAD ALERTS
# ==========================================

def load_alerts():
    with open(ALERTS_FILE, "r", encoding="utf-8") as file:
        alerts = json.load(file)

    if not isinstance(alerts, list):
        raise ValueError("alerts.json must contain a JSON list.")

    return alerts


# ==========================================
# SEND NOTIFICATION
# ==========================================

def send_notification(alert, current_price):
    symbol = alert["symbol"]
    direction = alert["direction"].lower()
    target = float(alert["target"])

    timestamp = datetime.now(timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S UTC"
    )

    title = f"AETHERPULSE ALERT: {symbol}"

    message = (
        f"AEtherPulse Market Surveillance\n"
        f"================================\n\n"
        f"Instrument: {symbol}\n"
        f"Current Bid: {current_price:,.2f}\n"
        f"Target: {target:,.2f}\n"
        f"Condition: PRICE {direction.upper()} TARGET\n"
        f"Time: {timestamp}\n\n"
        f"Automated monitoring notification.\n"
        f"This alert repeats on each successful "
        f"five-minute check while the condition "
        f"remains true."
    )

    response = requests.post(
        NTFY_TOPIC,
        data=message.encode("utf-8"),
        headers={
            "Title": title,
            "Priority": "high",
            "Tags": "rotating_light",
        },
        timeout=30,
    )

    response.raise_for_status()

    print(f"NOTIFICATION SENT: {symbol}")
    print(f"Current Bid: {current_price:,.2f}")
    print(f"Target: {target:,.2f}")


# ==========================================
# CHECK TARGET CONDITION
# ==========================================

def condition_is_met(direction, current_price, target):
    if direction == "above":
        return current_price >= target

    if direction == "below":
        return current_price <= target

    raise ValueError(
        f"Unsupported alert direction: {direction}"
    )


# ==========================================
# WAIT FOR LIVE MARKET PRICES
# ==========================================

def get_live_prices(symbols):
    print("\nSelecting active instruments...")

    valid_symbols = []

    for symbol in symbols:
        if mt5.symbol_select(symbol, True):
            print("Selected:", symbol)
            valid_symbols.append(symbol)
        else:
            print(
                f"SELECTION FAILED: {symbol} - "
                f"{mt5.last_error()}"
            )

    print("\nWaiting for live market prices...")
    print(f"Maximum wait: {PRICE_WAIT_SECONDS} seconds")

    live_prices = {}
    start_time = time.monotonic()

    while time.monotonic() - start_time < PRICE_WAIT_SECONDS:

        for symbol in valid_symbols:
            if symbol in live_prices:
                continue

            tick = mt5.symbol_info_tick(symbol)

            if (
                tick is not None
                and tick.time_msc > 0
                and tick.bid > 0
            ):
                live_prices[symbol] = float(tick.bid)

                print(
                    f"LIVE PRICE RECEIVED: {symbol} - "
                    f"{tick.bid:,.2f}"
                )

        if len(live_prices) == len(valid_symbols):
            break

        remaining = PRICE_WAIT_SECONDS - (
            time.monotonic() - start_time
        )

        print(
            f"Waiting... {max(0, int(remaining))} seconds remaining. "
            f"Prices received: {len(live_prices)}/{len(valid_symbols)}"
        )

        time.sleep(PRICE_POLL_INTERVAL)

    return live_prices, valid_symbols


# ==========================================
# MAIN ALERT ENGINE
# ==========================================

def main():
    print("===================================")
    print("AETHERPULSE PRICE ALERT ENGINE")
    print("===================================")

    alerts = load_alerts()

    active_alerts = [
        alert for alert in alerts
        if alert.get("active") is True
    ]

    print("Total alerts:", len(alerts))
    print("Active alerts:", len(active_alerts))

    if not active_alerts:
        print("No active alerts. Nothing to monitor.")
        return

    for alert in active_alerts:
        if alert.get("direction") not in ("above", "below"):
            raise ValueError(
                f"Invalid direction for {alert.get('symbol')}"
            )

        if alert.get("target") is None:
            raise ValueError(
                f"Missing target for {alert.get('symbol')}"
            )

    symbols = list(dict.fromkeys(
        alert["symbol"] for alert in active_alerts
    ))

    print("\nConnecting to Weltrade MT5...")

    if not mt5.initialize(
        path=TERMINAL_PATH,
        login=LOGIN,
        password=PASSWORD,
        server=SERVER,
        timeout=60000,
    ):
        raise RuntimeError(
            f"MT5 initialization failed: {mt5.last_error()}"
        )

    print("MT5 connected successfully.")

    notifications_sent = 0
    conditions_not_met = 0
    errors = []

    try:
        live_prices, selected_symbols = get_live_prices(symbols)

        for symbol in symbols:
            if symbol not in selected_symbols:
                errors.append(
                    f"{symbol}: Could not select instrument."
                )
            elif symbol not in live_prices:
                errors.append(
                    f"{symbol}: No live Bid price received "
                    f"within {PRICE_WAIT_SECONDS} seconds."
                )

        print("\n===================================")
        print("CHECKING ALERT CONDITIONS")
        print("===================================")

        for alert in active_alerts:
            symbol = alert["symbol"]
            direction = alert["direction"].lower()
            target = float(alert["target"])

            print("\n-----------------------------------")
            print("Symbol:", symbol)
            print("Direction:", direction.upper())
            print(f"Target: {target:,.2f}")

            if symbol not in live_prices:
                print("SKIPPED: Live price unavailable.")
                continue

            current_price = live_prices[symbol]

            print(f"Current Bid: {current_price:,.2f}")

            triggered = condition_is_met(
                direction,
                current_price,
                target,
            )

            if triggered:
                print("TARGET CONDITION MET.")

                try:
                    send_notification(
                        alert,
                        current_price,
                    )
                    notifications_sent += 1

                except Exception as error:
                    message = (
                        f"{symbol}: Notification failed: {error}"
                    )
                    print(message)
                    errors.append(message)

            else:
                print("Target condition not met.")
                conditions_not_met += 1

    finally:
        mt5.shutdown()
        print("\nMT5 connection closed.")

    print("\n===================================")
    print("ALERT CHECK SUMMARY")
    print("===================================")
    print("Active alerts:", len(active_alerts))
    print("Notifications sent:", notifications_sent)
    print("Conditions not met:", conditions_not_met)
    print("Errors:", len(errors))

    for error in errors:
        print("ERROR:", error)

    print("===================================")

    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
