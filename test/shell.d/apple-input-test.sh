#!/bin/bash
# Exercise installation and two updates in a private mount namespace. Package
# transactions and service activation are recorded. Configuration files and
# per-user completion markers are real and survive between invocations.
set -euo pipefail
source "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/base-test.sh"

require_command bwrap
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$work"/{home,sys/class/dmi/id,sys/bus/{usb,spi,acpi}/devices,state,bin,dev,network,rules,sleep,bridge,modules/7.2.15-test/build,system,run-udev}
touch "$work/modules/7.2.15-test/build/Makefile"
echo linux-test > "$work/modules/7.2.15-test/pkgbase"
cp "$ROOT/test/shell.d/fixtures/apple-input-command" "$work/bin/mock"
for cmd in pacman sudo systemctl usermod ufw ip6tables modinfo dkms udevadm uname pactl omarchy-audio-tuning omarchy-boot-rebuild; do ln -s mock "$work/bin/$cmd"; done
run() {
  bwrap --unshare-user --unshare-pid --unshare-net --ro-bind / / --dev /dev --proc /proc \
    --bind "$work" "$work" "${sys_bind:---bind}" "$work/sys" /sys --bind "$work/dev" /dev/dri \
    --tmpfs /var/lib --bind "$work/state" /var/lib/omarchy --bind "$work/bridge" /var/lib/t1bridge \
    --bind "$work/network" /etc/systemd/network --bind "$work/rules" /etc/udev/rules.d \
    --tmpfs /etc/systemd/system --bind "$work/system" /etc/systemd/system/multi-user.target.wants --bind "$work/run-udev" /run/udev \
    --bind "$work/sleep" /usr/lib/systemd/system-sleep --ro-bind "$work/modules" /usr/lib/modules \
    --setenv HOME "$work/home" --setenv XDG_CONFIG_HOME "$work/home/.config" --setenv OMARCHY_PATH "$ROOT" \
    --setenv WORK "$work" --setenv PATH "$work/bin:$ROOT/bin:/usr/bin" -- "$@"
}
sys="$work/sys"
vendor="$sys/class/dmi/id/sys_vendor"
model="$sys/class/dmi/id/product_name"
usb="$sys/bus/usb/devices/1-3"
spi="$sys/bus/spi/devices/spi-APP000D:00"
fresh() {
  run bash -eu "$ROOT/install/hardware/apple/input.sh"
  run bash -eu "$ROOT/install/hardware/apple/fix-facetimehd.sh"
  run bash -eu "$ROOT/install/hardware/apple/macbook91.sh"
  run bash -eu "$ROOT/install/user/hardware/apple/input.sh"
}
update() { run omarchy-update-apple-input; }

# A peripheral alone must never provision a PC. An Intel Mac with a T2 and
# an unverified SPI model also has neither supported input feature.
mkdir -p "$usb" "$spi"
echo 05ac >"$usb/idVendor"
echo 8600 >"$usb/idProduct"
echo PC >"$vendor"
echo MacBookPro14,3 >"$model"
fresh
update
[[ ! -s $work/calls ]] || fail "a PC launched a hardware action"

# An optional backend can provide desktop feedback on a different transport.
# Menu readiness follows the player's response even when no Apple driver matches.
cat > "$work/bin/trackpad-haptics" <<'SH'
#!/bin/bash
[[ $* == capabilities ]] && cat "$WORK/capabilities"
SH
chmod +x "$work/bin/trackpad-haptics"
echo '{"playback":true}' >"$work/capabilities"
run omarchy-hw-apple-input trackpad-ready || fail "a ready API backend was hidden"
echo '{"playback":false}' >"$work/capabilities"
if run omarchy-hw-apple-input trackpad-ready; then fail "an unavailable backend appeared in Setup"; fi
pass "trackpad menu readiness follows the public API independently of driver provisioning"

echo 'Apple Inc.' >"$vendor"
echo MacBookPro15,1 >"$model"
echo 8601 >"$usb/idProduct"
fresh
update
[[ ! -s $work/calls ]] || fail "a T2 or unknown SPI pad launched a hardware action"

