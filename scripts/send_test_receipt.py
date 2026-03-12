#!/usr/bin/env python3
"""
Send a test receipt to the configured ESC/POS printer.

Examples:
  python scripts/send_test_receipt.py
  python scripts/send_test_receipt.py --message "Kitchen test"
  python scripts/send_test_receipt.py --image .\\franky.jpg
"""

import argparse
import os
import sys
from datetime import datetime
from io import BytesIO
from pathlib import Path

try:
    from dotenv import load_dotenv
except Exception:  # pragma: no cover
    load_dotenv = None


def main() -> int:
    parser = argparse.ArgumentParser(description="Print a test receipt.")
    parser.add_argument(
        "--message",
        default="Test print from ESCPOS Printer Bot",
        help="Message line to include in receipt.",
    )
    parser.add_argument(
        "--image",
        help="Optional image path to print on the receipt.",
    )
    parser.add_argument(
        "--printer-name",
        help="Override PRINTER_NAME.",
    )
    parser.add_argument(
        "--printer-profile",
        help="Override PRINTER_PROFILE.",
    )
    parser.add_argument(
        "--feed-lines",
        type=int,
        default=2,
        help="How many blank lines to feed before cutting.",
    )
    parser.add_argument(
        "--no-cut",
        action="store_true",
        help="Do not send cut command.",
    )
    args = parser.parse_args()

    if load_dotenv:
        load_dotenv()

    printer_name = (args.printer_name or os.getenv("PRINTER_NAME", "")).strip()
    printer_profile = (args.printer_profile or os.getenv("PRINTER_PROFILE", "")).strip()

    if not printer_name:
        print("PRINTER_NAME is not configured. Set it in .env or pass --printer-name.")
        return 1
    if not printer_profile:
        print("PRINTER_PROFILE is not configured. Set it in .env or pass --printer-profile.")
        return 1

    image_obj = None
    if args.image:
        image_path = Path(args.image)
        if not image_path.exists() or not image_path.is_file():
            print(f"Image file not found: {image_path}")
            return 1
        image_bytes = image_path.read_bytes()
        try:
            from PIL import Image

            image_obj = Image.open(BytesIO(image_bytes))
        except Exception as exc:
            print(f"Could not read image: {exc}")
            return 1

    try:
        from escpos.printer import Win32Raw
    except Exception as exc:
        print(f"python-escpos is unavailable: {exc}")
        return 1

    printer = None
    try:
        printer = Win32Raw(printer_name, profile=printer_profile)
        now = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
        separator = "-" * 32

        printer.text("TEST RECEIPT\n")
        printer.text(f"{separator}\n")
        printer.text(f"Time: {now}\n")
        printer.text(f"Printer: {printer_name}\n")
        printer.text(f"Profile: {printer_profile}\n")
        printer.text(f"Message: {args.message}\n")
        printer.text(f"{separator}\n")

        if image_obj is not None:
            max_width = int(printer.profile.profile_data["media"]["width"]["pixels"])
            if image_obj.width > max_width:
                new_height = max(1, (image_obj.height * max_width) // image_obj.width)
                try:
                    from PIL import Image as PILImage

                    resample = PILImage.Resampling.LANCZOS if hasattr(PILImage, "Resampling") else PILImage.LANCZOS
                    image_obj = image_obj.resize((max_width, new_height), resample)
                except Exception:
                    image_obj = image_obj.resize((max_width, new_height))
            printer.image(image_obj)
            printer.text("\n")

        printer.text("0123456789\n")
        printer.text("abcdefghijklmnopqrstuvwxyz\n")
        printer.text(f"{separator}\n")
        printer.text("End of test.\n")
        printer.text("\n" * max(0, args.feed_lines))
        if not args.no_cut:
            printer.cut()
    except Exception as exc:
        print(f"Failed to print test receipt: {exc}")
        return 1
    finally:
        if image_obj is not None:
            try:
                image_obj.close()
            except Exception:
                pass
        if printer is not None:
            try:
                printer.close()
            except Exception:
                pass

    print("Test receipt sent.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
