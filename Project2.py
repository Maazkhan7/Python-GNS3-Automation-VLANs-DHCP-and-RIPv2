"""
=================================================================
  GNS3 Full Automation Script
  Topology: 2 Routers | 2 IOU Switches | 4 PCs
=================================================================

  DEVICES (from Topology Summary panel):
  ─────────────────────────────────────────────────────────────
  R1    telnet 127.0.0.1:5000
  R2    telnet 127.0.0.1:5001
  PC1   telnet 127.0.0.1:5002
  PC2   telnet 127.0.0.1:5004
  PC3   telnet 127.0.0.1:5006
  PC4   telnet 127.0.0.1:5008
  IOU1  telnet 192.168.182.130:5000
  IOU2  telnet 192.168.182.130:5001

  TOPOLOGY:
  ─────────────────────────────────────────────────────────────
  PC1 --Eth0/0--> IOU1 <--Eth0/1-- PC2
  PC3 --Eth0/0--> IOU2 <--Eth0/1-- PC4
  IOU1 --Eth3/3 (trunk)--> R1 Fa0/0
  IOU2 --Eth3/3 (trunk)--> R2 Fa0/0
  R1 --Serial0/0--> R2 Serial0/0

  VLANS:
  ─────────────────────────────────────────────────────────────
  Side A (R1 / IOU1):
    VLAN 10 → IOU1 Eth0/0 → PC1 → 192.168.10.0/24
    VLAN 20 → IOU1 Eth0/1 → PC2 → 192.168.20.0/24

  Side B (R2 / IOU2):
    VLAN 30 → IOU2 Eth0/0 → PC3 → 192.168.30.0/24
    VLAN 40 → IOU2 Eth0/1 → PC4 → 192.168.40.0/24

  SERIAL LINK:
    R1 S0/0: 1.1.1.1/24
    R2 S0/0: 1.1.1.2/24

  ROUTER-ON-STICK (802.1Q sub-interfaces on Fa0/0):
    R1 Fa0/0.10 → 192.168.10.1/24  (VLAN 10 gateway + DHCP)
    R1 Fa0/0.20 → 192.168.20.1/24  (VLAN 20 gateway + DHCP)
    R2 Fa0/0.30 → 192.168.30.1/24  (VLAN 30 gateway + DHCP)
    R2 Fa0/0.40 → 192.168.40.1/24  (VLAN 40 gateway + DHCP)

  ROUTING: RIP Version 2 (auto-summary off)

  DHCP POOLS (each router serves its own VLANs):
    R1: pool VLAN10  192.168.10.0/24  gw 192.168.10.1
        pool VLAN20  192.168.20.0/24  gw 192.168.20.1
    R2: pool VLAN30  192.168.30.0/24  gw 192.168.30.1
        pool VLAN40  192.168.40.0/24  gw 192.168.40.1

=================================================================
  HOW TO RUN:
    python gns3_vlan_rip.py           # configure all devices
    python gns3_vlan_rip.py R1 IOU1   # configure specific devices

  REQUIREMENTS:
    Python 3.x  (no extra packages needed)

  BEFORE RUNNING:
    1. Start ALL devices in GNS3
    2. Wait 60+ seconds for routers to fully boot
    3. Confirm IOU1/IOU2 ports match your topology panel
=================================================================
"""

import telnetlib
import time
import sys

# ─────────────────────────────────────────────────────────────
#  HOST TABLE  –  taken directly from your Topology Summary
# ─────────────────────────────────────────────────────────────
HOSTS = {
    "R1":   ("127.0.0.1",        5000),
    "R2":   ("127.0.0.1",        5001),
    "PC1":  ("127.0.0.1",        5002),
    "PC2":  ("127.0.0.1",        5004),
    "PC3":  ("127.0.0.1",        5006),
    "PC4":  ("127.0.0.1",        5008),
    "IOU1": ("192.168.182.130",  5000),   # Side-A switch
    "IOU2": ("192.168.182.130",  5001),   # Side-B switch
}


