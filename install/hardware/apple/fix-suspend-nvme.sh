# Apple NVMe controllers on these Macs can disappear on wake from D3cold.
# The 15-inch models have a Radeon at the address used by the old service.
(
  [[ -r /sys/class/dmi/id/sys_vendor && $(</sys/class/dmi/id/sys_vendor) == "Apple Inc." ]] || exit 0
  model=$(cat /sys/class/dmi/id/product_name 2>/dev/null) || exit 0
  case "$model" in
    MacBook8,1|MacBook9,1|MacBook10,1|MacBookPro1[34],[123]) ;;
    *) exit 0 ;;
  esac

  unit=/etc/systemd/system/omarchy-nvme-suspend-fix.service
  legacy_sha=7dcd24e421986f79b6f9c51b3165443752953364e4355af8e76baa1329b0d61c
  if [[ ! -L $unit && -f $unit ]] && [[ $(sha256sum "$unit") == "$legacy_sha  $unit" ]]; then
    sudo systemctl disable omarchy-nvme-suspend-fix.service
    sudo rm -- "$unit"
    sudo systemctl daemon-reload
  fi

  case "$model" in
    MacBookPro13,3|MacBookPro14,3) exit 0 ;;
  esac

  rule='ACTION=="bind", SUBSYSTEM=="pci", DRIVER=="nvme", ATTR{vendor}=="0x106b", ATTR{class}=="0x010802", TEST=="d3cold_allowed", ATTR{d3cold_allowed}="0"'
  rule_file=/etc/udev/rules.d/80-omarchy-apple-nvme-suspend.rules
  rules=$rule
  if [[ $model == MacBookPro13,2 ]]; then
    # Apple's S3X binds to nvme with a mass-storage class on this board.
    rules+=$'\n'${rule/'ATTR{class}=="0x010802"'/'ATTR{class}=="0x018002", ATTR{device}=="0x2003"'}
  fi
  [[ ! -L $rule_file ]] || exit 0
  if [[ -e $rule_file ]]; then
    installed=$(<"$rule_file")
    [[ $installed == "$rule" || $installed == "$rules" ]] || exit 0
  fi
  if [[ ${installed:-} != "$rules" ]]; then
    sudo mkdir -p /etc/udev/rules.d
    printf '%s\n' "$rules" | sudo tee "$rule_file" >/dev/null
    if [[ -S /run/udev/control ]]; then sudo udevadm control --reload; fi
  fi

  for controller in /sys/bus/pci/drivers/nvme/????:??:??.?; do
    [[ -e $controller/d3cold_allowed && $(<"$controller/vendor") == 0x106b ]] || continue
    class=$(<"$controller/class")
    if [[ $class == 0x010802 || ( $model == MacBookPro13,2 && $class == 0x018002 &&
          -r $controller/device && $(<"$controller/device") == 0x2003 ) ]]; then
      echo 0 | sudo tee "$controller/d3cold_allowed" >/dev/null
    fi
  done
)
