#!/usr/bin/env python3
"""

macOS FileVault compliance script.

"""

import csv
import json
import logging
import os
import platform
import socket
import subprocess
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DATA_DIR = Path.home() / ".filevault_compliance"
ASSET_CSV_PATH = Path(
    os.getenv("ASSET_CSV_PATH", str(DEFAULT_DATA_DIR / "assets.csv"))
)
LOG_FILE = Path(
    os.getenv("FILEVAULT_LOG_PATH", str(DEFAULT_DATA_DIR / "filevault_compliance.log"))
)

# API endpoints for disabled FileVault reporting
DEFAULT_EMAIL_API_URL = "https://api.reporting.wave.com/filevault/notify"
DEFAULT_TICKET_API_URL = "https://api.tickets.wave.com/filevault/ticket"
EMAIL_API_URL = os.getenv("FILEVAULT_EMAIL_API_URL", DEFAULT_EMAIL_API_URL)
TICKET_API_URL = os.getenv("FILEVAULT_TICKET_API_URL", DEFAULT_TICKET_API_URL)


def configure_logging():
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[logging.FileHandler(LOG_FILE, encoding="utf-8"), logging.StreamHandler()],
    )


def utc_now_iso():
    return datetime.now(timezone.utc).isoformat()


def run_command(command, timeout=30):
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    return result.returncode, result.stdout.strip(), result.stderr.strip()


def get_serial_number():
    code, out, err = run_command(["system_profiler", "SPHardwareDataType"])
    if code != 0:
        raise RuntimeError(f"Could not get serial number: {err}")
    for line in out.splitlines():
        if "Serial Number" in line:
            return line.split(":")[-1].strip()
    raise RuntimeError("Serial Number line not found in system_profiler output.")


def get_console_user():
    code, out, _ = run_command(["stat", "-f", "%Su", "/dev/console"])
    if code == 0 and out:
        return out
    return "unknown_user"


def get_filevault_state():
    code, out, err = run_command(["fdesetup", "status"])
    if code != 0:
        raise RuntimeError(f"fdesetup status failed: {err}")
    text = out.lower()
    if "filevault is on" in text:
        return "enabled"
    if "filevault is off" in text:
        return "disabled"
    return "unknown"


def ensure_asset_csv_exists():
    ASSET_CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    if ASSET_CSV_PATH.exists():
        return

    fields = [
        "serial_number",
        "hostname",
        "assigned_user",
        "last_filevault_check_utc",
        "filevault_state",
    ]
    with ASSET_CSV_PATH.open("w", newline="", encoding="utf-8") as file_handle:
        writer = csv.DictWriter(file_handle, fieldnames=fields)
        writer.writeheader()


def update_asset_record(serial_number, hostname, assigned_user, filevault_state):
    ensure_asset_csv_exists()
    rows = []
    found = False

    with ASSET_CSV_PATH.open("r", newline="", encoding="utf-8") as file_handle:
        reader = csv.DictReader(file_handle)
        for row in reader:
            if row.get("serial_number") == serial_number:
                row["hostname"] = hostname
                row["assigned_user"] = assigned_user
                row["last_filevault_check_utc"] = utc_now_iso()
                row["filevault_state"] = filevault_state
                found = True
            rows.append(row)

    if not found:
        rows.append(
            {
                "serial_number": serial_number,
                "hostname": hostname,
                "assigned_user": assigned_user,
                "last_filevault_check_utc": utc_now_iso(),
                "filevault_state": filevault_state,
            }
        )

    fields = [
        "serial_number",
        "hostname",
        "assigned_user",
        "last_filevault_check_utc",
        "filevault_state",
    ]
    with ASSET_CSV_PATH.open("w", newline="", encoding="utf-8") as file_handle:
        writer = csv.DictWriter(file_handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _post_json(url, payload):
    """POST JSON payload to API URL. Returns (success, error_message)."""
    try:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            if 200 <= resp.status < 300:
                return True, None
            return False, f"HTTP {resp.status}"
    except urllib.error.URLError as e:
        return False, str(e)
    except Exception as e:
        return False, str(e)


def send_user_notification_email(details):
    """Send email to user that configuration changes are needed; IT will contact them."""
    if not EMAIL_API_URL:
        logging.info("EMAIL_API_URL not set, skipping user notification.")
        return
    payload = {
        "to": details.get("assigned_user", "unknown_user"),
        "subject": "Configuration System Changes Required",
        "body": (
            "Configuration system changes need to be made on your device. "
            "IT will be in contact with you shortly."
        ),
        "device_serial": details.get("serial_number"),
        "hostname": details.get("hostname"),
    }
    ok, err = _post_json(EMAIL_API_URL, payload)
    if ok:
        logging.info("User notification email sent successfully.")
    else:
        logging.error("Failed to send user notification: %s", err)


def log_it_ticket(details):
    """Log a ticket to IT with endpoint details and corrective work required."""
    if not TICKET_API_URL:
        logging.info("TICKET_API_URL not set, skipping IT ticket.")
        return
    payload = {
        "title": "FileVault Disabled - Corrective Work Required",
        "description": (
            "FileVault is disabled on this endpoint. Corrective work is required "
            "to enable disk encryption and ensure compliance."
        ),
        "endpoint_details": {
            "serial_number": details.get("serial_number"),
            "hostname": details.get("hostname"),
            "assigned_user": details.get("assigned_user"),
            "filevault_state": details.get("filevault_state"),
            "timestamp_utc": details.get("timestamp_utc"),
        },
    }
    ok, err = _post_json(TICKET_API_URL, payload)
    if ok:
        logging.info("IT ticket logged successfully.")
    else:
        logging.error("Failed to log IT ticket: %s", err)


def log_non_compliance_actions(device_details):
    logging.warning(
        "FileVault is not enabled. User notification and IT ticket sent. Details: %s",
        device_details,
    )


def main():
    configure_logging()
    logging.info("Starting script")

    if platform.system().lower() != "darwin":
        logging.error("This script is macOS-only.")
        return 2

    try:
        serial_number = get_serial_number()
        hostname = socket.gethostname()
        assigned_user = get_console_user()
        filevault_state = get_filevault_state()

        details = {
            "serial_number": serial_number,
            "hostname": hostname,
            "assigned_user": assigned_user,
            "filevault_state": filevault_state,
            "timestamp_utc": utc_now_iso(),
        }
        logging.info("Collected endpoint details: %s", details)

        update_asset_record(
            serial_number=serial_number,
            hostname=hostname,
            assigned_user=assigned_user,
            filevault_state=filevault_state,
        )
        logging.info("Asset CSV updated: %s", ASSET_CSV_PATH)

        if filevault_state == "enabled":
            logging.info("FileVault enabled. Compliance passed.")
            return 0

        log_non_compliance_actions(details)
        send_user_notification_email(details)
        log_it_ticket(details)
        return 1

    except Exception as exc:
        logging.exception("Unhandled script error: %s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
