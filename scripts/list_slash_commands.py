#!/usr/bin/env python3
"""
List Discord slash commands for this bot.

Examples:
  python scripts/list_slash_commands.py --scope global
  python scripts/list_slash_commands.py --scope guild --guild-id 123456789012345678
  python scripts/list_slash_commands.py --scope both --guild-id 123456789012345678 --json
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
TYPE_LABELS = {
    1: "slash",
    2: "user",
    3: "message",
}


async def api_request(session: aiohttp.ClientSession, method: str, path: str):
    async with session.request(method, f"{API_BASE}{path}") as response:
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


def print_scope(scope_label: str, commands: list[dict]):
    print(f"\n[{scope_label}] {len(commands)} command(s)")
    if not commands:
        return

    for command in sorted(commands, key=lambda c: str(c.get("name", "")).lower()):
        command_type = int(command.get("type", CHAT_INPUT_TYPE))
        type_label = TYPE_LABELS.get(command_type, str(command_type))
        name = str(command.get("name", "<unnamed>"))
        command_id = str(command.get("id", ""))
        description = str(command.get("description", "")).strip()
        options = command.get("options") or []
        line = f"- {name} ({command_id}) [{type_label}]"
        if description:
            line += f" - {description}"
        if options and isinstance(options, list):
            line += f" (options: {len(options)})"
        print(line)


async def async_main() -> int:
    parser = argparse.ArgumentParser(description="List Discord slash commands.")
    parser.add_argument(
        "--scope",
        choices=("global", "guild", "both"),
        default="global",
        help="Which command scope(s) to list. Default: global",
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
        "--all-types",
        action="store_true",
        help="Include non-slash application commands.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output JSON instead of human-readable text.",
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

        output: dict[str, list[dict]] = {}
        for scope_label, guild_id in targets:
            path = command_list_path(application_id, guild_id)
            commands = await api_request(session, "GET", path)
            if not args.all_types:
                commands = [c for c in commands if int(c.get("type", CHAT_INPUT_TYPE)) == CHAT_INPUT_TYPE]
            output[scope_label] = commands

        if args.json:
            print(json.dumps(output, indent=2))
            return 0

        for scope_label, commands in output.items():
            print_scope(scope_label, commands)
        return 0


def main() -> int:
    return asyncio.run(async_main())


if __name__ == "__main__":
    sys.exit(main())