# ─────────────────────────────────────────────────────────────
#  TELNET HELPERS
# ─────────────────────────────────────────────────────────────

def open_connection(host, port, retries=3):
    """Open Telnet session with retry logic."""
    for attempt in range(1, retries + 1):
        try:
            print(f"    Connecting {host}:{port}  (attempt {attempt})...", end=" ")
            tn = telnetlib.Telnet(host, port, timeout=20)
            time.sleep(2)
            tn.read_very_eager()   # flush banner/noise
            print("OK")
            return tn
        except Exception as err:
            print(f"FAILED – {err}")
            time.sleep(3)
    raise ConnectionError(f"Cannot connect to {host}:{port} after {retries} attempts")


def send_cmd(tn, cmd, wait=0.4):
    """Send one command + newline."""
    tn.write((cmd + "\n").encode("ascii"))
    time.sleep(wait)


def read_output(tn, wait=2):
    """Flush and return current buffer."""
    time.sleep(wait)
    return tn.read_very_eager().decode("ascii", errors="ignore")


def enter_enable(tn):
    """Reach enable (#) prompt from any state."""
    send_cmd(tn, "")
    time.sleep(1)
    out = read_output(tn, 1)
    if "#" not in out:
        send_cmd(tn, "enable")
        time.sleep(1)
        out = read_output(tn, 1)
        # Handle password prompt (no password set in GNS3)
        if "Password" in out:
            send_cmd(tn, "")
            time.sleep(1)


def configure_device(tn, commands, wait=0.5):
    """
    Full config session:
      enable → terminal length 0 → conf t → [cmds] → end → wr mem
    """
    enter_enable(tn)
    send_cmd(tn, "terminal length 0", 0.3)
    send_cmd(tn, "conf t", 1.0)
    for cmd in commands:
        send_cmd(tn, cmd, wait)
    send_cmd(tn, "end", 0.5)
    send_cmd(tn, "wr mem", 0.5)
    time.sleep(2)
    read_output(tn, 2)   # drain output


# ─────────────────────────────────────────────────────────────
#  R1  –  Side A Router
#  Router-on-Stick: Fa0/0.10 (VLAN10) + Fa0/0.20 (VLAN20)
#  Serial0/0 → R2 (1.1.1.1/24)
#  DHCP for VLAN10 and VLAN20
#  RIPv2
# ─────────────────────────────────────────────────────────────

def config_R1(tn):
    print("  [R1] Configuring Side-A Router (RoaS + DHCP + RIPv2)...")
    configure_device(tn, [
        # ── Housekeeping ──────────────────────────────────────
        "hostname R1-SideA",
        "no ip domain-lookup",
        "line con 0",
        " logging synchronous",
        " exec-timeout 0 0",
        "exit",

        # ── Enable physical Fa0/0 (no IP – sub-interfaces carry IPs) ──
        "interface FastEthernet0/0",
        " description TO_IOU1_TRUNK",
        " no ip address",
        " no shutdown",
        "exit",

        # ── Sub-interface VLAN 10 ──────────────────────────────
        "interface FastEthernet0/0.10",
        " description VLAN10_PC1",
        " encapsulation dot1Q 10",
        " ip address 192.168.10.1 255.255.255.0",
        " no shutdown",
        "exit",

        # ── Sub-interface VLAN 20 ──────────────────────────────
        "interface FastEthernet0/0.20",
        " description VLAN20_PC2",
        " encapsulation dot1Q 20",
        " ip address 192.168.20.1 255.255.255.0",
        " no shutdown",
        "exit",

        # ── Serial link to R2 (R1 provides clock rate) ────────
        "interface Serial0/0",
        " description TO_R2_SideB",
        " ip address 1.1.1.1 255.255.255.0",
        " clock rate 64000",
        " no shutdown",
        "exit",

        # ── DHCP Pool – VLAN 10 ───────────────────────────────
        "ip dhcp excluded-address 192.168.10.1 192.168.10.10",
        "ip dhcp pool VLAN10",
        " network 192.168.10.0 255.255.255.0",
        " default-router 192.168.10.1",
        " dns-server 8.8.8.8",
        " lease 1",
        "exit",

        # ── DHCP Pool – VLAN 20 ───────────────────────────────
        "ip dhcp excluded-address 192.168.20.1 192.168.20.10",
        "ip dhcp pool VLAN20",
        " network 192.168.20.0 255.255.255.0",
        " default-router 192.168.20.1",
        " dns-server 8.8.8.8",
        " lease 1",
        "exit",

        # ── RIP Version 2 ─────────────────────────────────────
        "router rip",
        " version 2",
        " no auto-summary",
        " network 192.168.10.0",
        " network 192.168.20.0",
        " network 1.0.0.0",
        "exit",
    ])
    print("  [R1] Done.")


