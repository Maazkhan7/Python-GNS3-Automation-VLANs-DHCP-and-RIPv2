<div align="center">

# Python Automation in GNS3: VLANs, DHCP and RIPv2

![Lab](https://img.shields.io/badge/Lab-GNS3%20%2B%20Python-0A66C2)
![Level](https://img.shields.io/badge/Level-CCNA-1f6feb)
![Topic](https://img.shields.io/badge/Topic-PYTHON-2ea44f)

</div>

---

## Overview

A larger automation script: two routers, two IOU switches and four PCs. It builds router-on-a-stick, DHCP pools and RIPv2, and can also configure a single device.

| Item | Detail |
|---|---|
| **Lab date** | 27 April 2026 |
| **Language** | Python 3 with telnetlib |
| **Routing** | RIPv2 without auto-summary |
| **Side A** | R1 and IOU1: VLANs 10 and 20 |
| **Side B** | R2 and IOU2: VLANs 30 and 40 |
| **WAN** | 1.1.1.0/24 |

## Topology

<p align="center">
  <img src="topology.png" alt="Topology" width="900">
</p>

## Run it

```bash
python Project2.py            # configure all devices
python Project2.py R1 IOU1    # only these devices
```

## Verification

### GNS3 console ports

All devices are running in GNS3. The console addresses go into the HOSTS table of the script.

![GNS3 console ports](01-gns3-console-ports.png)

> 📝 **Note:** The diagram shows six PCs and the names R3 and R4, while the script is written for four PCs, R1 and R2. Change the HOSTS table to match your own topology. `telnetlib` was removed in Python 3.13, so use Python 3.12 or older, or move to Netmiko. No verification output was captured for this lab.

## Key Takeaways

- One dictionary with all hosts and ports makes the script easy to reuse.
- Retry logic is important, because GNS3 routers need a minute to boot.
- Passing device names as arguments saves time when only one device changed.

## Files

| File | Description |
|---|---|
| `Project2.py` | Automation script |
| `gns3-project.gns3` | GNS3 project file |
| `topology.png` | Network diagram |
| `01-gns3-console-ports.png` | Verification screenshots |

*Lab completed on 27 April 2026. Uploaded to GitHub in December 2026.*

---

<div align="center">

**Maaz Khan** · CCNA-Certified Network & NOC Engineer

[Portfolio](https://maazkhan7.github.io) · [More labs](https://github.com/Maazkhan7?tab=repositories)

</div>
