
import os
import json
import sys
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

NTFY_TOPIC = "https://ntfy.sh/Weltradesyntxalerts"

# GitHub Actions checks this script every five minutes.
# Therefore, reminders are sent on every successful check
# while the price remains beyond the target.


# ==========================================
# LOAD ALERT CONFIGURATION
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

    title = f"WELTRADE ALERT: {symbol}"

    message = (
        f"Symbol: {symbol}\n"
        f"Current Bid: {current_price:,.2f}\n"
        f"Target: {target:,.2f}\n"
        f"Condition: PRICE {direction.upper()} TARGET\n"
        f"Time: {timestamp}\n\n"
        f"This alert will repeat on each successful "
        f"five-minute check while the condition remains true."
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
# CHECK PRICE AGAINST TARGET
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
# MAIN ALERT ENGINE
# ==========================================

def main():
    print("===================================")
    print("WELTRADE PRICE ALERT ENGINE")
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

    # Validate active alerts before connecting.
    for alert in active_alerts:
        if alert.get("direction") not in ("above", "below"):
            raise ValueError(
                f"Invalid direction for {alert.get('symbol')}"
            )

        if alert.get("target") is None:
            raise ValueError(
                f"Missing target for {alert.get('symbol')}"
            )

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
        # Select all active instruments.
        for alert in active_alerts:
            symbol = alert["symbol"]

            if not mt5.symbol_select(symbol, True):
                errors.append(
                    f"{symbol}: Symbol selection failed: "
                    f"{mt5.last_error()}"
                )

        # Check each active alert.
        for alert in active_alerts:
            symbol = alert["symbol"]
            direction = alert["direction"].lower()
            target = float(alert["target"])

            print("\n-----------------------------------")
            print("Checking:", symbol)
            print("Direction:", direction.upper())
            print(f"Target: {target:,.2f}")

            if not mt5.symbol_select(symbol, True):
                print("SKIPPED: Could not select symbol.")
                continue

            tick = mt5.symbol_info_tick(symbol)

            if tick is None or tick.time_msc <= 0 or tick.bid <= 0:
                error = (
                    f"{symbol}: No valid live Bid price. "
                    f"MT5 error: {mt5.last_error()}"
                )
                print(error)
                errors.append(error)
                continue

            current_price = float(tick.bid)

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

    # ======================================
    # FINAL RESULTS
    # ======================================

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
