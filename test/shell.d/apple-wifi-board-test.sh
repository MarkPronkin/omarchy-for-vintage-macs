#!/bin/bash
# Exercise the same sysfs, firmware and regulatory paths as the chroot installer.
set -euo pipefail
source "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/base-test.sh"
require_command bwrap
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
dmi="$work/sys/class/dmi/id"
pci="$work/sys/bus/pci/devices/0000:02:00.0"
firmware="$work/firmware/brcm"
board="$firmware/brcmfmac43602-pcie.Apple Inc.-MacBookPro13,2.txt"
mkdir -p "$dmi" "$pci" "$firmware" "$work/conf"
echo 'Apple Inc.' >"$dmi/sys_vendor"
echo 'MacBookPro13,2' >"$dmi/product_name"
echo 0x14e4 >"$pci/vendor"
echo 0x43ba >"$pci/device"
echo 0x106b >"$pci/subsystem_vendor"
echo 0x0157 >"$pci/subsystem_device"
echo 23-34-45-56-67-78-89-90 >"$pci/serial_number"
run() {
  bwrap --unshare-all --ro-bind / / --ro-bind "$work/sys" /sys --ro-bind "$work/conf" /etc/conf.d \
    --bind "$work/firmware" /usr/lib/firmware python -I "$ROOT/default/hardware/apple/bcm43602-board.py"
}
echo 'WIRELESS_REGDOM="RU"' >"$work/conf/wireless-regdom"
run
grep -qx 'regrev=1' "$board"
grep -qx 'ccode=RU' "$board"
grep -qx 'swctrlmap_2g=0x02020202,0x01010101,0x02020202,0x00000000,0x000000ff' "$board"
address=$(grep '^macaddr=02:' "$board")
original=$(sha256sum "$board")
run
[[ $(sha256sum "$board") == "$original" ]]
echo 'WIRELESS_REGDOM="DE"' >"$work/conf/wireless-regdom"
run
grep -qx 'ccode=DE' "$board"
grep -qx 'regrev=0' "$board"
grep -qx "$address" "$board"
echo 23-34-45-56-67-78-89-91 >"$pci/serial_number"
run
[[ $(grep '^macaddr=02:' "$board") != "$address" ]]
echo '# site override' >>"$board"
original=$(sha256sum "$board")
run
[[ $(sha256sum "$board") == "$original" ]]
rm "$board"
touch "$firmware/brcmfmac43602-pcie.txt.zst"
run
[[ ! -e $board ]]
rm "$firmware/brcmfmac43602-pcie.txt.zst"
echo 0x0173 >"$pci/subsystem_device"
run
[[ ! -e $board ]]
echo MacBookPro14,3 >"$dmi/product_name"
white="$firmware/brcmfmac43602-pcie.Apple Inc.-MacBookPro14,3.txt"
echo 0x0157 >"$pci/subsystem_device"
run
[[ ! -e $board && ! -e $white ]]
if OMARCHY_SYS_ROOT="$work/sys" "$ROOT/bin/omarchy-hw-apple-input" bcm43602; then fail "mismatched board accepted"; fi
echo 0x0173 >"$pci/subsystem_device"
OMARCHY_SYS_ROOT="$work/sys" "$ROOT/bin/omarchy-hw-apple-input" bcm43602
run
[[ ! -e $board ]]
grep -qx 'swctrlmap_2g=0x08080808,0x04010401,0x08080808,0x00000000,0x000000ff' "$white"
grep -qx 'swctrlmap_5g=0x08080808,0x04010401,0x08080808,0x00000000,0x000000ff' "$white"
grep -qx 'ccode=DE' "$white"
pass "board identity, stable per-radio addressing, configured country and firmware overrides"
