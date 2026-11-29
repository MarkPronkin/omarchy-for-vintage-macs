echo "Use analog stereo for the built-in speakers on MacBookPro13,2"

omarchy-hw-match '^MacBookPro13,2$' || exit 0
unit=mbp143-open-matched-speakers.service
[[ -f /usr/lib/systemd/user/$unit ]] || exit 0

# Retire the packaged host. Keep an administrator's replacement or drop-ins.
fragment=$(systemctl --user show "$unit" -p FragmentPath --value)
drop_ins=$(systemctl --user show "$unit" -p DropInPaths --value)
[[ $fragment == "/usr/lib/systemd/user/$unit" && -z $drop_ins ]] || exit 0
if ! systemctl --user is-enabled --quiet "$unit" && ! systemctl --user is-active --quiet "$unit"; then
  exit 0
fi

if ! pactl info >/dev/null 2>&1; then
  echo "Waiting for the audio session to restore stereo playback"
  exit 75
fi
systemctl --user stop "$unit"

# The host restores the previous profile on exit unless it started in surround.
card=alsa_card.pci-0000_00_1f.3
profile=$(pactl --format=json list cards | jq -r --arg card "$card" '.[] | select(.name == $card) | .active_profile')
case $profile in
  output:analog-surround-40|output:analog-surround-40+input:analog-stereo)
    pactl set-card-profile "$card" "${profile/analog-surround-40/analog-stereo}"
    ;;
esac
systemctl --user disable "$unit"