echo MacBook9,1 >"$model"
fresh
update
grep -qx trackpad-haptics "$work/packages" || fail "trackpad-only Mac missed its package"
grep -qx macbook91-audio-dkms "$work/packages" || fail "12-inch Mac missed its split-PCM driver"
if grep -qx libcamera-facetimehd "$work/packages"; then fail "installed the camera pipeline without the PCI camera"; fi
! grep -q t1bridge "$work/calls" || fail "a trackpad-only Mac provisioned a bridge"
camera="$sys/bus/pci/devices/0000:03:00.0"
mkdir -p "$camera"
echo 0x14e4 >"$camera/vendor"
echo 0x1570 >"$camera/device"
fresh
for pkg in macbook91-camera-dkms facetimehd-firmware-fetcher libcamera-facetimehd plasma-camera; do
  grep -qx "$pkg" "$work/packages" || fail "12-inch Mac missed $pkg"
done
if grep -qx facetimehd-dkms "$work/packages"; then fail "competing camera drivers installed"; fi
rm -r "$camera"
pass "fresh and upgraded Intel Mac hardware, including MacBook9,1 audio and camera"

# A DRM node alone may have been created by the previous Touch Bar driver.
echo MacBookPro14,3 >"$model"
echo 8600 >"$usb/idProduct"
echo macbook12-spi-driver-dkms >>"$work/packages"
touch "$work/dev/touchbar"
if run omarchy-setup-apple-input trackpad-driver; then fail "unprovisioned T1 lost its old driver"; fi
grep -qx macbook12-spi-driver-dkms "$work/packages" || fail "legacy Touch Bar provider removed early"
rm "$work/dev/touchbar"
sed -i '/^macbook12-spi-driver-dkms$/d' "$work/packages"

echo MacBookPro14,2 >"$model"
echo 8600 >"$usb/idProduct"
: >"$work/calls"
fresh
[[ ! -s $work/calls ]] || fail "offline setup provisioned T1"
touch "$work/bad-module"
if update; then fail "a failed DKMS build counted as successful"; fi
[[ ! -e $work/home/.config/t1bridge/renderer ]] || fail "a failed driver replaced the renderer"
rm "$work/bad-module"
mkdir -p "$sys/module/module/parameters"
echo Y >"$sys/module/module/parameters/sig_enforce"
touch "$work/no-module-signature"
if update; then fail "unsigned T1 drivers accepted on a signature-enforcing kernel"; fi
[[ ! -e $work/home/.config/t1bridge/renderer ]] || fail "unsigned driver selected a renderer"
rm "$work/no-module-signature"
if update; then fail "a bridge awaiting reboot counted as provisioned"; fi
[[ $(readlink "$work/home/.config/t1bridge/renderer") == /usr/bin/omatouchbar ]] || fail "default renderer missing"
# The normal bridge can expose the sensor even with a dark or missing display.
echo 2 > "$usb/bConfigurationValue"
touch "$work/no-efi"
if update; then fail "a failed importer counted as successful"; fi
[[ ! -e $work/bridge/machine-data/calibration.fscl ]] || fail "failed import created calibration"
rm "$work/no-efi"
update
grep -q '^imported$' "$work/calls" || fail "firmware import did not retry without the DRM device"
touch "$work/dev/touchbar"
: >"$work/calls"
rm "$work/home/.config/t1bridge/renderer"
echo 'mode = "function"' >"$work/home/.config/omatouchbar/config.toml"
update
[[ ! -e $work/home/.config/t1bridge/renderer && ! -s $work/calls ]] || fail "repeat update reset a preference or re-provisioned hardware"
pass "T1-only update, failed DKMS, deferred EFI, retry and repeat after opt-out"

mkdir -p "$sys/bus/acpi/devices/APP7777:00"
echo 1227 >"$usb/idProduct"
[[ $(update) == *"DFU mode"* ]] || fail "DFU device was treated as a ready bridge"
rm "$usb/idProduct"
[[ $(update) == *"T1 is absent from USB"* ]] || fail "absent bridge failed the system update"
echo 8600 >"$usb/idProduct"
[[ $(run omarchy-hw-apple-input t1-usb) == present ]] || fail "bridge reappearance was missed"
rmdir "$sys/bus/acpi/devices/APP7777:00"
pass "deferred Touch ID setup for absent and DFU devices retries on reappearance"

