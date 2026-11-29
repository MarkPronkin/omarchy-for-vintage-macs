# Intel Mac hardware integration

Omarchy’s x86 hardware pass configures the detected input, audio and USB hardware. The ordinary updater provisions T1Bridge, retries incomplete setup, and uses the same detection on an existing installation. The installer image contains optional trackpad and speaker packages for offline use. T1Bridge, fingerprint packages and sleep modules come from the Omarchy package channel during an update. Package builders verify the upstream T1Bridge payloads with the release signer’s vendored public key.

| Hardware signal | Native behavior | Coverage |
| --- | --- | --- |
| Apple DMI and USB `05ac:8600`, or the T1 MacBook Pro family with its `APP7777` ACPI device | T1Bridge DRM, private network, authenticated fingerprint services, OmarchyBar and settings | 2016/2017 13-inch four-port and 15-inch T1 MacBook Pros. The upstream launcher owns the renderer. |
| Apple SPI `APP000D` and a validated actuator profile | Early keyboard transport and adjustable haptics, socket-activated player, settings and optional shell feedback | MacBook9,1 and MacBookPro14,3. Three upstream driver inputs match on 7.2.15 and 7.3.6. |
| MacBookPro13,2 with Apple SPI `APP000D` | The driver reads the actuator descriptor and enables one-shot desktop feedback on a recognized report format. Physical click strength stays at the factory setting. | The settings app reports device readiness. |
| CS8409 `1013:8409`, Apple subsystem `106b:3600`, MacBookPro13,2 | Codec driver and direct analog stereo speaker playback | Playback checked on a 2016 four-port 13-inch MacBook Pro. |
| CS8409 `1013:8409`, Apple subsystem `106b:3900`, MacBookPro14,3 | Codec resume fix and four-channel speaker tuning | Packaged driver for 7.2.15. Existing provider and higher-priority user units take precedence. |
| Connected internal eDP panel, EDID manufacturer/product `0610:a030` | Hyprland EDID color management | Connector discovered at runtime. Monitor preferences take precedence. |
| MacBookPro13,2 or MacBookPro14,3 with Alpine Ridge xHCI `8086:15d4` | Keep this controller available for SuperSpeed hotplug | Existing udev policy at the managed path takes precedence. |
| MacBookPro14,3, EFI `529.140.2.0.0`, kernel `7.2.15-4-omarchy`, verified GMUX runtime interface, Alpine Ridge NHI and Apple BCM43602 | Matched Thunderbolt, Wi-Fi, EC wake and suspend policy | An explicit boot sleep mode and existing manually managed stack take precedence. |
| MacBookPro14,3 and the T1 ASOC firmware path | Restore panel power and acknowledge active brightness on wake | Retains an existing legacy panel hook. |

## Touch Bar and trackpad APIs

Run `omatouchbar ctl controls` to see the visible controls and strip coordinates. Scripts can tap, hold, drag or send multi-touch frames, Fn input and prompt text through the same handler as physical input. For example, `omatouchbar ctl tap 120 30` taps the control at that point. The package installs the command reference in `/usr/share/doc/omatouchbar/README.md`.

Run `trackpad-haptics capabilities` to query the active backend. Setup lists Trackpad Haptics on a supported SPI Mac or when another backend advertises playback. Launcher hover, workspace navigation, sliders, held keys, dictation and Touch Bar gestures send feedback through the versioned trackpad API, which applies each source’s settings. The package installs the protocol reference in `/usr/share/doc/trackpad-haptics/api.md`.

## Installation and recovery

On the selected internal disk the whole-disk ISO installer checks FAT EFI system partitions before formatting. It copies only `EFI/APPLE/EMBEDDEDOS/{FDRData,combined.memboot,version.plist}` into a root-private directory in the live system. After mounting the new ESP it checks the parent disk before restoring the files. Mount or verification errors stop the destructive path. Free-space and pre-mounted layouts retain their existing ESP. Keep an independent same-Mac backup through installation. Ordinary updates never copy firmware onto the ESP.

The first update installs matching headers and checks the T1 DKMS results, including a signer when the running kernel enforces signed modules, before switching the renderer or rebuilding boot files. The upstream importer validates the preserved data. A failed import stays pending, allowing an update after the next boot or after connecting the original EFI volume. The root-owned calibration file, enrolled fingers, user renderer and application preferences are preserved. Fingerprint enrollment is attended. [Mac user instructions](../manual/44-mac-support.md)

## Validation

| Scenario | Evidence |
| --- | --- |
| Fresh and upgraded unsupported PC, T2, trackpad-only, speaker-only, T1-only and combined devices | Isolated sysfs, package, service and firewall fixtures exercise the actual installation and update entry points. A PC with superficially matching peripherals receives no packages or services. |
| Interrupted package installation, failed T1 or SPI driver build, missing calibration, repeated update and manual opt-out | Fixtures verify the legacy SPI rollback, importer retry, no repeated import, scoped firewall rule, preservation of a custom or removed renderer, and retention of a disabled user speaker unit. |
| Whole-disk EFI handling | Installer tests exercise selected-disk staging, USB exclusion, retry after formatting, restore, wrong target, missing data, file type and destination conflicts. The storage tests use disposable fixtures. |
| Package construction | All twelve x86 package recipes were built locally. Each signed T1Bridge payload was compared with its repackaged file contents and symlinks. Pacman resolved all twelve using only the candidate packages and the standard Omarchy and Arch catalogs against an empty database. A separate installation into an empty root verified files and units, with installation hooks disabled for the extraction test. |
| Physical MacBookPro14,3 on Omarchy 7.2.15-4 | The packaged clients queried the active 2170×60 renderer and adjustable Apple SPI actuator. The packaged haptic, CS8409, Thunderbolt, BCM43602 and EC modules built against the installed headers and matched the five running modules’ source versions. Isolated Quickshell sent an actual feedback datagram through the packaged plugin only when enabled. The packaged audio graph matched the independently measured configuration, and a routing fixture checked headphone exclusion and restoration of the previous profile. |

A full disk erase and first boot, a fresh physical Touch ID enrollment, another Mac model, an unattended long sleep and external-display hotplug still need acceptance on physical machines. The previous lid and USB 3 resume tests used this Mac’s existing Intel graphics handoff. They establish behavior only on that configuration. The 7.3.6 haptic source match does not establish physical behavior on that kernel.

The experimental EFI/GMUX handoff, Radeon firmware link parking and battery trials remain outside the installer. They rely on firmware-specific ACPI, a recoverable alternate boot entry and graphics-stack changes. The measurements did not establish a repeatable battery gain from the firmware link-parking change. Automatic cold-boot graphics switching requires independent cold-boot, recovery and external-display tests before becoming a default.

## Coordinated release

Publish the optional packages in the Omarchy x86 repository before releasing the consuming Omarchy change. Rebuild the ISO with both the updated optional package list and its pre-format EFI preservation hook. Older installation media cannot recover data erased by a previous installation. The support matrix covers these coordinated sources.
