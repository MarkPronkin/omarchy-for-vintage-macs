# Detect MacBook models that need SPI keyboard modules.
# Not every machine has a DMI product name, and under set -e an unguarded read
# of a missing one aborts the hardware pass.
product_name="$(cat /sys/class/dmi/id/product_name 2>/dev/null || true)"
if [[ $product_name =~ MacBook[89],1|MacBook1[02],1|MacBookPro13,[123]|MacBookPro14,[123] ]]; then
  echo "Detected MacBook with SPI keyboard"

  # The supported haptic pads use the in-tree applespi keyboard transport.
  # Two DKMS packages providing applespi would compete for the same module.
  if ! omarchy-hw-apple-input trackpad && [[ $product_name != "MacBookPro13,2" ]]; then
    omarchy-pkg-add macbook12-spi-driver-dkms
  fi
  file=/etc/mkinitcpio.conf.d/macbook_spi_modules.conf
  if [[ ! -e $file && ! -L $file ]]; then
    sudo mkdir -p /etc/mkinitcpio.conf.d
    if [[ $product_name == "MacBook8,1" ]]; then
      modules="applespi spi_pxa2xx_platform spi_pxa2xx_pci"
    else
      modules="applespi intel_lpss_pci spi_pxa2xx_platform"
    fi
    printf 'MODULES+=(%s)\n' "$modules" | sudo tee "$file" >/dev/null
  fi
fi
