import os
import time
from datetime import datetime, timezone

import MetaTrader5 as mt5

LOGIN = int(os.environ["WELTRADE_LOGIN"])
PASSWORD = os.environ["WELTRADE_PASSWORD"]
SERVER = os.environ["WELTRADE_SERVER"]
TERMINAL_PATH = r"C:\\MT5\\terminal64.exe"

SYMBOLS = [
    "FX Vol 80",
    "SFX Vol 40",
    "FX Vol 60",
    "FX Vol 20",
    "FX Vol 99",
    "SFX Vol 20",
    "SFX Vol 99",
    "FX Vol 40",
]

TIMEFRAMES = {
    "H1": (mt5.TIMEFRAME_H1, 3600),
    "H4": (mt5.TIMEFRAME_H4, 14400),
}
BARS_TO_CHECK = 3


def utc_string(epoch):
    return datetime.fromtimestamp(int(epoch), tz=timezone.utc).isoformat()


def main():
    print("PROJECT ALTO - WELTRADE CANDLE ACCESS + TIME ALIGNMENT TEST")
    print("=" * 72)
    runner_before = time.time()
    print("RUNNER UTC BEFORE MT5:", utc_string(runner_before))

    if not mt5.initialize(
        path=TERMINAL_PATH,
        login=LOGIN,
        password=PASSWORD,
        server=SERVER,
        timeout=60000,
    ):
        raise RuntimeError(f"MT5 initialization failed: {mt5.last_error()}")

    total_checks = 0
    successful_checks = 0
    failed_checks = []

    try:
        account = mt5.account_info()
        if account is None:
            raise RuntimeError(f"Account verification failed: {mt5.last_error()}")

        print("MT5 CONNECTION: SUCCESS")
        print("ACCOUNT SERVER:", account.server)
        print("\nTIME ALIGNMENT DIAGNOSTICS")
        print("All epoch values are rendered as UTC. Tick time is the broker-provided quote timestamp.")
        print("Runner/tick difference is diagnostic only; stale quotes must not be treated as clock offsets.")

        for symbol in SYMBOLS:
            print("\n" + "=" * 72)
            print("SYMBOL:", symbol)

            if not mt5.symbol_select(symbol, True):
                error = mt5.last_error()
                print("SYMBOL SELECTION: FAILED", error)
                for tf_name in TIMEFRAMES:
                    total_checks += 1
                    failed_checks.append(
                        f"{symbol} {tf_name}: symbol selection failed: {error}"
                    )
                continue

            print("SYMBOL SELECTION: SUCCESS")
            tick = mt5.symbol_info_tick(symbol)
            runner_now = time.time()

            if tick is None or not getattr(tick, "time", 0):
                print("LATEST TICK: UNAVAILABLE", mt5.last_error())
                tick_epoch = None
            else:
                tick_epoch = int(tick.time)
                print("RUNNER UTC:", utc_string(runner_now))
                print("LATEST TICK UTC:", utc_string(tick_epoch))
                print("RUNNER MINUS TICK SECONDS:", round(runner_now - tick_epoch, 3))
                print("TICK AGE SECONDS:", round(runner_now - tick_epoch, 3))

            for tf_name, (timeframe, seconds) in TIMEFRAMES.items():
                total_checks += 1
                print(f"\nTIMEFRAME: {tf_name}")
                rates = mt5.copy_rates_from_pos(symbol, timeframe, 1, BARS_TO_CHECK)

                if rates is None or len(rates) < BARS_TO_CHECK:
                    error = mt5.last_error()
                    count = 0 if rates is None else len(rates)
                    print(
                        f"CANDLE RETRIEVAL: FAILED "
                        f"(received {count}/{BARS_TO_CHECK})"
                    )
                    print("MT5 ERROR:", error)
                    failed_checks.append(
                        f"{symbol} {tf_name}: received {count}/{BARS_TO_CHECK}; {error}"
                    )
                    continue

                print("CANDLE RETRIEVAL: SUCCESS")
                print("CLOSED CANDLES RETURNED:", len(rates))
                for bar in rates:
                    print(
                        f"BAR OPEN UTC: {utc_string(bar['time'])} | "
                        f"O: {bar['open']} | H: {bar['high']} | "
                        f"L: {bar['low']} | C: {bar['close']} | "
                        f"TICKVOL: {bar['tick_volume']}"
                    )

                latest_closed = int(rates[-1]["time"])
                print("LATEST CLOSED BAR OPEN UTC:", utc_string(latest_closed))
                if tick_epoch is not None:
                    tick_bucket = (tick_epoch // seconds) * seconds
                    expected_last_closed = tick_bucket - seconds
                    print("TICK-BASED CURRENT BAR OPEN UTC:", utc_string(tick_bucket))
                    print("TICK-BASED EXPECTED LAST CLOSED OPEN UTC:", utc_string(expected_last_closed))
                    print("LATEST CLOSED BAR OFFSET FROM EXPECTED (SECONDS):", latest_closed - expected_last_closed)

                successful_checks += 1

    finally:
        runner_after = time.time()
        print("\nRUNNER UTC AFTER MT5:", utc_string(runner_after))
        mt5.shutdown()
        print("MT5 CONNECTION CLOSED")

    print("\n" + "=" * 72)
    print("ALTO CANDLE ACCESS + TIME ALIGNMENT SUMMARY")
    print("=" * 72)
    print("TOTAL CHECKS:", total_checks)
    print("SUCCESSFUL CHECKS:", successful_checks)
    print("FAILED CHECKS:", len(failed_checks))
    for failure in failed_checks:
        print("FAILED:", failure)

    if failed_checks:
        raise SystemExit(1)

    print("RESULT: ALL 16 SYMBOL/TIMEFRAME CHECKS PASSED")
    print("IMPORTANT: Review tick age and bar offsets before relying on candle-close scheduling.")


if __name__ == "__main__":
    main()
