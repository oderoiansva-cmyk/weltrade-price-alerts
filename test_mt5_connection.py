<CodeBlock language="python" editable>
import os
import MetaTrader5 as mt5

LOGIN = int(os.environ["WELTRADE_LOGIN"])
PASSWORD = os.environ["WELTRADE_PASSWORD"]
SERVER = os.environ["WELTRADE_SERVER"]

TERMINAL_PATH = r"C:\MT5\terminal64.exe"

print("===================================")
print("WELTRADE OFFICIAL MT5 CONNECTION")
print("===================================")

print("Initializing MT5 terminal...")

if not mt5.initialize(
    path=TERMINAL_PATH,
    login=LOGIN,
    password=PASSWORD,
    server=SERVER,
    timeout=60000
):
    print("INITIALIZATION FAILED")
    print("Error:", mt5.last_error())
    raise SystemExit(1)

print("MT5 INITIALIZATION SUCCESSFUL")

account = mt5.account_info()

if account is None:
    print("ACCOUNT INFORMATION UNAVAILABLE")
    print("Error:", mt5.last_error())
    mt5.shutdown()
    raise SystemExit(1)

print("ACCOUNT AUTHENTICATED")
print("Server:", account.server)
print("Trade allowed:", account.trade_allowed)
print("Connected:", account.trade_expert)

print("===================================")
print("CONNECTION TEST PASSED")
print("===================================")

mt5.shutdown()
</CodeBlock>
