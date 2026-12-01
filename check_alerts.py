import asyncio
import json
import os
import requests
from pymt5 import MT5WebClient

# --- Configuration ---
NTFY_TOPIC = "https://ntfy.sh/Weltradesyntxalerts"
ALERT_STATE_FILE = "alerts.json"
WELTRADE_LOGIN = int(os.environ["WELTRADE_LOGIN"])
WELTRADE_PASSWORD = os.environ["WELTRADE_PASSWORD"]


async def check_prices():
    """Connects to MT5 WebSocket, checks active alerts, and sends notifications."""
    with open(ALERT_STATE_FILE, "r") as f:
        alerts = json.load(f)

    active_alerts = [a for a in alerts if a.get("active", False)]
    if not active_alerts:
        print("No active alerts. Exiting.")
        return

    client = MT5WebClient(
        uri="wss://web.metatrader.app/terminal",
        auto_reconnect=True,
    )

    async with client:
        # login() only takes login and password — NO server argument
        await client.login(
            login=WELTRADE_LOGIN,
            password=WELTRADE_PASSWORD,
        )
        print("✅ Login successful")

        await client.load_symbols()

        symbols_to_watch = list({a["symbol"] for a in active_alerts})
        valid_symbols = [s for s in symbols_to_watch if s in client.symbol_names]

        if not valid_symbols:
            print("None of the configured symbols were found. Check your alerts.json.")
            print(f"Configured symbols: {symbols_to_watch}")
            print(f"First 20 available symbols: {client.symbol_names[:20]}")
            return

        await client.subscribe_symbols(valid_symbols)
        await asyncio.sleep(3)

        for alert in active_alerts:
            symbol = alert["symbol"]
            target = alert["target"]
            direction = alert["direction"]

            tick = client.get_symbol_tick(symbol)
            if not tick:
                print(f"No tick data received for {symbol} yet. Skipping.")
                continue

            current_price = tick.last
            triggered = (
                (direction == "above" and current_price >= target)
                or (direction == "below" and current_price <= target)
            )

            if triggered:
                print(f"🚨 ALERT TRIGGERED: {symbol} at {current_price} (target {direction} {target})")
                send_persistent_notification(
                    f"🚨 {symbol} hit {current_price} (target {direction} {target})"
                )
            else:
                print(f"Checked {symbol}: current {current_price}, target {direction} {target} – no trigger.")


def send_persistent_notification(message):
    headers = {
        "Title": "Weltrade SyntX Price Alert",
        "Priority": "urgent",
        "Tags": "rotating_light",
    }
    requests.post(NTFY_TOPIC, data=message, headers=headers, timeout=10)


if __name__ == "__main__":
    asyncio.run(check_prices())
