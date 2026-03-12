#!/usr/bin/env python3
"""
Validate environment and local dependencies for this bot.

Examples:
  python scripts/env_check.py
  python scripts/env_check.py --check-token
"""

import argparse
import asyncio
import os
import sys

import aiohttp
try:
    from dotenv import load_dotenv
except Exception:  # pragma: no cover
    load_dotenv = None


API_BASE = "https://discord.com/api/v10"


async def api_get(path: str, token: str):
    timeout = aiohttp.ClientTimeout(total=30)
    headers = {"Authorization": f"Bot {token}"}
    async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
        async with session.get(f"{API_BASE}{path}") as response:
            text = await response.text(encoding="utf-8", errors="replace")
            if response.status >= 400:
                raise RuntimeError(f"GET {path} failed ({response.status}): {text}")
            return text


def ok(message: str):
    print(f"[OK] {message}")


def warn(message: str):
    print(f"[WARN] {message}")


def fail(message: str):
    print(f"[FAIL] {message}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate bot environment configuration.")
    parser.add_argument(
        "--check-token",
        action="store_true",
        help="Call Discord API to validate TOKEN.",
    )
    args = parser.parse_args()

    if load_dotenv:
        load_dotenv()

    failures = 0

    token = os.getenv("TOKEN", "").strip()
    printer_name = os.getenv("PRINTER_NAME", "").strip()
    printer_profile = os.getenv("PRINTER_PROFILE", "").strip()
    dev_guild = os.getenv("DEV_GUILD", "").strip()

    if token:
        ok("TOKEN is set")
    else:
        fail("TOKEN is missing")
        failures += 1

    if printer_name:
        ok("PRINTER_NAME is set")
    else:
        fail("PRINTER_NAME is missing")
        failures += 1

    if printer_profile:
        ok("PRINTER_PROFILE is set")
    else:
        fail("PRINTER_PROFILE is missing")
        failures += 1

    if dev_guild:
        if dev_guild.isdigit():
            ok("DEV_GUILD appears valid (numeric)")
        else:
            warn("DEV_GUILD is set but is not numeric")
    else:
        warn("DEV_GUILD not set (global command scope may take longer to update)")

    try:
        import interactions  # noqa: F401

        ok("discord-py-interactions import works")
    except Exception as exc:
        fail(f"discord-py-interactions import failed: {exc}")
        failures += 1

    try:
        import dotenv  # noqa: F401

        ok("python-dotenv import works")
    except Exception as exc:
        fail(f"python-dotenv import failed: {exc}")
        failures += 1

    try:
        import escpos  # noqa: F401

        ok("python-escpos import works")
    except Exception as exc:
        fail(f"python-escpos import failed: {exc}")
        failures += 1

    try:
        import PIL  # noqa: F401

        ok("Pillow import works")
    except Exception as exc:
        fail(f"Pillow import failed: {exc}")
        failures += 1

    try:
        import win32print

        ok("pywin32/win32print import works")
        if printer_name:
            flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
            printers = win32print.EnumPrinters(flags, None, 2)
            names = {
                str(p.get("pPrinterName"))
                for p in printers
                if isinstance(p, dict) and p.get("pPrinterName")
            }
            if printer_name in names:
                ok("Configured printer is installed")
            else:
                fail("Configured printer not found in Windows printer list")
                failures += 1
    except Exception as exc:
        fail(f"pywin32/win32print check failed: {exc}")
        failures += 1

    if args.check_token and token:
        try:
            body = asyncio.run(api_get("/users/@me", token))
            ok(f"TOKEN validated via Discord API: {body}")
        except Exception as exc:
            fail(f"TOKEN API validation failed: {exc}")
            failures += 1

    if failures:
        print(f"\nEnvironment check finished with {failures} failure(s).")
        return 1

    print("\nEnvironment check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
