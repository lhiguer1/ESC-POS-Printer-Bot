import os

import interactions

from config import DEV_GUILD

"Highly recommended - we suggest providing proper debug logging"
from src import logutil

"Change this if you'd like - this labels log messages for debug mode"
logger = logutil.init_logger(os.path.basename(__file__))


STATUS_FLAGS = {
    "PRINTER_STATUS_PAUSED": "paused",
    "PRINTER_STATUS_ERROR": "error",
    "PRINTER_STATUS_PENDING_DELETION": "pending deletion",
    "PRINTER_STATUS_PAPER_JAM": "paper jam",
    "PRINTER_STATUS_PAPER_OUT": "paper out",
    "PRINTER_STATUS_MANUAL_FEED": "manual feed",
    "PRINTER_STATUS_PAPER_PROBLEM": "paper problem",
    "PRINTER_STATUS_OFFLINE": "offline",
    "PRINTER_STATUS_NOT_AVAILABLE": "not available",
    "PRINTER_STATUS_DOOR_OPEN": "door open",
    "PRINTER_STATUS_OUT_OF_MEMORY": "out of memory",
    "PRINTER_STATUS_USER_INTERVENTION": "user intervention required",
    "PRINTER_STATUS_SERVER_UNKNOWN": "server unknown",
}

CRITICAL_FLAGS = {
    "offline",
    "error",
    "paper jam",
    "paper out",
    "paper problem",
    "door open",
    "not available",
    "out of memory",
    "user intervention required",
    "server unknown",
}


def _decode_status_flags(win32print, status_code: int) -> list[str]:
    if status_code == 0:
        return ["ready"]

    flags = []
    for constant_name, label in STATUS_FLAGS.items():
        constant = getattr(win32print, constant_name, 0)
        if constant and status_code & constant:
            flags.append(label)

    return flags or [f"unknown({status_code})"]


def _overall_state(flags: list[str]) -> str:
    if "ready" in flags:
        return "ready"
    if any(flag in CRITICAL_FLAGS for flag in flags):
        return "attention needed"
    return "busy"


class Status(interactions.Extension):
    @interactions.slash_command(
        "status",
        description="Show the configured printer status",
        scopes=[DEV_GUILD] if DEV_GUILD else None,
    )
    async def status_cmd(self, ctx: interactions.SlashContext):
        printer_name = os.getenv("PRINTER_NAME")
        if not printer_name:
            await ctx.send("PRINTER_NAME is not configured.", ephemeral=True)
            return

        try:
            import win32print

            handle = win32print.OpenPrinter(printer_name)
            try:
                info = win32print.GetPrinter(handle, 2)
            finally:
                win32print.ClosePrinter(handle)
        except Exception:
            logger.exception("Failed to get printer status")
            await ctx.send(f"Failed to get status for `{printer_name}`.", ephemeral=True)
            return

        status_code = int(info.get("Status") or 0)
        flags = _decode_status_flags(win32print, status_code)
        jobs = int(info.get("cJobs") or 0)
        spooler_status = info.get("pStatus")
        state = _overall_state(flags)

        lines = [
            f"Printer: `{printer_name}`",
            f"State: **{state}**",
            f"Status flags: {', '.join(flags)}",
            f"Queued jobs: `{jobs}`",
        ]
        if spooler_status:
            lines.append(f"Spooler status: `{spooler_status}`")

        await ctx.send("\n".join(lines), ephemeral=True)
