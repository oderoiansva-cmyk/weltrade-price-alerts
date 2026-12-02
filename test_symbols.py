
import os
import re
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
]

def normalize(value):
    return re.sub(r"[^a-z0-9]", "", value.lower())

print("===================================")
print("WELTRADE SYNTX SYMBOL DISCOVERY")
print("===================================")

if not mt5.initialize(
    path=TERMINAL_PATH,
    login=LOGIN,
    password=PASSWORD,
    server=SERVER,
    timeout=60000
):
    print("MT5 INITIALIZATION FAILED:", mt5.last_error())
    raise SystemExit(1)

available = mt5.symbols_get()

if available is None:
    print("SYMBOL DISCOVERY FAILED:", mt5.last_error())
    mt5.shutdown()
    raise SystemExit(1)

print("Total server symbols:", len(available))

for requested in WATCHLIST:
    target = normalize(requested)

    matches = [
        symbol for symbol in available
        if target in normalize(symbol.name)
    ]

    print("\nRequested:", requested)

    if not matches:
        print("No matching broker symbol found.")
        continue

    for symbol in matches:
        selected = mt5.symbol_select(symbol.name, True)
        tick = mt5.symbol_info_tick(symbol.name)

        print("Broker symbol:", symbol.name)
        print("Selectable:", selected)

        if tick is not None:
            print("Bid:", tick.bid)
            print("Ask:", tick.ask)
            print("Last:", tick.last)
        else:
            print("Tick unavailable:", mt5.last_error())

mt5.shutdown()

print("\n===================================")
print("SYMBOL DISCOVERY COMPLETE")
print("===================================")
