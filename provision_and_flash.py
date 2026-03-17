#!/usr/bin/env python3
"""Run provisioner then h7foc with interactive prompts and live cargo output."""
### Dev Notes: 
### The reset timing needs work. The retry on the flashing will work, given a few retryies. The Bootloader is a bit slow to come up, and the script needs to be quick to send the boot command after reset. The ideal solution is to have the flasher send the reset command directly after a failed connection attempt, but for now this is a manual step.


from __future__ import annotations

import shlex
import shutil
import subprocess
import time
import os
from pathlib import Path

STM32_REPO = Path(os.getenv("STM32_REPO", r"C:\Users\tstevens\stm32"))
PROVISIONER_DIR = STM32_REPO / "provisioner"
H7FOC_DIR = STM32_REPO / "h7foc"
FLASHER_DIR = STM32_REPO / "flasher"
ABORT_KEYWORDS = {"abort", "a", "q", "quit", "exit"}
ALREADY_PROVISIONED_MARKERS = {
    "Part already set and --overwrite not specified",
    "MAC already set and --overwrite not specified",
}
UNRECOGNIZED_PART_MARKER = "not recognized; add it to the part number mapping"
TARGET_IP = "10.0.0.254"
BOOTLOADER_READY_RETRIES = 8
BOOTLOADER_READY_DELAY_S = 2.0


def prompt_non_empty(prompt: str) -> str | None:
    """Prompt until non-empty input is received, or return None on user abort."""
    while True:
        value = input(prompt).strip()
        if value.lower() in ABORT_KEYWORDS:
            return None
        if value:
            return value
        print("Value cannot be empty. Type 'abort' to cancel.")


def prompt_continue(prompt: str) -> bool:
    """Wait for Enter to continue, or allow user to abort."""
    value = input(prompt).strip().lower()
    return value not in ABORT_KEYWORDS


def prompt_yes_no(prompt: str) -> bool | None:
    """Prompt for y/n, return True for yes, False for no, None on abort."""
    while True:
        value = input(prompt).strip().lower()
        if value in ABORT_KEYWORDS:
            return None
        if value in {"y", "yes"}:
            return True
        if value in {"n", "no"}:
            return False
        print("Please enter 'y' or 'n'. Type 'abort' to cancel.")


def resolve_cargo_executable() -> str:
    cargo_path = shutil.which("cargo")
    if cargo_path:
        return cargo_path

    fallback = Path.home() / ".cargo" / "bin" / "cargo.exe"
    if fallback.exists():
        return str(fallback)

    raise FileNotFoundError(
        "Could not find 'cargo' in PATH or at ~/.cargo/bin/cargo.exe. "
        "Open a terminal where Rust is configured and try again."
    )


def run_cargo(cargo: str, command: list[str], working_dir: Path) -> int:
    full_command = [cargo] + command
    print("\nRunning command:")
    print("  " + " ".join(shlex.quote(arg) for arg in full_command))
    print(f"Working directory: {working_dir}\n")

    # Keep output attached to this terminal so the user sees cargo logs in real time.
    result = subprocess.run(full_command, cwd=working_dir, check=False)
    return result.returncode


def run_cargo_with_output(cargo: str, command: list[str], working_dir: Path) -> tuple[int, str]:
    """Run cargo command, print stdout/stderr, and return combined output text."""
    full_command = [cargo] + command
    print("\nRunning command:")
    print("  " + " ".join(shlex.quote(arg) for arg in full_command))
    print(f"Working directory: {working_dir}\n")

    result = subprocess.run(
        full_command,
        cwd=working_dir,
        check=False,
        capture_output=True,
        text=True,
    )
    if result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="")
    return result.returncode, f"{result.stdout}\n{result.stderr}"


def wait_for_bootloader(cargo: str) -> bool:
    """Poll flasher info command until the bootloader responds."""
    if not FLASHER_DIR.exists():
        print(f"Flasher directory not found: {FLASHER_DIR}")
        return False

    for attempt in range(1, BOOTLOADER_READY_RETRIES + 1):
        print(
            f"Checking bootloader availability at {TARGET_IP} "
            f"(attempt {attempt}/{BOOTLOADER_READY_RETRIES})..."
        )
        result = subprocess.run(
            [cargo, "run", "--", "--ip", TARGET_IP],
            cwd=FLASHER_DIR,
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            if result.stdout:
                print(result.stdout, end="")
            return True
        if attempt < BOOTLOADER_READY_RETRIES:
            print(f"Bootloader not reachable yet, sending reset to {TARGET_IP} and retrying...")
            subprocess.run(
                [cargo, "run", "--", "--ip", TARGET_IP, "reset"],
                cwd=FLASHER_DIR,
                check=False,
                capture_output=True,
                text=True,
            )
            time.sleep(BOOTLOADER_READY_DELAY_S)

    print("Timed out waiting for bootloader to become reachable over Ethernet.")
    if result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="")
    return False


def main() -> int:
    if not PROVISIONER_DIR.exists():
        print(f"Provisioner directory not found: {PROVISIONER_DIR}")
        return 1
    if not H7FOC_DIR.exists():
        print(f"h7foc directory not found: {H7FOC_DIR}")
        return 1

    print("Type 'abort' at any prompt to cancel.\n")

    try:
        cargo = resolve_cargo_executable()
    except FileNotFoundError as exc:
        print(exc)
        return 1

    new_board = prompt_yes_no("Is this a new board that needs provisioning? [y/n]: ")
    if new_board is None:
        print("Aborted by user.")
        return 0

    if new_board:
        mac = prompt_non_empty("Enter MAC address for --mac: ")
        if mac is None:
            print("Aborted by user.")
            return 0

        if not prompt_continue("Attach the STM-vlink, then press Enter to continue (or type 'abort'): "):
            print("Aborted by user.")
            return 0

        while True:
            part_raw = prompt_non_empty('Enter part number for --part (e.g. "RAI-123456 A"): ')
            if part_raw is None:
                print("Aborted by user.")
                return 0
            part = part_raw.upper()

            provisioner_rc, provisioner_output = run_cargo_with_output(
                cargo,
                ["run", "--", "--mac", mac, "--part", part],
                PROVISIONER_DIR,
            )
            print(f"Provisioner exited with code {provisioner_rc}.")

            if provisioner_rc == 0:
                break
            if any(marker in provisioner_output for marker in ALREADY_PROVISIONED_MARKERS):
                print("Board already has a MAC and part number. Skipping provisioning step.")
                break
            if UNRECOGNIZED_PART_MARKER in provisioner_output:
                print(f"Warning: part number '{part}' was not recognized. Please check for typos and try again.")
                continue
            print("Provisioner failed, so h7foc flashing step will not run.")
            return provisioner_rc

        if not prompt_continue(
            "Detach the STM-vlink, then press Enter to run h7foc (or type 'abort'): "
        ):
            print("Aborted by user after provisioner step.")
            return 0
    else:
        print("Skipping provisioning step — board already provisioned.")

    if not prompt_continue(
        "Connect Ethernet and verify host is on 10.0.0.x/24, then press Enter (or type 'abort'): "
    ):
        print("Aborted by user before h7foc step.")
        return 0

    if not wait_for_bootloader(cargo):
        print("Cannot continue to h7foc flashing because bootloader is not reachable.")
        return 1

    return run_cargo(cargo, ["run"], H7FOC_DIR)


if __name__ == "__main__":
    raise SystemExit(main())