echo MacBookPro14,3 >"$model"
rm -f "$work/home/.local/state/omarchy/done/apple-t1-renderer"
ln -s /opt/custom "$work/home/.config/t1bridge/renderer"
touch "$work/no-package"
sed -i '/^trackpad-haptics$/d' "$work/packages"
if update; then fail "unavailable trackpad package counted as installed"; fi
rm "$work/no-package"
update
[[ $(readlink "$work/home/.config/t1bridge/renderer") == /opt/custom &&
  $(<"$work/home/.config/omatouchbar/config.toml") == 'mode = "function"' ]] || fail "existing renderer or settings changed"
pass "mixed hardware, package retry and custom renderer preservation"

# Do not replace an administrator's SPI driver when its replacement fails.
echo MacBook9,1 >"$model"
echo 8601 >"$usb/idProduct"
echo macbook12-spi-driver-dkms >>"$work/packages"
touch "$work/bad-haptic-module"
if update; then fail "failed haptic replacement was accepted"; fi
grep -qx macbook12-spi-driver-dkms "$work/packages" || fail "failed replacement lost the previous SPI driver"
rm "$work/bad-haptic-module"
update
! grep -qx macbook12-spi-driver-dkms "$work/packages" || fail "two SPI drivers remain installed"
pass "legacy SPI driver recovery and successful retry"

echo MacBookPro14,3 >"$model"
echo 8600 >"$usb/idProduct"
mkdir -p "$sys/class/net/t1bridge0" "$usb/1-3:2.4" "$sys/bus/usb/drivers/apple_t1_ncm"
ln -s "$usb/1-3:2.4" "$sys/class/net/t1bridge0/device"
ln -s "$sys/bus/usb/drivers/apple_t1_ncm" "$usb/1-3:2.4/driver"
echo 04 >"$usb/1-3:2.4/bInterfaceNumber"
echo 2 >"$usb/bConfigurationValue"
touch "$work/firewall-active"
update
[[ $(<"$work/firewall-rule") == 'allow in on t1bridge0 proto tcp from fe80::aede:48ff:fe33:4455 to any port 61500 comment t1bridge-xart-private' ]] || fail "private xART rule was too broad"
: >"$work/calls"
update
[[ ! -s $work/calls ]] || fail "existing firewall rule was duplicated"
pass "active firewall opens only the private bridgeOS endpoint once"

pci="$sys/bus/pci/drivers/xhci_hcd/0000:09:00.0"
mkdir -p "$pci"
echo 0x8086 >"$pci/vendor"
echo 0x15d4 >"$pci/device"
fresh
rule="$work/rules/80-omarchy-alpine-ridge.rules"
[[ -f $rule ]] || fail "USB 3 hotplug rule missing"
echo custom > "$rule"
update
[[ $(<"$rule") == custom ]] || fail "custom USB power policy replaced"
pass "Alpine Ridge detection and administrator power policy"

# A CS8409 quirk follows both the codec and subsystem, independently of T1
# and the SPI transport. Keep other codecs and an existing provider intact.
rm -rf "$spi" "$pci"
echo 8601 >"$usb/idProduct"
codec="$sys/class/sound/hwC0D0"
mkdir -p "$codec"
echo 0x10138409 >"$codec/vendor_id"
echo 0x00000000 >"$codec/subsystem_id"
: >"$work/calls"
fresh
update
[[ ! -s $work/calls ]] || fail "wrong CS8409 subsystem received a speaker profile"
echo 0x106b3900 >"$codec/subsystem_id"
echo snd-hda-macbookpro-dkms-git >>"$work/packages"
fresh
touch "$work/audio-server"
update
grep -qx macbookpro-cs8409 "$work/packages" || fail "speaker-only Mac missed its tuning"
! grep -qx snd-hda-macbookpro-dkms "$work/packages" || fail "existing codec provider was replaced"
: >"$work/calls"
update
[[ ! -s $work/calls ]] || fail "speaker preference was reset"
rm "$work/home/.local/state/omarchy/done/apple-speaker-tuning"
mkdir -p "$work/home/.config/systemd/user"
touch "$work/home/.config/systemd/user/mbp143-open-matched-speakers.service"
update
[[ ! -s $work/calls ]] || fail "existing disabled speaker unit was enabled"
pass "matching CS8409 only, offline audio, existing codec provider and disabled user tuning"

