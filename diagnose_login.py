
import os
import asyncio
from importlib.metadata import version
from pymt5 import MT5WebClient
from pymt5.exceptions import AuthenticationError

async def main():
    login = os.environ["WELTRADE_LOGIN"]
    password = os.environ["WELTRADE_PASSWORD"]
    uri = os.getenv(
        "PYMT5_SERVER",
        "wss://web.metatrader.app/terminal"
    )

    print("Package version:", version("mt5-web-client"))

    client = MT5WebClient(
        uri=uri,
        auto_reconnect=False,
        timeout=30,
    )

    try:
        async with client:
            print("WebSocket bootstrap: SUCCESS")
            print("Server build:", getattr(client, "server_build", "unavailable"))

            await client.login(
                login=int(login),
                password=password,
            )

            print("Authentication: SUCCESS")

    except AuthenticationError as exc:
        print("Authentication: REJECTED")
        print("Server response:", str(exc))

    except Exception as exc:
        print("Failure type:", type(exc).__name__)

    finally:
        try:
            await client.close()
        except Exception:
            pass

if __name__ == "__main__":
    asyncio.run(main())
