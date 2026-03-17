from stm32.api.h7foc.controls import *
from stm32.h7foc import *
import os
import subprocess
import time
import sys
from datetime import datetime
import numpy as np
import pathlib
from typing import NamedTuple


##### YOUR CONFIGURATION GOES HERE #####
DEVICE_IP = "10.0.0.254"
BUS_VOLTAGE = 60.0
PHASE_RESISTANCE = 0.5 # A76 lead to lead phase resistance, in ohms
UDP_TIMEOUT_S = 1.0
TCP_TIMEOUT_S = 2.0

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
STM32_REPO = os.getenv("STM32_REPO", r"C:\Users\tstevens\stm32")
FLASHER_PATH = os.path.join(STM32_REPO, "target", "release", "flasher.exe")

d = None


def boot_application() -> None:
    if not os.path.exists(FLASHER_PATH):
        raise RuntimeError(f"flasher binary not found at {FLASHER_PATH}")

    print(f"Attempting to boot application on {DEVICE_IP}...")
    result = subprocess.run(
        [FLASHER_PATH, "boot", "--ip", DEVICE_IP],
        check=False,
        text=True,
        capture_output=True,
    )

    if result.stdout.strip():
        print(result.stdout, end="")
    if result.returncode != 0:
        if result.stderr.strip():
            print(result.stderr, end="")
        raise RuntimeError(f"Failed to boot application on {DEVICE_IP}.")

    time.sleep(0.5)


def get_device() -> Device:
    global d

    if d is None:
        print(f"Connecting to device at {DEVICE_IP}...")
        d = Device(DEVICE_IP, tcp_timeout=TCP_TIMEOUT_S, udp_timeout=UDP_TIMEOUT_S)
        print("Synchronizing device time...")
        try:
            sync_device_time(d)
        except RuntimeError as err:
            print(err)
            boot_application()
            print("Retrying device connection...")
            d = Device(DEVICE_IP, tcp_timeout=TCP_TIMEOUT_S, udp_timeout=UDP_TIMEOUT_S)
            print("Synchronizing device time...")
            sync_device_time(d)
        print("Device ready.")

    return d


def sync_device_time(device: Device) -> None:
    try:
        device.udp_control(h7api.controls.ForceTimeSync(), timeout=UDP_TIMEOUT_S)
    except TimeoutError as err:
        raise RuntimeError(
            f"Timed out waiting for ForceTimeSync response from {DEVICE_IP}."
        ) from err
    except OSError as err:
        raise RuntimeError(
            f"Failed to synchronize device time with {DEVICE_IP}."
        ) from err

def log(command, name) -> str:
    device = get_device()

    sync_device_time(device)
    device.clear_errors()

    print("Starting capture...")
    capture = device.capture(0.5, [(0.1, command)], assume_ptp_sync=True)
    time.sleep(0.5)
    device.udp_control(h7api.controls.Disabled())

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = pathlib.Path("~/Downloads/a76-slow-bringup/").expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{timestamp}_{name}.npy"
    np.save(path, capture.data)

    return np.unique(capture.data["error"])


# Ignore that this code is gross, sorry

class CurrentPulse(NamedTuple):
    bus_voltage: float
    current: float
    phase_resistance: float
    uv_duties: list[int]
    vw_duties: list[int]

def wait_for_key(prompt: str, allowed_keys: set[str]) -> str:
    typed_allowed = "/".join(sorted(allowed_keys))

    while True:
        typed_key = input(f"{prompt}Type {typed_allowed} then press Enter: ").strip().upper()
        normalized_key = "ESC" if typed_key == "ESC" else typed_key
        if normalized_key in allowed_keys:
            return normalized_key
        print(f"Invalid input. Expected one of: {typed_allowed}")

# Phase resistance is lead to lead resistance, about 0.5 ohms for A76
def build_current_pulse_command(current: float) -> CurrentPulse:
    MAX_DUTY = 6_000
    CENTER_DUTY = round(MAX_DUTY / 2)
    volts_per_tick = BUS_VOLTAGE / MAX_DUTY

    target_diff_voltage = current * PHASE_RESISTANCE
    target_diff_ticks = target_diff_voltage / volts_per_tick

    duty_a = round(CENTER_DUTY + (target_diff_ticks / 2))
    duty_b = round(CENTER_DUTY - (target_diff_ticks / 2))

    uv_duties = [duty_a, duty_b, CENTER_DUTY]
    vw_duties = [CENTER_DUTY, duty_a, duty_b]

    return CurrentPulse(
        bus_voltage=BUS_VOLTAGE,
        current=current,
        phase_resistance=PHASE_RESISTANCE,
        uv_duties=uv_duties,
        vw_duties=vw_duties
    )



# Start switching @ 50%, log it and stop after 0.5s
prompt = wait_for_key("Press Y to do 50% duty cycle, log it, and stop after 0.5s, or Esc to abort: ", {"Y", "ESC"})
if prompt == "ESC":
    sys.exit("Aborted.")
log(h7api.controls.ConstantDuty([3000, 3000, 3000]), "constant-duty-50")


# Constant 50% duty cycle
prompt = wait_for_key("Press Y to run continuous 50% duty cycle for scope capture, or Esc to abort: ", {"Y", "ESC"})
if prompt == "ESC":
    sys.exit("Aborted.")
device = get_device()
sync_device_time(device)
device.clear_errors()

print("Sending 50% duty command...")
device.udp_control(h7api.controls.ConstantDuty([3000, 3000, 3000]))
print("Voltage data: ")
print(device.capture(.1).data["voltage"])

prompt = wait_for_key("Press Esc to disable output and abort the script: ", {"ESC"})
if prompt == "ESC":
    device.udp_control(h7api.controls.Disabled())
    sys.exit("Aborted.")

