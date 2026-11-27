# The offline image carries the optional trackpad and speaker packages.
# On the install target, provision the system driver before per-user setup.
# Machine data is imported later from this machine's own EFI partition.
if omarchy-hw-match '^MacBookPro\(13,2\|14,3\)$' && omarchy-hw-apple-input t1; then
  omarchy-setup-apple-input t1-system
fi
if omarchy-hw-apple-input sleep; then
  omarchy-setup-apple-input sleep
fi
if omarchy-hw-apple-input trackpad; then
  omarchy-setup-apple-input trackpad-driver || echo "Trackpad Haptics will retry during omarchy update." >&2
fi
if omarchy-hw-apple-input speakers; then
  omarchy-setup-apple-input speakers || echo "MacBook Pro speaker setup will retry during omarchy update." >&2
fi
if omarchy-hw-apple-input alpine-ridge; then
  omarchy-setup-apple-input alpine-ridge || echo "Alpine Ridge setup will retry during omarchy update." >&2
fi
