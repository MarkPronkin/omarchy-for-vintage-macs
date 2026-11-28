#!/usr/bin/python3
"""Generate model-specific brcmfmac board settings on supported Intel Macs."""

import hashlib
import os
from pathlib import Path
import re
import tempfile

FIRMWARE = Path("/usr/lib/firmware")
BASE = "brcmfmac43602-pcie"
# Match the DMI model and Apple PCI subsystem before selecting the RF switches.
SWITCH_MAP_5G = "0x08080808,0x04010401,0x08080808,0x00000000,0x000000ff"
BOARDS = {
    "MacBookPro13,2": ("0x0157", "0x02020202,0x01010101,0x02020202,0x00000000,0x000000ff"),
    "MacBookPro14,3": ("0x0173", SWITCH_MAP_5G),
}
HEADER = "# Omarchy BCM43602 board configuration "
TEMPLATE = """sromrev=11
boardrev=0x1421
boardtype=0x61b
vendid=0x14e4
devid=0x43ba
macaddr={address}
ccode={country}
regrev={revision}
aa2g=7
aa5g=7
rxchain=7
txchain=7
boardflags=0x10401001
boardflags2=0x00000002
boardflags3=0xc0000303
femctrl=2
swctrlmap_2g={switch_map_2g}
swctrlmap_5g={switch_map_5g}
"""


def read(path):
    try:
        return path.read_text().strip()
    except (FileNotFoundError, PermissionError):
        return ""


def address_for(pci):
    for iface in (pci / "net").glob("*"):
        mac = read(iface / "address").lower()
        if (read(iface / "addr_assign_type") == "0"
                and re.fullmatch(r"(?:[0-9a-f]{2}:){5}[0-9a-f]{2}", mac)
                and not int(mac[:2], 16) & 3 and mac not in ("00:90:4c:0d:f4:3e", "00:00:00:00:00:00")):
            return mac
    serial = read(pci / "serial_number").lower()
    if not re.fullmatch(r"(?:[0-9a-f]{2}-){7}[0-9a-f]{2}", serial) or serial in ("00-" * 7 + "00", "ff-" * 7 + "ff"):
        serial = read(Path("/etc/machine-id"))
        if not re.fullmatch(r"[0-9a-f]{32}", serial) or serial == "0" * 32:
            raise ValueError("No stable radio or machine identifier available")
    digest = hashlib.sha256(f"omarchy-bcm43602/{serial}".encode()).digest()
    return (b"\x02" + digest[:5]).hex(":")


def install(pci, model, regdom_file=Path("/etc/conf.d/wireless-regdom")):
    board = f"{BASE}.Apple Inc.-{model}.txt"
    target = FIRMWARE / "brcm" / board
    # Respect existing firmware overrides, including compressed or symlinked files.
    for root in (FIRMWARE / "updates" / os.uname().release, FIRMWARE / "updates",
                 FIRMWARE / os.uname().release, FIRMWARE):
        for name in (board, BASE + ".txt"):
            for extension in ("", ".zst", ".xz"):
                other = root / "brcm" / (name + extension)
                if (other != target or other.is_symlink()) and os.path.lexists(other):
                    return
    old = target.read_bytes() if target.is_file() else None
    if old is not None:
        header, _, previous = old.partition(b"\n")
        if header != (HEADER + hashlib.sha256(previous).hexdigest()).encode():
            return

    config = read(regdom_file)
    codes = re.findall(r"""^\s*WIRELESS_REGDOM=["']?([A-Z]{2}|00)["']?\s*(?:#.*)?$""", config, re.M)
    country = codes[-1] if codes else "00"
    # The BCM43602 firmware's RU/0 table offers only legacy 2.4 GHz rates.
    revision = {"RU": 1, "00": 245}.get(country, 0)
    body = TEMPLATE.format(
        address=address_for(pci), country=country, revision=revision,
        switch_map_2g=BOARDS[model][1], switch_map_5g=SWITCH_MAP_5G,
    ).encode()
    data = (HEADER + hashlib.sha256(body).hexdigest() + "\n").encode() + body
    if old == data:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as f:
        temporary = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fchmod(f.fileno(), 0o644)
            if old is None:
                try:
                    os.link(temporary, target)
                except FileExistsError:
                    return
            else:
                os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
    print(f"Prepared the {model} Wi-Fi board settings for the next driver load.")


def main(sysfs=Path("/sys")):
    dmi = sysfs / "class/dmi/id"
    model = read(dmi / "product_name")
    if read(dmi / "sys_vendor") != "Apple Inc." or model not in BOARDS:
        return
    for dev in (sysfs / "bus/pci/devices").glob("*"):
        ids = [read(dev / field) for field in ("vendor", "device", "subsystem_vendor", "subsystem_device")]
        if ids == ["0x14e4", "0x43ba", "0x106b", BOARDS[model][0]]:
            install(dev, model)
            return


if __name__ == "__main__":
    main()
