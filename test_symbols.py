import os
import time
import MetaTrader5 as mt5

LOGIN = int(os.environ["WELTRADE_LOGIN"])
PASSWORD = os.environ["WELTRADE_PASSWORD"]
SERVER = os.environ["WELTRADE_SERVER"]

TERMINAL_PATH = r"C:\MT5\terminal64.exe"

WATCHLIST = [
    "FX Vol 80",
    "SFX Vol 40",
    "FX Vol 60",
    "FX Vol 20",
    "FX Vol 99",
    "SFX Vol 20",
    "SFX Vol 99",
    "FX Vol 40",
    "SFX Vol 60",
    "SFX Vol 80",
]

print("===================================")
print("WELTRADE LIVE PRICE TEST")
print("===================================")

if not mt5.initialize(
    path=TERMINAL_PATH,
    login=LOGIN,
    password=PASSWORD,
    server=SERVER,
    timeout=60000
):
    print("INITIALIZATION FAILED:", mt5.last_error())
    raise SystemExit(1)

terminal = mt5.terminal_info()

print("Terminal connected:", terminal.connected if terminal else "Unknown")
print("Server:", SERVER)

print("\nSelecting", len(WATCHLIST), "instruments...")

for symbol in WATCHLIST:
    if not mt5.symbol_select(symbol, True):
        print("SELECTION FAILED:", symbol, mt5.last_error())
    else:
        print("Selected:", symbol)

print("\nWaiting 20 seconds for market data...")

for second in range(1, 11):
    time.sleep(2)
    print("Elapsed:", second * 2, "seconds")

print("\n===================================")
print("LIVE PRICE RESULTS")
print("===================================")

successful = 0
fx_vol_40_bid_verified = False
sfx_vol_60_bid_verified = False
sfx_vol_80_bid_verified = False

for symbol in WATCHLIST:
    tick = mt5.symbol_info_tick(symbol)

    print("\nSymbol:", symbol)

    if tick is None:
        print("Tick unavailable:", mt5.last_error())
        continue

    print("Bid:", tick.bid)
    print("Ask:", tick.ask)
    print("Last:", tick.last)
    print("Tick timestamp:", tick.time)
    print("Timestamp milliseconds:", tick.time_msc)

    valid_bid = tick.time_msc > 0 and tick.bid > 0

    if valid_bid:
        print("LIVE BID RECEIVED")
        successful += 1
        if symbol == "FX Vol 40":
            fx_vol_40_bid_verified = True
        if symbol == "SFX Vol 60":
            sfx_vol_60_bid_verified = True
        if symbol == "SFX Vol 80":
            sfx_vol_80_bid_verified = True
    else:
        print("NO VALID LIVE BID TICK")

print("\n===================================")
print("VALID LIVE BID COUNT:", successful, "OF", len(WATCHLIST))
print("FX VOL 40 LIVE BID VERIFIED:", fx_vol_40_bid_verified)
print("SFX VOL 60 LIVE BID VERIFIED:", sfx_vol_60_bid_verified)
print("SFX VOL 80 LIVE BID VERIFIED:", sfx_vol_80_bid_verified)
print("===================================")

mt5.shutdown()

if not fx_vol_40_bid_verified:
    raise SystemExit("FX Vol 40 did not return a valid live Bid price.")

if not sfx_vol_60_bid_verified:
    raise SystemExit("SFX Vol 60 did not return a valid live Bid price.")

if not sfx_vol_80_bid_verified:
    raise SystemExit("SFX Vol 80 did not return a valid live Bid price.")

if successful == 0:
    raise SystemExit("No valid live Bid prices received.")
