# Drives 3 phase gate drives at %50 UNLOADED
# Allows gate drive output to be scoped for turn off glitch

from stm32.h7foc import *
import subprocess

ip_address = input("Enter IP Address: ")
if ip_address:
    print("Using IP address: ", ip_address)
else:
    ip_address = "10.0.0.254"
    print("Using default IP address 10.0.0.254")
#subprocess.run(["ls", "-l"])
subprocess.run(["flasher", "boot", "--ip", ip_address])
time.sleep(0.5)
d = Device(ip_address)
d.time_sync()
print("Motor Drive Data: ")
d.print_data()
d.clear_errors()
d.udp_control(h7api.controls.ConstantDuty([3000, 3000, 3000]))
print("Voltage data: ")
print(d.capture(.1).data["voltage"])