# ─────────────────────────────────────────────────────────────
#  R2  –  Side B Router
#  Router-on-Stick: Fa0/0.30 (VLAN30) + Fa0/0.40 (VLAN40)
#  Serial0/0 → R1 (1.1.1.2/24)
#  DHCP for VLAN30 and VLAN40
#  RIPv2
# ─────────────────────────────────────────────────────────────

def config_R2(tn):
    print("  [R2] Configuring Side-B Router (RoaS + DHCP + RIPv2)...")
    configure_device(tn, [
        # ── Housekeeping ──────────────────────────────────────
        "hostname R2-SideB",
        "no ip domain-lookup",
        "line con 0",
        " logging synchronous",
        " exec-timeout 0 0",
        "exit",

        # ── Enable physical Fa0/0 (no IP) ─────────────────────
        "interface FastEthernet0/0",
        " description TO_IOU2_TRUNK",
        " no ip address",
        " no shutdown",
        "exit",

        # ── Sub-interface VLAN 30 ──────────────────────────────
        "interface FastEthernet0/0.30",
        " description VLAN30_PC3",
        " encapsulation dot1Q 30",
        " ip address 192.168.30.1 255.255.255.0",
        " no shutdown",
        "exit",

        # ── Sub-interface VLAN 40 ──────────────────────────────
        "interface FastEthernet0/0.40",
        " description VLAN40_PC4",
        " encapsulation dot1Q 40",
        " ip address 192.168.40.1 255.255.255.0",
        " no shutdown",
        "exit",

        # ── Serial link to R1 (R1 is DCE/clock provider) ──────
        "interface Serial0/0",
        " description TO_R1_SideA",
        " ip address 1.1.1.2 255.255.255.0",
        " no shutdown",
        "exit",

        # ── DHCP Pool – VLAN 30 ───────────────────────────────
        "ip dhcp excluded-address 192.168.30.1 192.168.30.10",
        "ip dhcp pool VLAN30",
        " network 192.168.30.0 255.255.255.0",
        " default-router 192.168.30.1",
        " dns-server 8.8.8.8",
        " lease 1",
        "exit",

        # ── DHCP Pool – VLAN 40 ───────────────────────────────
        "ip dhcp excluded-address 192.168.40.1 192.168.40.10",
        "ip dhcp pool VLAN40",
        " network 192.168.40.0 255.255.255.0",
        " default-router 192.168.40.1",
        " dns-server 8.8.8.8",
        " lease 1",
        "exit",

        # ── RIP Version 2 ─────────────────────────────────────
        "router rip",
        " version 2",
        " no auto-summary",
        " network 192.168.30.0",
        " network 192.168.40.0",
        " network 1.0.0.0",
        "exit",
    ])
    print("  [R2] Done.")


# ─────────────────────────────────────────────────────────────
#  IOU1  –  Side A Switch
#  VLAN 10 → Eth0/0 (PC1)
#  VLAN 20 → Eth0/1 (PC2)
#  Eth3/3   → TRUNK to R1 Fa0/0 (carries VLAN 10 and 20)
# ─────────────────────────────────────────────────────────────

