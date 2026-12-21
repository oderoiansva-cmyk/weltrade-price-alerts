"""Read-only ALTO v3.1.4 H1/H4 structural snapshot from Weltrade MT5."""
import os
from datetime import datetime, timezone
import MetaTrader5 as mt5
from alto_structure import build_structure, alignment_state, format_stamp

SYMBOLS = ["FX Vol 80", "SFX Vol 40", "FX Vol 60", "FX Vol 20",
           "FX Vol 99", "SFX Vol 20", "SFX Vol 99", "FX Vol 40"]
TIMEFRAMES = {"H1": mt5.TIMEFRAME_H1, "H4": mt5.TIMEFRAME_H4}
HISTORY_BARS = 3000
TERMINAL_PATH = r"C:\MT5\terminal64.exe"

def main():
    login = int(os.environ["WELTRADE_LOGIN"])
    password = os.environ["WELTRADE_PASSWORD"]
    server = os.environ["WELTRADE_SERVER"]
    if not mt5.initialize(path=TERMINAL_PATH, login=login, password=password, server=server, timeout=60000):
        raise RuntimeError(f"MT5 initialization failed: {mt5.last_error()}")
    try:
        account = mt5.account_info()
        if account is None:
            raise RuntimeError(f"Account verification failed: {mt5.last_error()}")
        print("PROJECT ALTO - READ-ONLY STRUCTURAL SNAPSHOT")
        print("Server:", account.server)
        print("Generated UTC:", datetime.now(timezone.utc).isoformat())
        print("Source logic: ALTO_MultiSymbol_Monitor_v3_1_4.mq5")
        print("No orders or external messages are sent.")
        failures = []
        for symbol in SYMBOLS:
            print("\n" + "=" * 68)
            print(symbol)
            if not mt5.symbol_select(symbol, True):
                failures.append(f"{symbol}: symbol selection failed {mt5.last_error()}")
                print("SYMBOL UNAVAILABLE")
                continue
            states = {}
            for name, timeframe in TIMEFRAMES.items():
                rates = mt5.copy_rates_from_pos(symbol, timeframe, 1, HISTORY_BARS)
                if rates is None or len(rates) < 100:
                    failures.append(f"{symbol} {name}: insufficient candle data")
                    print(f"{name}: DATA UNAVAILABLE")
                    states[name] = "INSUFFICIENT"
                    continue
                info = mt5.symbol_info(symbol)
                digits = info.digits if info else 5
                result = build_structure(rates, history_bars=HISTORY_BARS, digits=digits)
                states[name] = result.state
                print(f"{name}: {result.state}")
                print("  Closed candles retrieved:", len(rates))
                print("  Finalized swings retained:", len(result.swings))
                if result.reason:
                    print("  Reason:", result.reason)
                for item in result.sequence:
                    print("  ", item)
                if result.swings:
                    last = result.swings[-1]
                    print(f"  Latest pivot: {last.kind} {last.price:.{digits}f} @ {format_stamp(last.time)}")
            valid = all(states.get(tf) not in ("INSUFFICIENT", None) for tf in ("H1", "H4"))
            print("ALIGNMENT:", alignment_state(states.get("H1", "INSUFFICIENT"),
                                                 states.get("H4", "INSUFFICIENT"), valid))
        print("\n" + "=" * 68)
        print("SYMBOL/TIMEFRAME CHECKS:", len(SYMBOLS) * len(TIMEFRAMES))
        print("DATA FAILURES:", len(failures))
        for failure in failures:
            print("FAILURE:", failure)
        if failures:
            raise SystemExit(1)
    finally:
        mt5.shutdown()

if __name__ == "__main__":
    main()
