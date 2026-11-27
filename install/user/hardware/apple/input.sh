if omarchy-hw-apple-input trackpad && omarchy-pkg-present trackpad-haptics; then
  omarchy-setup-apple-input trackpad || echo "Trackpad Haptics will retry during omarchy update." >&2
fi
if omarchy-hw-apple-input t1 && omarchy-pkg-present omatouchbar; then
  omarchy-setup-apple-input t1-user
fi
