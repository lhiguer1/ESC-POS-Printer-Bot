# ESC/POS Printer Bot

A Discord bot that sends text, files, and images to a Windows ESC/POS printer.

## Features

- `/print message` prints a text message.
- `/print file` downloads a text file attachment and prints its contents.
- `/print image` downloads an image attachment, resizes it to printer width, and prints it.
- `/status` shows printer spooler status, queue count, and key status flags.

## Requirements

- Windows machine with the target printer installed.
- Python 3.10+ recommended.
- A Discord bot token.

## Installation

1. Create and activate a virtual environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

1. Create `.env` from `.env.example` and set:

```env
TOKEN="your-discord-bot-token"
PRINTER_NAME="your-windows-printer-name"
PRINTER_PROFILE="TM-T88V"
```

1. (Optional) Set slash-command scope in `config.py`:

- `DEV_GUILD = MISSING` for global commands.
- `DEV_GUILD = 123456789012345678` for one test guild.

## Run

```bash
python main.py
```

## Commands

- `/print message message:<text>`
- `/print file file:<attachment>`
- `/print image image:<attachment>`
- `/status`

All command responses are ephemeral.

## Project Structure

- `main.py` bootstraps the bot and dynamically loads extensions in `extensions/`.
- `extensions/print.py` contains print commands.
- `extensions/status.py` contains printer status command.
- Files in `extensions/` starting with `_` are not loaded.

## Notes

- `PRINTER_NAME` must match the exact Windows printer name.
- `PRINTER_PROFILE` should match your printer model profile from `python-escpos`. Check `python-escpos` documentation for [available printers](https://python-escpos.readthedocs.io/en/latest/printer_profiles/available-profiles.html).
- If `/status` fails, verify printer installation and Windows spooler availability.
