# Omarchy for Vintage Macs R9

`omarchy-vintage-macs-2026-11-29-r9-x86_64.iso`

SHA-256 `2c136e182f807e863a7168d23c6d29d6160f98252ff10d12b04b348fcb47154c` · 6,431,526,912 bytes

## White-room MacBookPro14,3

R9 generates a board file for the BCM43602 when the MacBookPro14,3 DMI identity and Apple PCI subsystem `106b:0173` both match. It selects the board’s antenna chains and RF switch mapping, uses the configured wireless country, and preserves existing administrator firmware overrides. This Mac used its configured DE regulatory domain. The installed 15-inch file contains no donor MAC, power curves or temperature calibration. The switch values are documented by a project for the same model and were verified by association and data transfers on this Mac. [15-inch board reference](https://github.com/gavinmclelland/omarchy-macbookpro14-3/blob/05ee1349eeabd39daca7127cf6f429a26ffede17/firmware/brcm/brcmfmac43602-pcie.txt)

The fix is installed on the physical laptop under `/usr/lib/firmware/brcm/brcmfmac43602-pcie.Apple Inc.-MacBookPro14,3.txt`. The existing sleep-patched Wi-Fi driver reloaded its settings. A second run generated identical contents. The original NetworkManager profiles were restored, Wi-Fi was switched off again, and Ethernet, DNS, policy routing and the active VPN tunnel were verified.

Measurements used the wired 13-inch Mac as the LAN peer and used the same access point for all Wi-Fi tests. The test bound its data socket to the selected interface and verified the traffic with interface byte counters. The 15-inch Ethernet adapter negotiated 100 Mbit/s. Wireless tests were independent of that adapter.

| Local path | Download to 15-inch Mac, Mbit/s | Upload from 15-inch Mac, Mbit/s |
|---|---:|---:|
| Original Wi-Fi, 2.4 GHz | 46.6–51.0 | 20.3–38.1 |
| R9, forced 2.4 GHz | 70.3–78.4 | 28.4–29.9 |
| R9, automatic 5 GHz | 135.2–287.3 | 160.6–250.9 |
| Ethernet | 94.2 | 94.1 |

The original driver advertised only 2.4 GHz. With R9 settings, automatic selection associated on 5 GHz channel 52. The 2.4 GHz test associated on channel 11. Two further reconnects passed, followed by a 75-second association and another transfer. The physical laptop stayed running throughout. Cold boot, long sessions, and sleep/resume on physical hardware remain unverified for this revision.

## Installer and update verification

The published source commits for the tested trees are [runtime](https://github.com/MarkPronkin/omarchy-for-vintage-macs/commit/20e3c52d1f6ad0f3f924bd5e3e9c3eb9f240ec11), [package recipes](https://github.com/MarkPronkin/omarchy-for-vintage-macs/commit/3aa86131951edd3c0699928c89569de3f140a5ec), and [ISO builder](https://github.com/MarkPronkin/omarchy-for-vintage-macs/commit/3a10b586b8e0fc425f18e7bdc996a69ba4731aa8). Omarchy and Omarchy Settings are `4.5.0-4.4`.

| Check | Result |
|---|---|
| MacBookPro14,3 clean install | The ISO booted as read-only USB media under UEFI and completed 12 phases on disposable NVMe. The guest saw the 15-inch radio and codec identities during target setup. Its installed board file used the 15-inch switch mapping. It excluded the 13-inch Wi-Fi DKMS and preserved three synthetic T1 EFI records by checksum. |
| MacBookPro13,2 regression | The encrypted whole-drive install completed 12 phases and booted from disk. It included its own Wi-Fi driver and board mapping. A separate generator test matched R8 byte for byte across RU, DE and the world default. Physical 13-inch results below come from the existing installation. |
| Installer tests | The project’s VM-free shell suite and Python suite passed. Python ran 791 tests with 10 skipped. |
| System Update | Inside each installed guest, the real hardware update command, exercised with isolated matching PCI identity and firmware storage, generated a board file, ran a second time without modifying it, and preserved an edited file. |
| Boot, display and hardware | Both guests booted from the installed disk with installer media removed. The 13-inch keyboard text fallback and 15-inch default live entry reached the welcome and language screens. The installed guests selected the expected EDID profiles and passed USB Ethernet hotplug, haptic driver, and speaker routing checks. QEMU does not emulate Broadcom RF or physical haptic feedback. UEFI tests used Secure Boot disabled. GRUB reported that its SBAT data level (4) differs from its build-time level (6). Secure Boot remains unverified. |

## Physical 13-inch T1 after the SMC reset

On November 29, the owner performed the SMC reset. The installed MacBookPro13,2 booted and was reachable over SSH. It was running Omarchy `4.5.0-4.2`, pinned in pacman. Its ACPI tables exposed the T1 companion and both factory methods. Its kernel saw only the USB root hubs. Keeping the internal Intel host controller awake at D0 for 40 seconds left its powered internal port HS03 at `not attached`.

With explicit permission, the Mac ran the factory DFU request once and then the normal T1 reset once. Both ACPI calls returned `0x0`. During 35 seconds of observation after each call the host port reported power and receiver detection, with no connected device. The kernel recorded no T1 USB attachment. SSH remained available afterward and USB power management returned to its prior automatic state. The hardware boot mode could not be verified from USB. The test wrote no firmware or EFI data.

The older local updater reports a recovery error. R9 defers provisioning when the internal device is absent. The installed recovery tool needs a responding T1 before it can obtain the machine’s Apple-signed firmware and factory data. Touch Bar and Touch ID on this 13-inch Mac remain unresolved. The owner subsequently ran [Apple Diagnostics](https://support.apple.com/en-us/102550) and reported “no issues found.” T1 enumeration in macOS Internet Recovery has yet to be checked.
