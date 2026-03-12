#!/usr/bin/env python3
"""
Force-sync Discord application commands by re-bulk-overwriting the same set.

Examples:
  python scripts/sync_slash_commands.py --scope global --dry-run
  python scripts/sync_slash_commands.py --scope guild --guild-id 123456789012345678 --yes
  python scripts/sync_slash_commands.py --scope both --guild-id 123456789012345678 --yes
"""

import argparse
import asyncio
import json
import os
import sys

import aiohttp
try:
    from dotenv import load_dotenv
except Exception:  # pragma: no cover
    load_dotenv = None


API_BASE = "https://discord.com/api/v10"
CHAT_INPUT_TYPE = 1
SYNC_KEYS = (
    "name",
    "name_localizations",
    "type",
    "description",
    "description_localizations",
    "options",
    "default_member_permissions",
    "dm_permission",
    "nsfw",
    "integration_types",
    "contexts",
)


async def api_request(
    session: aiohttp.ClientSession,
    method: str,
    path: str,
    payload: object | None = None,
):
    headers = {}
    if payload is not None:
        headers["Content-Type"] = "application/json"

    async with session.request(
        method,
        f"{API_BASE}{path}",
        headers=headers,
        json=payload,
    ) as response:
        text = await response.text(encoding="utf-8", errors="replace")
        if response.status >= 400:
            raise RuntimeError(f"{method} {path} failed ({response.status}): {text}")

    if not text:
        return None
    return json.loads(text)


async def resolve_application_id(session: aiohttp.ClientSession) -> str:
    try:
        app_data = await api_request(session, "GET", "/oauth2/applications/@me")
        return str(app_data["id"])
    except Exception:
        user_data = await api_request(session, "GET", "/users/@me")
        return str(user_data["id"])


def command_list_path(application_id: str, guild_id: str | None) -> str:
    if guild_id:
        return f"/applications/{application_id}/guilds/{guild_id}/commands"
    return f"/applications/{application_id}/commands"


def command_to_payload(command: dict) -> dict:
    payload = {}
    for key in SYNC_KEYS:
        if key in command and command[key] is not None:
            payload[key] = command[key]
    if "type" not in payload:
        payload["type"] = CHAT_INPUT_TYPE
    return payload


async def async_main() -> int:
    parser = argparse.ArgumentParser(description="Re-sync Discord application commands.")
    parser.add_argument(
        "--scope",
        choices=("global", "guild", "both"),
        default="global",
        help="Which scope(s) to sync. Default: global",
    )
    parser.add_argument(
        "--guild-id",
        help="Guild ID for guild/both scope.",
    )
    parser.add_argument(
        "--token",
        help="Discord bot token. Defaults to TOKEN from environment/.env.",
    )
    parser.add_argument(
        "--slash-only",
        action="store_true",
        help="Sync only slash commands (type 1).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be synced without modifying commands.",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Skip confirmation prompt.",
    )
    args = parser.parse_args()

    if load_dotenv:
        load_dotenv()

    if args.scope in {"guild", "both"} and not args.guild_id:
        parser.error("--guild-id is required for --scope guild or --scope both")

    token = args.token or os.getenv("TOKEN")
    if not token:
        parser.error("No token found. Set TOKEN in .env or pass --token.")

    timeout = aiohttp.ClientTimeout(total=30)
    headers = {"Authorization": f"Bot {token}"}
    async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
        application_id = await resolve_application_id(session)
        targets: list[tuple[str, str | None]] = []
        if args.scope in {"global", "both"}:
            targets.append(("global", None))
        if args.scope in {"guild", "both"}:
            targets.append((f"guild:{args.guild_id}", args.guild_id))

        payloads: list[tuple[str, str, list[dict]]] = []
        total = 0
        for scope_label, guild_id in targets:
            path = command_list_path(application_id, guild_id)
            existing = await api_request(session, "GET", path)
            if args.slash_only:
                existing = [c for c in existing if int(c.get("type", CHAT_INPUT_TYPE)) == CHAT_INPUT_TYPE]
            payload = [command_to_payload(command) for command in existing]
            payloads.append((scope_label, path, payload))
            total += len(payload)
            print(f"[{scope_label}] {len(payload)} command(s) prepared")

        if args.dry_run:
            print("Dry run complete. Nothing changed.")
            return 0

        if not args.yes:
            answer = input(
                f"Sync {total} command(s) across {len(payloads)} scope(s)? Type 'yes' to continue: "
            ).strip()
            if answer.lower() != "yes":
                print("Aborted.")
                return 0

        failures = 0
        for scope_label, path, payload in payloads:
            try:
                result = await api_request(session, "PUT", path, payload=payload)
                count = len(result) if isinstance(result, list) else 0
                print(f"[{scope_label}] synced {count} command(s)")
            except Exception as exc:
                failures += 1
                print(f"[{scope_label}] sync failed: {exc}")

        if failures:
            print(f"Finished with {failures} failure(s).")
            return 1

        print("Done.")
        return 0


def main() -> int:
    return asyncio.run(async_main())


if __name__ == "__main__":
    sys.exit(main())