echo 'MacBookPro13,2' >"$sys/class/dmi/id/product_name"
if run omarchy-hw-apple-input speakers; then fail "15-inch codec accepted on 13-inch Mac"; fi
echo 0x106b3600 >"$codec/subsystem_id"
run omarchy-hw-apple-input speakers || fail "13-inch CS8409 missed"
rm "$work/home/.local/state/omarchy/done/apple-speaker-tuning" "$work/home/.config/systemd/user/mbp143-open-matched-speakers.service"
sed -i '/^macbookpro-cs8409$/d; /^snd-hda-macbookpro-dkms-git$/d' "$work/packages"
mkdir -p "$spi"
run omarchy-hw-apple-input trackpad || fail "13-inch SPI trackpad missed"
fresh
update
grep -qx snd-hda-macbookpro-dkms "$work/packages" || fail "13-inch speakers missed their codec driver"
! grep -qx macbookpro-cs8409 "$work/packages" || fail "13-inch stereo installed the tuning package"
! grep -qx 'speaker tuning on' "$work/calls" || fail "13-inch update enabled speaker tuning"
grep -qx trackpad-haptics "$work/packages" || fail "13-inch player missing"
rm -rf "$spi"
if run omarchy-hw-apple-input trackpad; then fail "13-inch model without a transport accepted"; fi
echo 'MacBookPro14,3' >"$sys/class/dmi/id/product_name"
if run omarchy-hw-apple-input speakers; then fail "13-inch codec accepted on 15-inch Mac"; fi
rm -rf "$spi"
echo 0x106b3900 >"$codec/subsystem_id"
update
grep -qx 'speaker tuning on' "$work/calls" || fail "15-inch update missed its speaker tuning"
: >"$work/calls"
pass "13-inch stereo, 15-inch speaker tuning, board isolation and haptic calibration gate"

mkdir -p "$sys/module/amdgpu/parameters" "$sys/bus/pci/drivers/thunderbolt/0000:06:00.0"
nhi="$sys/bus/pci/drivers/thunderbolt/0000:06:00.0"
echo 0x8086 >"$nhi/vendor"
echo 0x15d2 >"$nhi/device"
wifi="$sys/bus/pci/drivers/brcmfmac/0000:03:00.0"
mkdir -p "$wifi"
echo 0x14e4 >"$wifi/vendor"
echo 0x43ba >"$wifi/device"
echo 0x106b >"$wifi/subsystem_vendor"
echo 0x0173 >"$wifi/subsystem_device"
echo 529.140.2.0.0 >"$sys/class/dmi/id/bios_version"
update
[[ ! -s $work/calls ]] || fail "stock graphics configuration received the sleep stack"
touch "$sys/module/amdgpu/parameters/mbp143_gmux_runpm"
update
grep -qx macbookpro14-sleep-dkms "$work/packages" || fail "verified sleep configuration missed its drivers"
: >"$work/calls"
update
[[ ! -s $work/calls ]] || fail "repeat update reset the sleep policy"
pass "verified sleep stack, stock graphics exclusion and preserved sleep selection"

