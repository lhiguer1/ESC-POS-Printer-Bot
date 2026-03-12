#!/usr/bin/env python3
"""
Run local diagnostics for Windows printer setup used by the bot.

Example:
  python scripts/printer_diagnostics.py
"""

import os
import sys

try:
    from dotenv import load_dotenv
except Exception:  # pragma: no cover
    load_dotenv = None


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


def decode_status_flags(win32print, status_code: int) -> list[str]:
    if status_code == 0:
        return ["ready"]

    flags = []
    for constant_name, label in STATUS_FLAGS.items():
        constant = getattr(win32print, constant_name, 0)
        if constant and status_code & constant:
            flags.append(label)
    return flags or [f"unknown({status_code})"]


def printer_names(win32print) -> list[str]:
    flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
    printers = win32print.EnumPrinters(flags, None, 2)
    names = []
    for printer in printers:
        if isinstance(printer, dict):
            name = printer.get("pPrinterName")
            if name:
                names.append(str(name))
    return sorted(set(names), key=str.lower)


def check(condition: bool, message: str) -> bool:
    label = "OK" if condition else "FAIL"
    print(f"[{label}] {message}")
    return condition


def main() -> int:
    if load_dotenv:
        load_dotenv()

    failures = 0

    printer_name = os.getenv("PRINTER_NAME", "").strip()
    printer_profile = os.getenv("PRINTER_PROFILE", "").strip()

    if not check(bool(printer_name), "PRINTER_NAME is set"):
        failures += 1
    if not check(bool(printer_profile), "PRINTER_PROFILE is set"):
        failures += 1

    try:
        import win32print
    except Exception as exc:
        print(f"[FAIL] pywin32/win32print unavailable: {exc}")
        return failures + 1

    names = printer_names(win32print)
    check(True, f"Detected printers: {len(names)}")
    for name in names:
        print(f"  - {name}")

    if printer_name:
        exists = printer_name in names
        if not check(exists, f"Configured printer exists: {printer_name}"):
            failures += 1
        if exists:
            try:
                handle = win32print.OpenPrinter(printer_name)
                try:
                    info = win32print.GetPrinter(handle, 2)
                finally:
                    win32print.ClosePrinter(handle)
                status_code = int(info.get("Status") or 0)
                jobs = int(info.get("cJobs") or 0)
                flags = decode_status_flags(win32print, status_code)
                print(f"[INFO] Status flags: {', '.join(flags)}")
                print(f"[INFO] Queued jobs: {jobs}")
                pstatus = info.get("pStatus")
                if pstatus:
                    print(f"[INFO] Spooler status: {pstatus}")
            except Exception as exc:
                failures += 1
                print(f"[FAIL] Could not query printer status: {exc}")

    if printer_name and printer_profile:
        try:
            from escpos.printer import Win32Raw

            escpos_printer = Win32Raw(printer_name, profile=printer_profile)
            try:
                max_width = int(escpos_printer.profile.profile_data["media"]["width"]["pixels"])
            finally:
                escpos_printer.close()
            print(f"[OK] ESC/POS profile loaded ({printer_profile}), width={max_width}px")
        except Exception as exc:
            failures += 1
            print(f"[FAIL] ESC/POS profile check failed: {exc}")

    if failures:
        print(f"\nDiagnostics completed with {failures} failure(s).")
        return 1

    print("\nDiagnostics passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
