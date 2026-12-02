
import asyncio
import os
from importlib.metadata import version

from pymt5 import MT5WebClient, AuthenticationError

async def main():
    login = os.environ.get("WELTRADE_LOGIN", "").strip()
    password = os.environ.get("WELTRADE_PASSWORD", "")

    print("Package version:", version("mt5-web-client"))
    print("Login secret present:", bool(login))
    print("Login numeric:", login.isdigit())
    print("Password secret present:", bool(password))

    if not login.isdigit() or not password:
        raise ValueError("GitHub Secrets are missing or incorrectly formatted.")

    client = MT5WebClient(
        uri="wss://web.metatrader.app/terminal",
        timeout=30
    )

    async with client:
        print("WebSocket connected successfully")
        print("MT5 server build:", client.server_build)

        try:
            await client.login(
                login=int(login),
                password=password
            )
            print("MT5 AUTHENTICATION SUCCESSFUL")

        except AuthenticationError as exc:
            print("MT5 AUTHENTICATION REJECTED")
            print("Error:", str(exc))
            raise

if __name__ == "__main__":
    asyncio.run(main())
