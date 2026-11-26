#!/bin/bash

set -euo pipefail

source "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/base-test.sh"

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export OMARCHY_PCI_DEVICES="$work/pci" OMARCHY_PCI_DEVICES_PATH="$work/pci"
export PATH="$ROOT/bin:$PATH"
model=MacBookPro8,2
omarchy-hw-match() { [[ $model =~ $1 ]]; }
omarchy-pkg-add() {
  printf 'pkg-add %s\n' "$*"
  return "${pkg_status:-0}"
}
modprobe() {
  printf 'modprobe %s\n' "$*"
  return "${module_status:-0}"
}
lspci() { echo "00:02.0 VGA compatible controller: Intel Corporation 2nd Generation Core Processor Family Integrated Graphics Controller"; }
export -f omarchy-hw-match omarchy-pkg-add modprobe lspci
export model

check_leaf() {
  local leaf=$1 want_status=$2 want_calls=$3 status=0 calls
  calls=$(bash -e "$ROOT/install/hardware/$leaf") || status=$?
  [[ $status == "$want_status" && $calls == "$want_calls" ]] ||
    fail "$leaf on ${model:-unknown model}" "expected status $want_status and '$want_calls', got $status and '$calls'"
}

pci_device() {
  local dir="$work/pci/$1"
  mkdir -p "$dir"
  printf '%s\n' "$2" >"$dir/vendor"
  printf '%s\n' "$3" >"$dir/device"
  printf '0x030000\n' >"$dir/class"
}

backlight=apple/fix-macbookpro-2011-backlight.sh
package='pkg-add lp8545-backlight-dkms'
first_boot_calls=$'pkg-add lp8545-backlight-dkms\nmodprobe lp8545_bl'

unset OMARCHY_IMAGE_DEFERRED_HARDWARE
check_leaf "$backlight" 0 ''
pci_device 0000:00:02.0 0x8086 0x0126
check_leaf "$backlight" 0 "$package"
check_leaf intel/video-acceleration.sh 0 'pkg-add libva-intel-driver'
model=MacBookPro8,1 check_leaf "$backlight" 0 ''
model='' check_leaf "$backlight" 0 ''
pass "HD 3000 on the 2011 15-inch Mac uses the legacy VA-API driver and the direct backlight"

export OMARCHY_IMAGE_DEFERRED_HARDWARE=1
check_leaf "$backlight" 0 "$first_boot_calls"
pkg_status=1 check_leaf "$backlight" 1 "$package"
module_status=1 check_leaf "$backlight" 1 "$first_boot_calls"
pass "first boot loads the backlight module after installation and surfaces either failure"

pci_device 0000:01:00.0 0x1002 0x6741
check_leaf "$backlight" 0 ''
pass "a visible AMD GPU keeps the Mac on its standard backlight"
