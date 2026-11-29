# Apple NVMe controllers on these Macs can disappear on wake from D3cold.
# The 15-inch models have a Radeon at the address used by the old service.
(
  [[ -r /sys/class/dmi/id/sys_vendor && $(</sys/class/dmi/id/sys_vendor) == "Apple Inc." ]] || exit 0
  model=$(cat /sys/class/dmi/id/product_name 2>/dev/null) || exit 0
  case "$model" in
    MacBook8,1|MacBook9,1|MacBook10,1|MacBookPro1[34],[123]) ;;
    *) exit 0 ;;
  esac
  in_chroot=0
  if systemd-detect-virt --quiet --chroot; then in_chroot=1; fi

  unit=/etc/systemd/system/omarchy-nvme-suspend-fix.service
  legacy_sha=7dcd24e421986f79b6f9c51b3165443752953364e4355af8e76baa1329b0d61c
  if [[ ! -L $unit && -f $unit ]] && [[ $(sha256sum "$unit") == "$legacy_sha  $unit" ]]; then
    sudo systemctl disable omarchy-nvme-suspend-fix.service
    sudo rm -- "$unit"
    if (( ! in_chroot )); then sudo systemctl daemon-reload; fi
  fi

  case "$model" in
    MacBookPro13,3|MacBookPro14,3) exit 0 ;;
  esac

  # The root filesystem's udev coldplug sends "add" for controllers already
  # bound in the initramfs. A later driver rebind sends "bind".
  rule='ACTION=="add|bind", SUBSYSTEM=="pci", DRIVER=="nvme", ATTR{vendor}=="0x106b", ATTR{class}=="0x010802", TEST=="d3cold_allowed", ATTR{d3cold_allowed}="0"'
  rule_file=/etc/udev/rules.d/80-omarchy-apple-nvme-suspend.rules
  rules=$rule
  s3x=0
  case $model in MacBook9,1|MacBookPro13,2) s3x=1 ;; esac
  if (( s3x )); then
    # Apple's S3X binds to nvme with a mass-storage class on these boards.
    rules+=$'\n'${rule/'ATTR{class}=="0x010802"'/'ATTR{class}=="0x018002", ATTR{device}=="0x2003"'}
  fi
  [[ ! -L $rule_file ]] || exit 0
  if [[ -e $rule_file ]]; then
    installed=$(<"$rule_file")
    case "$installed" in
      "$rule"|"$rules"|"${rule/add|bind/bind}"|"${rules//add|bind/bind}") ;;
      *) exit 0 ;;
    esac
  fi
  if [[ ${installed:-} != "$rules" ]]; then
    sudo mkdir -p /etc/udev/rules.d
    printf '%s\n' "$rules" | sudo tee "$rule_file" >/dev/null
    if (( ! in_chroot )) && [[ -S /run/udev/control ]]; then sudo udevadm control --reload; fi
  fi

  # In arch-chroot /sys belongs to the installer. The installed system
  # applies its rule when its own udev enumerates the controller at boot.
  if (( in_chroot )); then exit 0; fi

  for controller in /sys/bus/pci/drivers/nvme/????:??:??.?; do
    [[ -e $controller/d3cold_allowed && $(<"$controller/vendor") == 0x106b ]] || continue
    class=$(<"$controller/class")
    if [[ $class == 0x010802 || ( $s3x == 1 && $class == 0x018002 &&
          -r $controller/device && $(<"$controller/device") == 0x2003 ) ]]; then
      echo 0 | sudo tee "$controller/d3cold_allowed" >/dev/null
    fi
  done
)
