import os
from io import BytesIO

import aiohttp
import interactions
from PIL import Image

from config import DEV_GUILD

"Highly recommended - we suggest providing proper debug logging"
from src import logutil

"Change this if you'd like - this labels log messages for debug mode"
logger = logutil.init_logger(os.path.basename(__file__))


class Print(interactions.Extension):
    @interactions.slash_command(
        name="print",
        description="Print messages, files, or images.",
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
        printer_profile = os.getenv("PRINTER_PROFILE")
        if not printer_name:
            await ctx.send("PRINTER_NAME is not configured.", ephemeral=True)
            return

        try:
            from escpos.printer import Win32Raw

            printer = Win32Raw(printer_name, profile=printer_profile)
            printer.text(f"{message}\n")
            printer.cut()
            printer.close()
        except Exception:
            logger.exception("Failed to print message")
            await ctx.send("Failed to print message.", ephemeral=True)
            return

        await ctx.send("Message sent to printer.", ephemeral=True)

    @print.subcommand(sub_cmd_name="file", sub_cmd_description="File to print.")
    @interactions.slash_option(
        name="file",
        description="File to print",
        opt_type=interactions.OptionType.ATTACHMENT,
        required=True,
    )
    async def sub_command_file(self, ctx: interactions.SlashContext, file: interactions.Attachment):
        printer_name = os.getenv("PRINTER_NAME")
        printer_profile = os.getenv("PRINTER_PROFILE")
        if not printer_name:
            await ctx.send("PRINTER_NAME is not configured.", ephemeral=True)
            return

        try:
            timeout = aiohttp.ClientTimeout(total=15)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(file.url) as response:
                    response.raise_for_status()
                    file_text = await response.text(encoding="utf-8", errors="replace")

            from escpos.printer import Win32Raw

            printer = Win32Raw(printer_name, profile=printer_profile)
            printer.text(f"{file_text}\n")
            printer.cut()
            printer.close()
        except Exception:
            logger.exception("Failed to print file")
            await ctx.send("Failed to print file.", ephemeral=True)
            return

        await ctx.send("File sent to printer.", ephemeral=True)

    @print.subcommand(sub_cmd_name="image", sub_cmd_description="Image to print.")
    @interactions.slash_option(
        name="image",
        description="Image to print",
        opt_type=interactions.OptionType.ATTACHMENT,
        required=True,
    )
    async def sub_command_image(self, ctx: interactions.SlashContext, image: interactions.Attachment):
        printer_name = os.getenv("PRINTER_NAME")
        printer_profile = os.getenv("PRINTER_PROFILE")
        if not printer_name:
            await ctx.send("PRINTER_NAME is not configured.", ephemeral=True)
            return

        try:
            timeout = aiohttp.ClientTimeout(total=15)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(image.url) as response:
                    response.raise_for_status()
                    image_bytes = await response.read()

            from escpos.printer import Win32Raw

            printer = Win32Raw(printer_name, profile=printer_profile)
            max_width = int(printer.profile.profile_data["media"]["width"]["pixels"])

            with Image.open(BytesIO(image_bytes)) as pil_image:
                if pil_image.width > max_width:
                    new_height = max(1, (pil_image.height * max_width) // pil_image.width)
                    if hasattr(Image, "Resampling"):
                        pil_image = pil_image.resize((max_width, new_height), Image.Resampling.LANCZOS)
                    else:
                        pil_image = pil_image.resize((max_width, new_height), Image.LANCZOS)

                printer.image(pil_image)
                printer.cut()
                printer.close()
        except Exception:
            logger.exception("Failed to print image")
            await ctx.send("Failed to print image.", ephemeral=True)
            return

        await ctx.send("Image sent to printer.", ephemeral=True)
