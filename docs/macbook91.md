# 12-inch Retina MacBook (2016)

The fork's hardware installer recognizes the Apple `MacBook9,1`. The matching x86 installation media carry the CS4208 driver, speaker tuning, FaceTime HD driver and camera application. Setup uses the existing Omarchy SPI trackpad support. The camera downloads its firmware and sensor calibration from Apple on the first network connection.

## Build installation media

Build from the runtime, package and ISO branches together on an x86_64 ISO build host with Docker. The local-source build places the MacBook packages in the offline mirror for hardware detection during installation.

```bash
repo=https://github.com/MarkPronkin/omarchy-for-vintage-macs.git
git clone --depth 1 --branch vintage-macs "$repo" omarchy
git clone --depth 1 --branch vintage-macs-packages "$repo" omarchy-pkgs
git clone --depth 1 --branch vintage-macs-iso "$repo" omarchy-iso
cd omarchy-iso
bin/omarchy-iso-make --local-source ../omarchy ../omarchy-pkgs
```

## Audio and display

The `macbook91-audio-dkms` package supports Linux 7.2 and 7.3. It registers the dedicated four-channel speaker PCM, gives the card a stable name for ALSA UCM, and exposes separate headphone and built-in microphone routes. WirePlumber applies the measured `macbook91-open-v3` EQ and linked −3 dBFS peak limiter to **Internal Speakers**. The driver saves the speaker codec's firmware state at boot and restores it on wake.

Hyprland selects the bundled ICC profile for the built-in `0610:a027` panel when its full EDID fingerprint matches. The profile uses the panel's advertised primaries and gamma. Existing explicit monitor color settings take precedence.

## Sleep and camera

On the tested Mac, `/sys/power/mem_sleep` reports `s2idle [deep]`. The Apple S3X SSD (`106b:2003`, PCI class `018002`) needs `d3cold_allowed=0` for the tested sleep configuration. The fork's udev rule applies this at boot and on driver rebind. The device journal recorded an S3 entry, wake and suspend exit about 16 hours 29 minutes apart, followed by user-confirmed speaker playback. Hibernation from a full power-off remains unresolved. Testing it requires saving your work.

Open **Camera** (Plasma Camera) for the native FaceTime HD viewfinder. The patched libcamera 0.7.2 and its matching IPA modules are installed together on this model. V4L2 clients, including Chromium, can enumerate the sensor's supported discrete modes.

## Verify an installation

After booting the installed kernel, run the following commands from the desktop.

```bash
dkms status -m macbook91-audio
aplay -l
wpctl status -n
cat /sys/power/mem_sleep
omarchy-hw-apple-panel --with-profile
facetimehd-cam -l
```

Look for `CS4208 MacBook Speakers`, **Internal Speakers**, the internal microphone, and the panel connector followed by its ICC path. After the camera firmware download, the camera list should contain FaceTime HD. With work saved, suspend and wake the Mac, play audio, and try the headphone jack.

The original MacBook tests confirmed internal microphone capture, headphone switching, playback after deep sleep, live camera preview and browser capture. The packaged kernel modules build against Omarchy 7.2.15 and 7.3.6. Physical reinstall and suspend/resume with the rebuilt ISO still need verification.