# The historical fixed PCI address is the Radeon on this 15-inch machine.
# On earlier boards the corrected rule follows Apple NVMe, even in another slot.
nvme="$sys/bus/pci/drivers/nvme/0000:02:00.0"
radeon="$sys/bus/pci/devices/0000:01:00.0"
mkdir -p "$nvme" "$radeon"
echo 0x106b >"$nvme/vendor"
echo 0x010802 >"$nvme/class"
echo 1 >"$nvme/d3cold_allowed"
echo 1 >"$radeon/d3cold_allowed"
nvme_fix="$ROOT/install/hardware/apple/fix-suspend-nvme.sh"
run bash -eu "$nvme_fix"
[[ $(<"$radeon/d3cold_allowed") == 1 && $(<"$nvme/d3cold_allowed") == 1 ]] || fail "15-inch model PCI power changed"
echo MacBook9,1 >"$model"
run bash -eu "$nvme_fix"
[[ $(<"$radeon/d3cold_allowed") == 1 && $(<"$nvme/d3cold_allowed") == 0 ]] || fail "NVMe quirk picked the wrong device"
# The controller in the 12-inch model also reports mass storage class 018002.
echo 0x018002 >"$nvme/class"
echo 0x2003 >"$nvme/device"
echo 1 >"$nvme/d3cold_allowed"
run bash -eu "$nvme_fix"
[[ $(<"$nvme/d3cold_allowed") == 0 ]] || fail "12-inch S3X missed"
echo 0x2004 >"$nvme/device"
echo 1 >"$nvme/d3cold_allowed"
run bash -eu "$nvme_fix"
[[ $(<"$nvme/d3cold_allowed") == 1 ]] || fail "unrelated mass-storage controller changed"
echo MacBookPro13,2 >"$model"
echo 0x2003 >"$nvme/device"
echo 1 >"$nvme/d3cold_allowed"
rule_file="$work/rules/80-omarchy-apple-nvme-suspend.rules"
rm "$rule_file"
sys_bind=--ro-bind run env SYSTEMD_IN_CHROOT=1 bash -eu "$nvme_fix"
[[ $(<"$nvme/d3cold_allowed") == 1 ]] || fail "installer changed live NVMe power"
grep -Fq 'ATTR{device}=="0x2003"' "$rule_file" || fail "installer missed the persistent S3X rule"
# An R4 installation already has the bind-only version of these rules.
sed -i 's/add|bind/bind/g' "$rule_file"
run bash -eu "$nvme_fix"
[[ $(<"$nvme/d3cold_allowed") == 0 ]] || fail "13-inch S3X missed"
grep -Fq 'ACTION=="add|bind"' "$rule_file" || fail "existing rule missed boot-time coldplug"
echo custom >"$work/rules/80-omarchy-apple-nvme-suspend.rules"
echo 1 >"$nvme/d3cold_allowed"
run bash -eu "$nvme_fix"
[[ $(<"$nvme/d3cold_allowed") == 1 && $(<"$work/rules/80-omarchy-apple-nvme-suspend.rules") == custom ]] || fail "custom NVMe policy replaced"
pass "NVMe follows the controller, preserves custom rules and excludes the 15-inch Radeon"

# User finalization in a clean install runs without interactive sudo.
echo MacBookPro13,2 >"$model"
echo 8600 >"$usb/idProduct"
run env OMARCHY_INSTALL_USER=installowner bash -eu "$ROOT/install/hardware/apple/input.sh"
grep -qx 'group -aG t1bridge installowner' "$work/calls" || fail "system phase missed the install owner's T1 group"
for attempt in 1 2; do
  run env OMARCHY_INSTALL_USER= bash -eu "$ROOT/install/hardware/apple/input.sh"
done
[[ $(grep -c '^t1bridge$' "$work/state/provisioning/groups") == 1 ]] || fail "deferred T1 group grant not recorded once"
pass "T1 group access is ready before unprivileged owner finalization"

# The T1 package preset links the hardware service into multi-user.target.
# Keep the login path available even when the Mac has lost its bridge firmware.
touchbar_unit=t1-touchbar-hw.service
wants="$work/system/$touchbar_unit"
ln -s "/usr/lib/systemd/system/$touchbar_unit" "$wants"
rm -f "$work/dev/touchbar"
touch "$work/state/t1bridge/setup-pending"
run omarchy-setup-apple-input t1-system
[[ ! -L $wants ]] || fail "missing DRM device still delays boot"
ln -s /opt/custom/touchbar "$wants"
touch "$work/state/t1bridge/setup-pending"
run omarchy-setup-apple-input t1-system
[[ $(readlink "$wants") == /opt/custom/touchbar ]] || fail "custom Touch Bar activation replaced"
touch "$work/dev/touchbar" "$work/state/t1bridge/setup-pending"
: >"$work/calls"
run omarchy-setup-apple-input t1-system
grep -qx "enable $touchbar_unit" "$work/calls" || fail "running Touch Bar missed hardware service"
pass "missing and present Touch Bar DRM devices, including an administrator's unit"
