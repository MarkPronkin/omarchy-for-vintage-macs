echo "Set up the supported Intel Mac input devices"

# An update that started with the previous omarchy-update is already running
# its old script. Cover that first upgrade and updates started via pacman.
if [[ ${OMARCHY_APPLE_INPUT_CHECKED:-} != "1" ]]; then
  omarchy-update-apple-input || echo "Apple hardware setup is pending. Run omarchy update to retry." >&2
fi
