from __future__ import annotations

import subprocess
import sys
import time

import schedule


def run() -> None:
    subprocess.run([sys.executable, "main.py"], check=False)


def main() -> None:
    schedule.every(6).hours.do(run)
    while True:
        schedule.run_pending()
        time.sleep(30)


if __name__ == "__main__":
    main()
