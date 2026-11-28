# MacBookPro13,2 speaker profile

The reference 13-inch Mac running Ubuntu identified the board as `Mac-66E35819EE2D0D05` and the Cirrus codec as `1013:8409` with subsystem `106b:3600`. ALSA reports built-in speaker pins 0x24 and 0x25, headphones at 0x2c, and an internal microphone at 0x44. The pinned Apple CS8409 driver programs four SSM3515 amplifiers for this subsystem. Its PCM slots carry left tweeter, right tweeter, left woofer and right woofer. Acoustic confirmation of these positions is pending.

The profile uses AppleHDA layout 54 (0x36) and path map 34. The layout matches the codec and speaker paths. Its number agrees with the subsystem's 0x36 byte, following the white-room machine's 0x39/layout 57 mapping. This association was inferred from these records. Ubuntu did not expose a readable macOS layout-id property.

## Source and reproduction

The reference used Apple’s Monterey 12.6 recovery image, build 21G115. The Apple RSA signature and all 63 SHA-256 chunks of `BaseSystem.dmg` verified. In the image, both resources are under `macOS Base System/System/Library/Extensions/AppleHDA.kext/Contents/Resources/`.

| Resource | SHA-256 of original compressed bytes |
| --- | --- |
| layout54.xml.zlib | `bcbca6678d47c22f294fe9813657d208f6644cbcf4ddfbd4ac21297e60dfd9b4` |
| Platforms.xml.zlib | `8e9dda3a6634c3d0d022028c3d4a61aa6a54f636d09b2c6a7fa0fed898cc1c40` |

From the root of the package repository, set `layout` to the extracted layout54.xml.zlib. The reconstruction checks the layout, stage types and splitter ports before generating a PipeWire graph. The white-room measurement tool then probes its stages through PipeWire.

```bash
tools=docs/vintage-macs
recipe=pkgbuilds/macbookpro-cs8409
work=$(mktemp -d)
cc -std=c11 -fPIC -shared "$recipe/linked-limiter.c" -o "$work/linked-limiter.so" -lm
python "$tools/layout54.py" "$layout" "$work/linked-limiter.so" "$work/layout54.conf"
python "$tools/measure.py" "$work/layout54.conf" "$work/profile.json"
cmp "$work/profile.json" "$recipe/mbp132-speaker-profile.json"
```

The common EQ stages contain 2, 4 and 13 sections per side. The two output stages contain 7 and 9 sections per side. The Linux profile reproduces the static filters and channel gains at unity input gain with a shared −12 dBFS peak ceiling. Apple's nonlinear compression and thermal protection are outside this reconstruction. The installed profile contains the measured filter table. Its SHA-256 is `0e215787e1d3a42716d3c8a2a367e13705e5d3a86e9037164a84381d707c29a3`.

At six rates from 44.1 to 192 kHz and four block sizes, the packaged graph matched 1,573,536 output samples from this static reference. The existing 15-inch graph passed the same matrix against its original PCM fingerprints. Both are digital tests. A low-volume listening check on the 13-inch Mac should cover both sides, both speaker pairs, volume and mute, followed by headphone insertion and removal.