def config_IOU1(tn):
    print("  [IOU1] Configuring Side-A Switch (VLAN 10/20 + Trunk)...")
    configure_device(tn, [
        # ── Housekeeping ──────────────────────────────────────
        "hostname IOU1-SideA-SW",
        "no ip domain-lookup",
        "line con 0",
        " logging synchronous",
        " exec-timeout 0 0",
        "exit",

        # ── Create VLANs ──────────────────────────────────────
        "vlan 10",
        " name VLAN10_PC1",
        "exit",
        "vlan 20",
        " name VLAN20_PC2",
        "exit",

        # ── Access port → PC1  (VLAN 10) ──────────────────────
        "interface Ethernet0/0",
        " description TO_PC1_VLAN10",
        " switchport mode access",
        " switchport access vlan 10",
        " spanning-tree portfast",
        " no shutdown",
        "exit",

        # ── Access port → PC2  (VLAN 20) ──────────────────────
        "interface Ethernet0/1",
        " description TO_PC2_VLAN20",
        " switchport mode access",
        " switchport access vlan 20",
        " spanning-tree portfast",
        " no shutdown",
        "exit",

        # ── Trunk port → R1 Fa0/0 ─────────────────────────────
        # IOU uses dot1q encapsulation before setting trunk mode
        "interface Ethernet3/3",
        " description TRUNK_TO_R1_Fa0_0",
        " switchport trunk encapsulation dot1q",
        " switchport mode trunk",
        " switchport trunk allowed vlan 10,20",
        " no shutdown",
        "exit",

        # ── Shut unused ports ──────────────────────────────────
        "interface range Ethernet0/2 - 3",
        " shutdown",
        "exit",
    ], wait=0.6)
    print("  [IOU1] Done.")


# ─────────────────────────────────────────────────────────────
#  IOU2  –  Side B Switch
#  VLAN 30 → Eth0/0 (PC3)
#  VLAN 40 → Eth0/1 (PC4)
#  Eth3/3   → TRUNK to R2 Fa0/0 (carries VLAN 30 and 40)
# ─────────────────────────────────────────────────────────────

def config_IOU2(tn):
    print("  [IOU2] Configuring Side-B Switch (VLAN 30/40 + Trunk)...")
    configure_device(tn, [
        # ── Housekeeping ──────────────────────────────────────
        "hostname IOU2-SideB-SW",
        "no ip domain-lookup",
        "line con 0",
        " logging synchronous",
        " exec-timeout 0 0",
        "exit",

        # ── Create VLANs ──────────────────────────────────────
        "vlan 30",
        " name VLAN30_PC3",
        "exit",
        "vlan 40",
        " name VLAN40_PC4",
        "exit",

        # ── Access port → PC3  (VLAN 30) ──────────────────────
        "interface Ethernet0/0",
        " description TO_PC3_VLAN30",
        " switchport mode access",
        " switchport access vlan 30",
        " spanning-tree portfast",
        " no shutdown",
        "exit",

        # ── Access port → PC4  (VLAN 40) ──────────────────────
        "interface Ethernet0/1",
        " description TO_PC4_VLAN40",
        " switchport mode access",
        " switchport access vlan 40",
        " spanning-tree portfast",
        " no shutdown",
        "exit",

        # ── Trunk port → R2 Fa0/0 ─────────────────────────────
        "interface Ethernet3/3",
        " description TRUNK_TO_R2_Fa0_0",
        " switchport trunk encapsulation dot1q",
        " switchport mode trunk",
        " switchport trunk allowed vlan 30,40",
        " no shutdown",
        "exit",

        # ── Shut unused ports ──────────────────────────────────
        "interface range Ethernet0/2 - 3",
        " shutdown",
        "exit",
    ], wait=0.6)
    print("  [IOU2] Done.")


# ─────────────────────────────────────────────────────────────
#  VPCS  –  Set PCs to DHCP (each PC will get IP from router)
# ─────────────────────────────────────────────────────────────

