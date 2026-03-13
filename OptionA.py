#!/usr/bin/env python3
"""
Option A - Windows Chrome check/remediation script.

I have used GPT here to add the robust error handling and logging. The core structure was from me. AI helped with linter checks and library imports.

"""

import json
import logging
import os
import platform
import socket
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Tuple
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


API_TIMEOUT_SECONDS = 30

IT_API_BASE_URL = os.getenv("IT_API_BASE_URL", "https://api.ticketing.wave.com")
IT_API_TOKEN = os.getenv("IT_API_TOKEN", "")
TICKETS_ENDPOINT = os.getenv("IT_TICKETS_ENDPOINT", "/v1/tickets")

LOG_DIR = Path(os.getenv("PROGRAMDATA", r"C:\ProgramData")) / "MDM_Logs"
LOG_FILE = LOG_DIR / "chrome_remediation.log"


def configure_logging():
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[logging.FileHandler(LOG_FILE, encoding="utf-8"), logging.StreamHandler()],
    )


def utc_now_iso():
    return datetime.now(timezone.utc).isoformat()


def get_device_facts():
    return {
        "hostname": socket.gethostname(),
        "os": platform.platform(),
        "timestamp_utc": utc_now_iso(),
    }


def run_command(command: list[str], timeout: int = 180):
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    return result.returncode, result.stdout.strip(), result.stderr.strip()


def chrome_exists():
    checks = [
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    ]
    local_app = os.getenv("LOCALAPPDATA", "")
    if local_app:
        checks.append(Path(local_app) / "Google" / "Chrome" / "Application" / "chrome.exe")
    return any(path.exists() for path in checks)


def install_chrome():
    cmd = [
        "winget",
        "install",
        "--id",
        "Google.Chrome",
        "--exact",
        "--silent",
        "--accept-package-agreements",
        "--accept-source-agreements",
    ]
    code, out, err = run_command(cmd, timeout=600)
    if code == 0:
        return True, out or "winget install finished."
    return False, f"winget exit={code} | stdout={out} | stderr={err}"


def post_ticket(payload: Dict[str, object]):
    if not IT_API_TOKEN:
        return False, "IT_API_TOKEN is not set."

    url = f"{IT_API_BASE_URL.rstrip('/')}{TICKETS_ENDPOINT}"
    body = json.dumps(payload).encode("utf-8")
    req = Request(
        url=url,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {IT_API_TOKEN}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )

    try:
        with urlopen(req, timeout=API_TIMEOUT_SECONDS) as resp:
            response_text = resp.read().decode("utf-8", errors="replace")
            return True, f"HTTP {resp.status} - {response_text}"
    except HTTPError as exc:
        return False, f"HTTP error: {exc.code} {exc.reason}"
    except URLError as exc:
        return False, f"Network error: {exc.reason}"
    except Exception as exc:
        return False, f"Unexpected API error: {exc}"


def create_ticket(title: str, status: str, details: Dict[str, object], manual: bool = False):
    payload = {
        "title": title,
        "status": status,
        "manual_intervention": manual,
        "category": "Endpoint Compliance",
        "source": "MDM Remediation Script",
        "details": details,
    }
    ok, msg = post_ticket(payload)
    if ok:
        logging.info("Ticket logged: %s", msg)
    else:
        logging.error("Ticket logging failed: %s", msg)


def main():
    configure_logging()
    logging.info("Starting script")

    if platform.system().lower() != "windows":
        logging.error("This script is Windows-only.")
        return 2

    started = time.time()
    facts = get_device_facts()

    try:
        if chrome_exists():
            logging.info("Chrome already installed.")
            create_ticket(
                title="Chrome compliance check passed",
                status="resolved",
                details={**facts, "chrome_installed": True, "action": "none"},
            )
            return 0

        logging.warning("Chrome not found. Running winget install.")
        ok, result_msg = install_chrome()
        found_after_install = chrome_exists()

        if ok and found_after_install:
            create_ticket(
                title="Chrome remediated successfully",
                status="resolved",
                details={
                    **facts,
                    "chrome_installed": True,
                    "action": "winget_install",
                    "remediation_result": result_msg,
                    "duration_seconds": round(time.time() - started, 2),
                },
            )
            return 0

        if ok and not found_after_install:
            fail_reason = "winget reported success but chrome.exe is still missing."
        else:
            fail_reason = result_msg

        logging.error("Remediation failed: %s", fail_reason)
        create_ticket(
            title="Manual intervention required: Chrome install failed",
            status="open",
            manual=True,
            details={
                **facts,
                "chrome_installed": found_after_install,
                "action": "winget_install",
                "failure_reason": fail_reason,
                "duration_seconds": round(time.time() - started, 2),
            },
        )
        return 1

    except Exception as exc:
        logging.exception("Unhandled script error: %s", exc)
        create_ticket(
            title="Manual intervention required: script error",
            status="open",
            manual=True,
            details={**facts, "error": str(exc)},
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
