import os
from datetime import datetime, timezone

import MetaTrader5 as mt5

LOGIN = int(os.environ["WELTRADE_LOGIN"])
PASSWORD = os.environ["WELTRADE_PASSWORD"]
SERVER = os.environ["WELTRADE_SERVER"]
TERMINAL_PATH = r"C:\MT5\terminal64.exe"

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
    "H1": mt5.TIMEFRAME_H1,
    "H4": mt5.TIMEFRAME_H4,
}
BARS_TO_CHECK = 3


def main():
    print("PROJECT ALTO - WELTRADE CANDLE ACCESS TEST")
    print("=" * 65)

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

        for symbol in SYMBOLS:
            print("\n" + "=" * 65)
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

            for tf_name, timeframe in TIMEFRAMES.items():
                total_checks += 1
                print(f"\nTIMEFRAME: {tf_name}")

                rates = mt5.copy_rates_from_pos(
                    symbol, timeframe, 1, BARS_TO_CHECK
                )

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
                    timestamp = datetime.fromtimestamp(
                        int(bar["time"]), tz=timezone.utc
                    )
                    print(
                        f"UTC: {timestamp.isoformat()} | "
                        f"O: {bar['open']} | H: {bar['high']} | "
                        f"L: {bar['low']} | C: {bar['close']} | "
                        f"TICKVOL: {bar['tick_volume']}"
                    )

                successful_checks += 1

    finally:
        mt5.shutdown()
        print("\nMT5 CONNECTION CLOSED")

    print("\n" + "=" * 65)
    print("ALTO CANDLE ACCESS TEST SUMMARY")
    print("=" * 65)
    print("TOTAL CHECKS:", total_checks)
    print("SUCCESSFUL CHECKS:", successful_checks)
    print("FAILED CHECKS:", len(failed_checks))

    for failure in failed_checks:
        print("FAILED:", failure)

    if failed_checks:
        raise SystemExit(1)

    print("RESULT: ALL 16 SYMBOL/TIMEFRAME CHECKS PASSED")


if __name__ == "__main__":
    main()
