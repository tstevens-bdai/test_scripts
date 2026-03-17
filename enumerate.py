import os
import socket
import subprocess
import time

# Optional overrides:
#   set FLASHER_MULTICAST_IFACE to force the host interface IP for multicast
#   set FLASHER_TARGET_IP to override the board IP for unicast commands
TARGET_IP = os.getenv("FLASHER_TARGET_IP", "10.0.0.254")
FORCED_IFACE = os.getenv("FLASHER_MULTICAST_IFACE")

stm32_repo = os.getenv("STM32_REPO", r"C:\Users\tstevens\stm32")
flasher_path = os.path.join(stm32_repo, "target", "release", "flasher.exe")


def infer_local_interface_ip(target_ip: str) -> str:
    """Pick the local interface IP used to route traffic toward target_ip."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.connect((target_ip, 9))
        return sock.getsockname()[0]


def list_local_ipv4_addresses() -> list[str]:
    """Collect local non-loopback IPv4 addresses visible to Python."""
    ips: set[str] = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith("127."):
                ips.add(ip)
    except socket.gaierror:
        pass

    return sorted(ips)


def choose_multicast_interface(default_ip: str) -> str:
    candidates = list_local_ipv4_addresses()
    if default_ip not in candidates:
        candidates.insert(0, default_ip)

    print("Detected local IPv4 addresses:")
    for i, ip in enumerate(candidates, start=1):
        marker = " (default)" if ip == default_ip else ""
        print(f"  {i}. {ip}{marker}")

    print("Enter number to select interface, or press Enter for default.")
    try:
        choice = input("Interface selection: ").strip()
    except EOFError:
        return default_ip

    if not choice:
        return default_ip

    if choice.isdigit():
        index = int(choice) - 1
        if 0 <= index < len(candidates):
            return candidates[index]

    print("Invalid selection; using default interface.")
    return default_ip


def run_flasher(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [flasher_path, *args],
        check=False,
        text=True,
        capture_output=True,
    )


if not os.path.exists(flasher_path):
    raise FileNotFoundError(f"flasher binary not found at: {flasher_path}")

if FORCED_IFACE:
    multicast_iface = FORCED_IFACE
else:
    try:
        inferred_iface = infer_local_interface_ip(TARGET_IP)
    except OSError as err:
        raise RuntimeError(
            "Could not determine local interface IP. Set FLASHER_MULTICAST_IFACE explicitly."
        ) from err
    multicast_iface = choose_multicast_interface(inferred_iface)

print(f"Using multicast interface: {multicast_iface}")
print(f"Using target IP: {TARGET_IP}")

scan_result = run_flasher(["--multicast", multicast_iface])
if scan_result.stdout.strip():
    print(scan_result.stdout, end="")
if scan_result.returncode != 0:
    print("\nFailed to enumerate targets on multicast interface.")
    if scan_result.stderr.strip():
        print(scan_result.stderr, end="")
    print("If you are not on the board network, this is expected.")
    print("You can override interface/IP with:")
    print("  FLASHER_MULTICAST_IFACE=<your_local_iface_ip>")
    print("  FLASHER_TARGET_IP=<board_ip>")
    raise SystemExit(1)

time.sleep(0.5)
print("Showing current config:")

config_result = run_flasher(["config", "--ip", TARGET_IP])
if config_result.stdout.strip():
    print(config_result.stdout, end="")
if config_result.returncode != 0:
    print("\nFailed to read target config from bootloader.")
    if config_result.stderr.strip():
        print(config_result.stderr, end="")
    print("Make sure the board is reachable and in bootloader mode.")
    raise SystemExit(1)
