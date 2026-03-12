#!/usr/bin/env python3
"""
Clear Discord slash commands for this bot.

Examples:
  python scripts/clear_slash_commands.py --scope global --yes
  python scripts/clear_slash_commands.py --scope guild --guild-id 123456789012345678 --name print
  python scripts/clear_slash_commands.py --scope both --guild-id 123456789012345678 --dry-run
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
CHAT_INPUT_TYPE = 1  # Slash command type


async def api_request(
    session: aiohttp.ClientSession,
    method: str,
    path: str,
    payload: dict | None = None,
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
        # Fallback endpoint for some token/app setups.
        user_data = await api_request(session, "GET", "/users/@me")
        return str(user_data["id"])


def command_list_path(application_id: str, guild_id: str | None) -> str:
    if guild_id:
        return f"/applications/{application_id}/guilds/{guild_id}/commands"
    return f"/applications/{application_id}/commands"


def filter_commands(
    commands: list[dict],
    names: set[str],
    ids: set[str],
) -> list[dict]:
    slash_commands = [c for c in commands if c.get("type") == CHAT_INPUT_TYPE]
    if not names and not ids:
        return slash_commands

    selected = []
    for command in slash_commands:
        command_name = str(command.get("name", "")).lower()
        command_id = str(command.get("id", ""))
        if command_name in names or command_id in ids:
            selected.append(command)
    return selected


def print_targets(scope_label: str, commands: list[dict]):
    print(f"\n[{scope_label}] {len(commands)} command(s) selected:")
    for command in commands:
        print(f"  - {command.get('name')} ({command.get('id')})")


async def async_main() -> int:
    parser = argparse.ArgumentParser(description="Delete Discord slash commands.")
    parser.add_argument(
        "--scope",
        choices=("global", "guild", "both"),
        default="global",
        help="Where to clear commands. Default: global",
    )
    parser.add_argument(
        "--guild-id",
        help="Guild ID for --scope guild or --scope both.",
    )
    parser.add_argument(
        "--name",
        action="append",
        default=[],
        help="Delete only commands with this name. Repeatable.",
    )
    parser.add_argument(
        "--id",
        dest="command_ids",
        action="append",
        default=[],
        help="Delete only commands with this ID. Repeatable.",
    )
    parser.add_argument(
        "--token",
        help="Discord bot token. Defaults to TOKEN from environment/.env.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be deleted without deleting.",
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

    names = {name.strip().lower() for name in args.name if name.strip()}
    ids = {command_id.strip() for command_id in args.command_ids if command_id.strip()}

    timeout = aiohttp.ClientTimeout(total=30)
    headers = {"Authorization": f"Bot {token}"}
    async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
        application_id = await resolve_application_id(session)

        targets: list[tuple[str, str | None]] = []
        if args.scope in {"global", "both"}:
            targets.append(("global", None))
        if args.scope in {"guild", "both"}:
            targets.append((f"guild:{args.guild_id}", args.guild_id))

        selected_by_scope: list[tuple[str, str | None, list[dict]]] = []
        total = 0
        for scope_label, guild_id in targets:
            list_path = command_list_path(application_id, guild_id)
            commands = await api_request(session, "GET", list_path)
            selected = filter_commands(commands, names, ids)
            selected_by_scope.append((scope_label, guild_id, selected))
            total += len(selected)
            print_targets(scope_label, selected)

        if total == 0:
            print("\nNo matching slash commands found.")
            return 0

        if args.dry_run:
            print("\nDry run complete. Nothing deleted.")
            return 0

        if not args.yes:
            answer = input(f"\nDelete {total} command(s)? Type 'yes' to continue: ").strip()
            if answer.lower() != "yes":
                print("Aborted.")
                return 0

        failures = 0
        for scope_label, guild_id, commands in selected_by_scope:
            for command in commands:
                command_id = str(command["id"])
                command_name = str(command.get("name", command_id))
                delete_path = f"{command_list_path(application_id, guild_id)}/{command_id}"
                try:
                    await api_request(session, "DELETE", delete_path)
                    print(f"Deleted [{scope_label}] {command_name} ({command_id})")
                except Exception as exc:
                    failures += 1
                    print(f"Failed [{scope_label}] {command_name} ({command_id}): {exc}")

        if failures:
            print(f"\nFinished with {failures} failure(s).")
            return 1

        print("\nDone.")
        return 0


def main() -> int:
    return asyncio.run(async_main())


if __name__ == "__main__":
    sys.exit(main())
