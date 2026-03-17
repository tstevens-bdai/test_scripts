from stm32.h7foc import *
import subprocess
import os

# Get the path to the flasher binary
stm32_repo = os.getenv("STM32_REPO", r"C:\Users\tstevens\stm32")
flasher_path = os.path.join(stm32_repo, "target", "release", "flasher.exe")

ip_address = input("Enter IP address: ")
if ip_address:
    print("Using IP address: ", ip_address)
else:
    ip_address = "10.0.0.254"
print("Using default IP address 10.0.0.254")

subprocess.run([flasher_path, "config", "--ip", ip_address])
subprocess.run([flasher_path, "config", "--write", "--defaults", "--ip", ip_address])
subprocess.run([flasher_path, "config", "--toml", "masked_errors=0xffffffff", "--toml", "phase_current_limit=10000", "--write", "--ip", ip_address])