def config_vpcs_dhcp(tn, name):
    """Set VPCS node to obtain IP via DHCP."""
    print(f"  [{name}] Setting DHCP...")
    send_cmd(tn, "")
    time.sleep(1)
    read_output(tn, 1)
    send_cmd(tn, "ip dhcp")    # VPCS DHCP command
    time.sleep(3)
    out = read_output(tn, 3)
    print(f"    {out.strip()}")
    send_cmd(tn, "save")
    time.sleep(1)
    print(f"  [{name}] Done.")


def config_PC1(tn): config_vpcs_dhcp(tn, "PC1")
def config_PC2(tn): config_vpcs_dhcp(tn, "PC2")
def config_PC3(tn): config_vpcs_dhcp(tn, "PC3")
def config_PC4(tn): config_vpcs_dhcp(tn, "PC4")


# ─────────────────────────────────────────────────────────────
#  VERIFICATION
# ─────────────────────────────────────────────────────────────

def verify_all():
    print("\n" + "=" * 60)
    print("  VERIFICATION")
    print("=" * 60)

    # ── R1 checks ──────────────────────────────────────────
    print("\n--- R1: interfaces, RIP neighbors, DHCP bindings ---")
    try:
        tn = open_connection(*HOSTS["R1"])
        enter_enable(tn)
        send_cmd(tn, "terminal length 0", 0.3)
        for cmd in [
            "show ip interface brief",
            "show ip route",
            "show ip rip database",
            "show ip dhcp binding",
        ]:
            send_cmd(tn, cmd)
            print(f"\n  >> {cmd}")
            print(read_output(tn, 3))
        tn.close()
    except Exception as e:
        print(f"  R1 error: {e}")

    # ── R2 checks ──────────────────────────────────────────
    print("\n--- R2: interfaces, RIP, DHCP bindings ---")
    try:
        tn = open_connection(*HOSTS["R2"])
        enter_enable(tn)
        send_cmd(tn, "terminal length 0", 0.3)
        for cmd in [
            "show ip interface brief",
            "show ip route",
            "show ip dhcp binding",
        ]:
            send_cmd(tn, cmd)
            print(f"\n  >> {cmd}")
            print(read_output(tn, 3))
        tn.close()
    except Exception as e:
        print(f"  R2 error: {e}")

    # ── IOU1 checks ────────────────────────────────────────
    print("\n--- IOU1: VLAN database, trunk status ---")
    try:
        tn = open_connection(*HOSTS["IOU1"])
        enter_enable(tn)
        send_cmd(tn, "terminal length 0", 0.3)
        for cmd in [
            "show vlan brief",
            "show interfaces trunk",
        ]:
            send_cmd(tn, cmd)
            print(f"\n  >> {cmd}")
            print(read_output(tn, 3))
        tn.close()
    except Exception as e:
        print(f"  IOU1 error: {e}")

    # ── PC1 ping tests ─────────────────────────────────────
    print("\n--- PC1: ping cross-VLAN and cross-site ---")
    try:
        tn = open_connection(*HOSTS["PC1"])
        time.sleep(1)
        read_output(tn, 1)
        targets = [
            ("192.168.10.1",  "R1 VLAN10 gateway"),
            ("192.168.20.1",  "R1 VLAN20 gateway"),
            ("1.1.1.2",       "R2 serial"),
            ("192.168.30.1",  "R2 VLAN30 gateway"),
            ("192.168.40.1",  "R2 VLAN40 gateway"),
        ]
        for ip, label in targets:
            print(f"\n  PC1 ping {ip}  ({label})")
            send_cmd(tn, f"ping {ip}")
            print(read_output(tn, 5))
        tn.close()
    except Exception as e:
        print(f"  PC1 error: {e}")


# ─────────────────────────────────────────────────────────────
#  DEVICE MAP & MAIN
# ─────────────────────────────────────────────────────────────

DEVICE_CONFIG = {
    "R1":   config_R1,
    "R2":   config_R2,
    "IOU1": config_IOU1,
    "IOU2": config_IOU2,
    "PC1":  config_PC1,
    "PC2":  config_PC2,
    "PC3":  config_PC3,
    "PC4":  config_PC4,
}

