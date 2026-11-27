# The white-room handoff drives the panel with Intel and the external ports
# with Radeon. Preserve the order in the greeter and desktop after reinstall.
(
  omarchy-hw-match '^MacBookPro14,3$' || exit 0
  intel=/sys/bus/pci/devices/0000:00:02.0
  radeon=/sys/bus/pci/devices/0000:01:00.0
  [[ -r $intel/boot_vga && $(<"$intel/boot_vga") == 1 &&
     $(<"$intel/vendor") == 0x8086 && $(<"$intel/device") == 0x591b &&
     -r $radeon/vendor && $(<"$radeon/vendor") == 0x1002 &&
     $(<"$radeon/device") == 0x67ef ]] || exit 0
  config=/etc/sddm.conf.d/zz-mbp143-intel.conf
  [[ ! -e $config && ! -L $config ]] || exit 0
  sudo mkdir -p /etc/sddm.conf.d
  sudo tee "$config" >/dev/null <<'CONF'
[Wayland]
CompositorCommand=/usr/share/omarchy/default/hardware/apple/sddm-intel --greeter
SessionCommand=/usr/share/omarchy/default/hardware/apple/sddm-intel
CONF
)
