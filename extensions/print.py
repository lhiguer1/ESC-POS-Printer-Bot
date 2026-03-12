import os

import interactions

from config import DEV_GUILD

"Highly recommended - we suggest providing proper debug logging"
from src import logutil

"Change this if you'd like - this labels log messages for debug mode"
logger = logutil.init_logger(os.path.basename(__file__))


class Print(interactions.Extension):
    @interactions.slash_command(
        name="print",
        description="A base command, to expand on",
        scopes=[DEV_GUILD] if DEV_GUILD else None,
    )
    async def print(self, ctx: interactions.SlashContext): ...

    @print.subcommand(sub_cmd_name="message", sub_cmd_description="Message to print.")
    @interactions.slash_option(
        name="message",
        description="Message to print",
        opt_type=interactions.OptionType.STRING,
        required=True,
    )
    async def sub_command_message(self, ctx: interactions.SlashContext, message: str):
        printer_name = os.getenv("PRINTER_NAME")
        if not printer_name:
            await ctx.send("PRINTER_NAME is not configured.", ephemeral=True)
            return

        try:
            from escpos.printer import Win32Raw

            printer = Win32Raw(printer_name)
            printer.text(f"{message}\n")
            printer.cut()
            printer.close()
        except Exception:
            logger.exception("Failed to print message")
            await ctx.send("Failed to print message.", ephemeral=True)
            return

        await ctx.send("Message sent to printer.", ephemeral=True)
