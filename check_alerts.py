import asyncio
import json
import os
import requests
from pymt5 import MT5WebClient

# --- Configuration ---
NTFY_TOPIC = "https://ntfy.sh/Weltradesyntxalerts"  # Replace with your topic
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

    # Initialize the pymt5 client (no local terminal needed)
    client = MT5WebClient(
        uri="wss://web.metatrader.app/terminal",
        auto_reconnect=True,
    )

    try:
        # Login is a separate step
        await client.login(login=WELTRADE_LOGIN, password=WELTRADE_PASSWORD)
        
        # Load symbol cache to resolve symbol names correctly
        await client.load_symbols()

        # Subscribe to the symbols we need
        symbols_to_watch = list({a["symbol"] for a in active_alerts})
        # Filter to only symbols that exist in the loaded cache
        valid_symbols = [s for s in symbols_to_watch if s in client.symbol_names]
        if not valid_symbols:
            print("None of the configured symbols were found. Check your alerts.json.")
            return
            
        await client.subscribe_symbols(valid_symbols)

        # Wait briefly for tick data to arrive
        await asyncio.sleep(3)

        for alert in active_alerts:
            symbol = alert["symbol"]
            target = alert["target"]
            direction = alert["direction"]  # "above" or "below"

            # Get the latest tick from the client's cache
            tick = client.get_symbol_tick(symbol)
            if not tick:
                print(f"No tick data received for {symbol} yet. Skipping.")
                continue
                
            current_price = tick.last

            triggered = (direction == "above" and current_price >= target) or \
                        (direction == "below" and current_price <= target)

            if triggered:
                print(f"🚨 ALERT TRIGGERED: {symbol} at {current_price} (target {direction} {target})")
                send_persistent_notification(
                    f"🚨 {symbol} hit {current_price} (target {direction} {target})"
                )
            else:
                print(f"Checked {symbol}: current {current_price}, target {direction} {target} – no trigger.")
    finally:
        await client.disconnect()

def send_persistent_notification(message):
    """Sends an urgent notification that will ring until dismissed."""
    headers = {
        "Title": "Weltrade SyntX Price Alert",
        "Priority": "urgent",  # Enables persistent ringing in the ntfy app
        "Tags": "rotating_light",
    }
    requests.post(NTFY_TOPIC, data=message, headers=headers, timeout=10)

if __name__ == "__main__":
    asyncio.run(check_prices())
