#!/bin/bash

set -euo pipefail

source "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/base-test.sh"

helper="$ROOT/bin/omarchy-install-video-decode"
test_tmp=$(mktemp -d)
trap 'rm -rf "$test_tmp"' EXIT

# The Snapdragon check answers from a file, so each case picks the platform.
mkdir -p "$test_tmp/bin"
cat >"$test_tmp/bin/omarchy-hw-aarch64-qualcomm" <<'STUB'
#!/bin/bash
[[ -e $OMARCHY_TEST_QUALCOMM ]]
STUB
chmod +x "$test_tmp/bin/omarchy-hw-aarch64-qualcomm"
cat >"$test_tmp/bin/omarchy-hw-match" <<'STUB'
#!/bin/bash
[[ -f $OMARCHY_TEST_MODEL ]] && grep -qi -- "$1" "$OMARCHY_TEST_MODEL"
STUB
chmod +x "$test_tmp/bin/omarchy-hw-match"
export OMARCHY_TEST_MODEL="$test_tmp/model"
export OMARCHY_TEST_QUALCOMM="$test_tmp/qualcomm"
export PATH="$test_tmp/bin:$ROOT/bin:$PATH"

new_home() {
  local home="$test_tmp/home-$1"
  mkdir -p "$home/.config"
  echo "$home"
}

run_helper() {
  HOME="$1" bash "$helper"
}

shipped="$ROOT/config/chromium-flags.conf"
features=$(grep -- '^--enable-features=' "$shipped")

touch "$OMARCHY_TEST_QUALCOMM"
home=$(new_home shipped)
cp "$shipped" "$home/.config/chromium-flags.conf"
cp "$shipped" "$home/.config/chrome-flags.conf"
run_helper "$home"
run_helper "$home"
# Chrome, the default, reads its own flags file beside Chromium's.
for conf in "$home/.config/chromium-flags.conf" "$home/.config/chrome-flags.conf"; do
  (( $(grep -c -- '^--use-angle=gles-egl$' "$conf") == 1 )) || fail "Snapdragon ${conf##*/} gets ANGLE on GLES once" "$(cat "$conf")"
  grep -Fxq -- "$features,AcceleratedVideoDecoder" "$conf" || fail "Snapdragon ${conf##*/} keeps its features and adds AcceleratedVideoDecoder once" "$(cat "$conf")"
  (( $(grep -c -- '^--enable-features=' "$conf") == 1 )) || fail "Snapdragon ${conf##*/} keeps one feature list" "$(cat "$conf")"
done
[[ ! -e $home/.config/mpv ]] || fail "Snapdragon setup only configures the browsers"
pass "Snapdragon setup adds Chromium flags once"

rm "$OMARCHY_TEST_QUALCOMM"
echo 'MacBookPro8,2' >"$OMARCHY_TEST_MODEL"
home=$(new_home macbook)
cp "$shipped" "$home/.config/chromium-flags.conf"
mkdir -p "$home/.config/mpv"
printf '%s\n' '[software]' 'hwdec=no' 'vo=gpu-next' >"$home/.config/mpv/mpv.conf"
run_helper "$home"
cp "$home/.config/mpv/mpv.conf" "$test_tmp/macbook-first.conf"
run_helper "$home"
cmp -s "$home/.config/mpv/mpv.conf" "$test_tmp/macbook-first.conf" || fail "MacBook decoding setup is idempotent"
for option in hwdec=vaapi vo=gpu gpu-api=opengl; do
  grep -Fxq "$option" "$home/.config/mpv/mpv.conf" || fail "MacBook decoding sets $option"
done
cmp -s "$shipped" "$home/.config/chromium-flags.conf" || fail "MacBook decoding keeps Chromium defaults"
pass "MacBook decoding uses VA-API and OpenGL outside existing mpv profiles without browser flags"

home=$(new_home macbook-choices)
mkdir -p "$home/.config/mpv"
printf '%s\n' 'hwdec=no' 'vo=gpu-next' 'gpu-api=vulkan' >"$home/.config/mpv/mpv.conf"
cp "$home/.config/mpv/mpv.conf" "$test_tmp/macbook-choices.conf"
run_helper "$home"
cmp -s "$home/.config/mpv/mpv.conf" "$test_tmp/macbook-choices.conf" || fail "MacBook decoding preserves all global user choices"
pass "MacBook decoding preserves all global user choices"

home=$(new_home macbook-xdg)
XDG_CONFIG_HOME="$home/custom-config" run_helper "$home"
[[ -f $home/custom-config/mpv/mpv.conf && ! -e $home/.config/mpv ]] || fail "MacBook decoding honors XDG_CONFIG_HOME"
echo 'MacBookPro8,1' >"$OMARCHY_TEST_MODEL"
home=$(new_home untested-macbook)
run_helper "$home"
[[ ! -e $home/.config/mpv ]] || fail "untested MacBooks keep their video defaults"
pass "MacBook decoding honors XDG_CONFIG_HOME and leaves untested models alone"