# Best order: routers first (serial needs clock), then switches, then PCs
DEFAULT_ORDER = ["R1", "R2", "IOU1", "IOU2", "PC1", "PC2", "PC3", "PC4"]


def print_summary():
    print("""
  ════════════════════════════════════════════════════════
  FULL IP / VLAN PLAN
  ════════════════════════════════════════════════════════
  Side A  (R1 / IOU1)
  ─────────────────────────────────────────────────────
  VLAN 10 │ 192.168.10.0/24 │ gw 192.168.10.1 │ PC1 DHCP
  VLAN 20 │ 192.168.20.0/24 │ gw 192.168.20.1 │ PC2 DHCP
  IOU1 Eth0/0 → PC1 (VLAN 10 access)
  IOU1 Eth0/1 → PC2 (VLAN 20 access)
  IOU1 Eth3/3 → R1 Fa0/0 (dot1q TRUNK, VLAN 10+20)
  R1 Fa0/0.10 = 192.168.10.1  (dot1Q 10)
  R1 Fa0/0.20 = 192.168.20.1  (dot1Q 20)
  R1 S0/0     = 1.1.1.1/24    (DCE – provides clock)

  Side B  (R2 / IOU2)
  ─────────────────────────────────────────────────────
  VLAN 30 │ 192.168.30.0/24 │ gw 192.168.30.1 │ PC3 DHCP
  VLAN 40 │ 192.168.40.0/24 │ gw 192.168.40.1 │ PC4 DHCP
  IOU2 Eth0/0 → PC3 (VLAN 30 access)
  IOU2 Eth0/1 → PC4 (VLAN 40 access)
  IOU2 Eth3/3 → R2 Fa0/0 (dot1q TRUNK, VLAN 30+40)
  R2 Fa0/0.30 = 192.168.30.1  (dot1Q 30)
  R2 Fa0/0.40 = 192.168.40.1  (dot1Q 40)
  R2 S0/0     = 1.1.1.2/24

  Routing: RIP v2, no auto-summary
  ════════════════════════════════════════════════════════

  MANUAL VERIFICATION COMMANDS:
    R1# show ip interface brief
    R1# show ip route
    R1# show ip rip database
    R1# show ip dhcp binding
    IOU1# show vlan brief
    IOU1# show interfaces trunk
    PC1> ip dhcp
    PC1> ping 192.168.20.1
    PC1> ping 192.168.30.1
    PC1> ping 192.168.40.1
  ════════════════════════════════════════════════════════
""")


def main():
    targets = sys.argv[1:] if len(sys.argv) > 1 else DEFAULT_ORDER

    print("=" * 60)
    print("  GNS3 VLAN / RIPv2 / DHCP Automation")
    print(f"  Configuring: {targets}")
    print("=" * 60)

    failed = []

    for device in targets:
        if device not in DEVICE_CONFIG:
            print(f"\n[WARN] Unknown device '{device}' – skipping.")
            continue

        host, port = HOSTS[device]
        print(f"\n{'─' * 60}")
        print(f"  Device : {device}  ({host}:{port})")
        print(f"{'─' * 60}")

        try:
            tn = open_connection(host, port)
            DEVICE_CONFIG[device](tn)
            tn.close()
            print(f"  ✓  {device} configured successfully.")
        except Exception as err:
            print(f"  ✗  {device} FAILED: {err}")
            failed.append(device)

    # ── Final summary ──────────────────────────────────────
    print("\n" + "=" * 60)
    if failed:
        print(f"  DONE with errors.  Failed devices: {failed}")
        print("  Tip: check device is running and port numbers are correct.")
    else:
        print("  ALL DEVICES CONFIGURED SUCCESSFULLY!")
    print("=" * 60)

    print_summary()

    ans = input("  Auto-verify now? (waits 60s for RIP to converge) [y/N]: ")
    if ans.strip().lower() == "y":
        for i in range(60, 0, -10):
            print(f"    {i}s remaining...")
            time.sleep(10)
        verify_all()


if __name__ == "__main__":
    main()