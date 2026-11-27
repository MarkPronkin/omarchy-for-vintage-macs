# The offline image carries the optional trackpad and speaker packages.
# T1 driver switching and Apple machine-data import run in the updater.
if omarchy-hw-apple-input trackpad; then
  omarchy-setup-apple-input trackpad-driver || echo "Trackpad Haptics will retry during omarchy update." >&2
fi
if omarchy-hw-apple-input speakers; then
  omarchy-setup-apple-input speakers || echo "MacBook Pro speaker setup will retry during omarchy update." >&2
fi
if omarchy-hw-apple-input alpine-ridge; then
  omarchy-setup-apple-input alpine-ridge || echo "Alpine Ridge setup will retry during omarchy update." >&2
fi
