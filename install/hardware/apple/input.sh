# The offline image carries the optional trackpad and speaker packages.
# On the install target, provision the system driver before per-user setup.
# Machine data is imported later from this machine's own EFI partition.
grant_input_group() {
  local group=$1 groups_file=/var/lib/omarchy/provisioning/groups
  if [[ -n ${OMARCHY_INSTALL_USER:-} ]]; then
    usermod -aG "$group" "$OMARCHY_INSTALL_USER"
  elif [[ -v OMARCHY_INSTALL_USER ]]; then
    # The deferred install creates its owner on first boot.
    mkdir -p "${groups_file%/*}"
    grep -Fxq "$group" "$groups_file" 2>/dev/null || echo "$group" >> "$groups_file"
  fi
}

if omarchy-hw-match '^MacBookPro\(13,2\|14,3\)$' && omarchy-hw-apple-input t1; then
  omarchy-setup-apple-input t1-system
  grant_input_group t1bridge
fi
if omarchy-hw-apple-input sleep; then
  omarchy-setup-apple-input sleep
fi
if omarchy-hw-apple-input trackpad; then
  if omarchy-setup-apple-input trackpad-driver && omarchy-pkg-present trackpad-haptics; then
    grant_input_group trackpad-haptics
  else
    echo "Trackpad Haptics will retry during omarchy update." >&2
  fi
fi
if omarchy-hw-apple-input speakers; then
  omarchy-setup-apple-input speakers || echo "MacBook Pro speaker setup will retry during omarchy update." >&2
fi
if omarchy-hw-apple-input alpine-ridge; then
  omarchy-setup-apple-input alpine-ridge || echo "Alpine Ridge setup will retry during omarchy update." >&2
fi
