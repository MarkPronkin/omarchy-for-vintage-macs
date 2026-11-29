# Mac support

## Omarchy for Apple Silicon

Omarchy for Apple Silicon is an official Omacom solution, first released with Omarchy 4.5. It installs next to macOS, and you choose between the two when your Mac starts.

Got a notice about Omarchy Mac? Go to [Coming from Omarchy Mac](#coming-from-omarchy-mac).

It runs on these Macs:

| Mac | Chips |
| --- | --- |
| MacBook Air | M1, M2, M3 |
| MacBook Pro | M1, M1 Pro, M1 Max, M2, M2 Pro, M2 Max, M3, M3 Pro, M3 Max |
| MacBook Neo | A18 Pro |
| Mac mini | M1, M2, M2 Pro |
| Mac Studio | M1 Max, M1 Ultra, M2 Max, M2 Ultra |
| iMac | M1, M3 |
| Mac Pro | M2 Ultra |

M4 and newer Macs aren't supported yet. M4 support is in testing on the edge channel and comes next. The installer checks your Mac before it changes anything.

On any Apple Silicon Mac, including M4 and newer, you can run Omarchy in a virtual machine with [Try Omarchy](https://github.com/omacom/try-omarchy).

### What you need

- macOS 15 Sequoia or later, and an administrator account
- Free disk space for Omarchy. The installer suggests a size and lets you change it.
- A backup of your Mac, power, and an internet connection. The install downloads several gigabytes.

### Installing

You install from macOS. Install the Omarchy Installer with [Homebrew](https://brew.sh):

```sh
brew install omacom/mac/omarchy
```

Or download the newest Omarchy Installer from its [releases page](https://github.com/omacom/omarchy-mac-installer/releases) and open it.

The installer checks your Mac, shows you the plan, and makes room for Omarchy by shrinking the macOS partition. macOS stays on the disk and no USB drive is needed. When the first stage is done, it walks you through finishing setup in macOS Recovery: shut down, hold the power button until "Loading startup options" appears, choose Omarchy, and follow the steps.

On first boot, Omarchy asks for a password that encrypts its disk. There's no recovery key: if you forget the password, your Omarchy files can't be recovered.

To switch between Omarchy and macOS later, shut down, then hold the power button until the startup options appear and choose one.

### Coming from Omarchy Mac

Omarchy Mac is now part of Omarchy for Apple Silicon, and every Mac that ran it is supported. Your current install keeps running, and its system packages still update, but it gets no more Omarchy updates. There's no deadline and no in-place upgrade: you back up, remove the old install, install fresh, and restore. Steps 2 to 5 happen in macOS, so open this page on your phone before you restart.

1. **Back up from Omarchy, off the Mac.** Removing the old install erases it, and macOS can't read the Omarchy disk. Copy your home folder to an external drive or another computer, including SSH and GPG keys, browser profiles and unpushed work. Save your package list with `pacman -Qqe > ~/packages.txt`. Back up macOS too, since removing and installing both resize its disk.
2. **Start your Mac in macOS.** Shut down, hold the power button until the startup options appear, and choose macOS.
3. **Install the Omarchy Installer** as shown in [Installing](#installing).
4. **Remove the old install.** Open the Omarchy Installer and choose Installation > Remove Omarchy. It shows what it will delete and returns the space to macOS. If it doesn't recognize your install, it stops without changing the disk. Ask for help in [Discord](https://discord.gg/tXFUdasqhY) rather than deleting partitions by hand, which can erase macOS.
5. **Install Omarchy for Apple Silicon** with the installer.
6. **Restore your files.** Bring your settings back a piece at a time rather than copying all of `~/.config` over the new defaults, since old settings can override them.

### Good to know

- On M1 and M2 MacBooks, wake from sleep by opening the lid or pressing the power button.
- Questions or problems: ask in our [Discord](https://discord.gg/tXFUdasqhY).

The [installer's README](https://github.com/omacom/omarchy-mac-installer#readme) covers release channels, updating the installer and removing Omarchy.

## Intel Macs

In a simple test, we were able to achieve 36% performance gains on a 2019 MacBook Pro just by installing Omarchy.

 ![macbook-omarchy](images/macbook-omarchy.webp)

### Installing Omarchy on Mac

Omarchy only supports being the **only** OS installed at the moment. During the installation, the drive will be wiped and MacOS will no longer be bootable.

You can still restore it later via Internet Recovery if you'd like.

For the sake of this part, we'll assume you've already reviewed [Getting Started](02-getting-started.md) and have your USB drive ready. If you don't go ahead and do that now.

**Before erasing a 2016 or 2017 MacBook Pro with a Touch Bar**, back up the internal EFI partition to another drive. Verify that the backup contains this Mac’s nonempty `EFI/APPLE/EMBEDDEDOS/FDRData`. The whole-disk installer stages the Apple boot and calibration files in memory and restores them to the new EFI partition. An interruption between formatting and restoration can lose the in-memory copy. Touch ID needs data from this particular Mac.

If an earlier install erased those files, connect the charger and open **Update → Omarchy** after installing. When the update finds a single built-in T1 and an empty firmware directory on the internal EFI partition, it offers to recover this Mac’s firmware from Apple. The recovery tool checks its prerequisites and asks again before writing the EFI partition. Keep the lid open and the network connected. Once the bridge starts, use **Setup → Security → Fingerprint** to enroll your own finger. If the update reports that the T1 is absent from USB, shut down, reset the SMC using Apple’s instructions for a notebook without a T2 chip, then start up and run the update again. If the controller still does not appear, the recovery tool cannot reach it. [Apple’s SMC reset instructions](https://support.apple.com/en-us/102605) [Recovery tool and tested models](https://github.com/niconistal/t1-revive)


#### Disable Secure Boot

It is necessary to disable Apple's Secure Boot in order to boot the bootable USB, as well as the OS. To disable it, perform the following:

1. Turn off your Mac
2. Turn it on and _immediately_ press and hold Command-R until you see the loading screen appear
3. Select your user and enter your password if prompted
4. Once in the recovery screen, choose **Utilities > Startup Security Utility** from the menubar
5. Enter your password when prompted to authenticate
6. Choose "No Security" from the Secure Boot options
7. Choose "Allow booting from external or removable media" from the External Boot options

#### Start the Installation

1. Insert the USB drive
2. Restart your Mac and _immediately_ press and hold Option until you see a screen of boot devices
3. Select the orange EFI Boot device
4. Proceed with the [install as normal](02-getting-started.md)

The installer detects Mac hardware and applies the needed fixes automatically: Broadcom Wi-Fi drivers and firmware, the FaceTime HD camera driver on machines with a Broadcom 1570 (its firmware is downloaded from Apple once the Mac is online, since the installer works offline), the SPI keyboard driver on the MacBook models that need it, and an NVMe suspend fix for those same models.

#### 15-inch MacBook Pro (2011)

On `MacBookPro8,2`, setup installs the legacy Intel VA-API driver and configures mpv to decode supported video through VA-API with OpenGL. H.264, MPEG-2 and VC-1 can use the HD 3000 decoder; newer formats such as VP9, HEVC and AV1 use the CPU. Existing mpv preferences are preserved.

The standard power menu offers three working profiles through Omarchy's power-profile daemon. Power Saver disables turbo and caps the CPU at 1.8 GHz; Balanced allows normal scaling and turbo; Performance raises the minimum frequency to 1.2 GHz while keeping on-demand scaling. This support applies when the CPU uses passive Intel P-State without an energy-performance preference.

For machines whose failed AMD GPU has already been disabled in firmware, setup installs a direct LP8545 backlight driver. Brightness then works through the usual keys and slider. Setup leaves the GPU configuration alone and skips this driver when an AMD display controller is still present.

The BCM4331 Wi-Fi card uses the existing Broadcom `wl` setup. An experimental open-source driver was tested but caused recurring Bluetooth audio cuts, so it is not enabled by default.

If you have a local Apple display-override archive with a matching panel characterization, you can preview and apply it:

```bash
omarchy setup apple-display-profile --archive ~/Downloads/overrides.zip --dry-run
omarchy setup apple-display-profile --archive ~/Downloads/overrides.zip
```

The archive must contain `display/DisplayProductID-<product ID>` beneath a directory, with identifiers matching the connected internal panel's EDID. The command generates a profile from its primaries and response curves, backs up changed files, and restores them if Hyprland rejects the configuration. It preserves the active display layout and honors `XDG_DATA_HOME`. Applying or removing a profile requires `XDG_CONFIG_HOME` to point to `~/.config`, where Omarchy loads monitor rules; a different location is rejected before writing files. Standalone generation works with any config path. This is a reconstruction of the panel characterization, not a measured calibration of your aged display. Apple archives and profiles are not bundled or downloaded automatically.

Use `omarchy setup apple-display-profile --remove` to remove the managed monitor rule, or `--archive PATH --generate-only PATH.icc` to generate a standalone profile without a Hyprland session. Removing the rule retains the profile and backups.

#### 12-inch Retina MacBook (2016)

The vintage-Macs installer sets up the internal speakers, headphone jack, microphone, FaceTime HD camera, and the color profile for the matching built-in panel. Open **Camera** after the Mac has connected to the internet for its Apple camera firmware. Deep suspend and speaker playback after wake have been verified on this model. Hibernation remains unresolved. [MacBook9,1 installation and hardware checks](../docs/macbook91.md)

### Known Limitations

Members of the community are constantly working on solutions to these challenges so if these are problematic for you, join #omarchy-on-other in our [Discord](https://discord.gg/tXFUdasqhY) and see if there's any up-to-date methods for resolving these.

#### FaceTime HD Camera

The camera driver hangs the machine if it is loaded when the Mac hibernates, so it is unloaded first. It cannot be unloaded while an app has the camera open, so hibernation is cancelled with a notification naming the app: close it and hibernate again. That includes hibernating automatically on a critical battery, and suspend-then-hibernate, which is refused before it suspends. Ordinary suspend is refused by the driver itself while the camera is open, without a notification.

The camera's firmware is downloaded from Apple, so the camera works only once the Mac has been online. The download starts at boot and is retried every 15 minutes while the network is the problem; if Apple's file has changed, it stops and waits for an Omarchy update. If the camera does not appear, `journalctl -u facetimehd-firmware-fetcher` says why, `sudo systemctl restart facetimehd-firmware-fetcher` tries again, and a reboot loads the driver if the download finished but the camera still is not there.

#### Touch Bar and Touch ID on T1 Macs

The 13-inch **four-port** and 15-inch MacBook Pro models from 2016 and 2017 have T1. Their identifiers are `MacBookPro13,2`, `MacBookPro13,3`, `MacBookPro14,2` and `MacBookPro14,3`.

1. Run **Update → Omarchy** with a network connection. Omarchy installs T1Bridge and selects OmarchyBar (`omatouchbar`) for a new user configuration. An existing renderer or settings file takes precedence.
2. Restart when the update asks. Run **Update → Omarchy** again to import this Mac’s calibration and finish Touch ID setup. Later updates keep the imported record. The Touch Bar can work while Touch ID is waiting for the record.
3. Open **Setup → Touch Bar** to choose the function row or the Omarchy bar. The normal desktop bar starts enabled. Use **Setup → Security → Fingerprint** to enroll your finger and choose authentication settings.

If the update reports missing Apple data, attach the original EFI volume and run the update again. For a saved EFI directory, run `sudo t1bridge machine-data import --from /absolute/path/to/efi-backup`, then update. Run `t1bridge status` to check the bridge. If no same-Mac backup survives, a macOS restore through its first complete boot can regenerate the data. Back up your Linux installation before restoring macOS. A bridge already in recovery requires an attended recovery session. [T1Bridge recovery guide](https://github.com/standardagents/t1bridge/blob/v0.1.12/docs/linux-recovery.md)

An administrator-managed legacy iBridge rule can select a conflicting USB configuration. If the updater names a file, review its changes, back it up, retire the conflicting directives and update again. Omarchy parks recognized, unmodified legacy files alongside their originals with the suffix `.before-t1bridge`. With custom network naming or firewall policies, Touch ID’s xART service needs inbound TCP port 61500 from the bridgeOS link-local peer on the private T1 interface. [T1Bridge Linux integration](https://github.com/standardagents/t1bridge)

#### Trackpad, speakers and display

On a MacBook9,1 or MacBookPro14,3 with a supported Apple SPI trackpad, **Setup → Trackpad Haptics** appears when the driver exposes the actuator to your login. Use it to adjust physical click strength and desktop feedback. Restart after the first driver install so early keyboard input and group access use the new configuration. The haptic driver currently covers Linux 7.2.15 and 7.3.6.

The 2016 four-port 13-inch MacBook Pro (`MacBookPro13,2`) plays directly through its built-in speakers using Analog Stereo. On the 2017 15-inch MacBook Pro with the matching Cirrus CS8409 codec, Omarchy supplies the four-channel speaker tuning and uses the normal wired-headphone route when a plug is connected. Use `omarchy audio tuning on`, `off` or `status` on the 15-inch model. The bundled codec driver covers Linux 7.2.15. The built-in Apple display with EDID `0610:a030` uses its reported primaries. An explicit monitor color mode or ICC profile takes precedence.

On MacBookPro13,2 and MacBookPro14,3, the installer keeps matching Alpine Ridge USB 3 controllers awake for hotplug. The 13-inch board also gets the BCM43602 radio front-end fix when the wireless card reports Apple subsystem 106b:0157 and the installed kernel is Omarchy 7.2.15-4. The additional sleep drivers depend on a verified kernel, firmware and Intel graphics configuration. See the [hardware support and test matrix](../docs/intel-mac-hardware.md) for those limits.

#### Devices with T2 Chip

The Apple T2 Security Chip was introduced in 2017. The T2 chip was discontinued with the transition to Apple silicon (M-series chips) starting in 2020.

- iMac Pro (2017) – Model: A1862
- MacBook Pro 13-inch (2018, four Thunderbolt 3 ports) – Model: A1989
- MacBook Pro 15-inch (2018) – Model: A1990
- MacBook Air (Retina, 13-inch, 2018) – Model: A1932
- Mac mini (2018) – Model: A1998
- MacBook Pro 13-inch (2019, two Thunderbolt 3 ports) – Model: A2159
- MacBook Pro 13-inch (2019, four Thunderbolt 3 ports) – Model: A2178
- MacBook Pro 15-inch (2019) – Model: A1990
- iMac (Retina 5K, 27-inch, 2020) – Model: A2115 (iMac20,1 and iMac20,2)
- MacBook Pro 13-inch (2020, two Thunderbolt 3 ports) – Model: A2265
- MacBook Pro 15-inch (2020) – Model: A1990

On these models, the installer automatically sets up the patched `linux-t2` kernel, the T2 audio configuration, Apple's Broadcom Wi-Fi/Bluetooth firmware, and fan control via `t2fanrd`. The Touch Bar runs on the kernel's built-in Boot Camp-style support.

#### iMac Retina 5K (2017)

The 2017 27-inch iMac has no T2 chip, so the installer sets it up like the other Intel Macs.

- iMac (Retina 5K, 27-inch, 2017) – Model: A1419

#### Known Issues

- The display doesn't run at its native 5120×2880: the panel is two tiles, and the stock driver lights only one
- Sound is not functioning
- The brightness control has no effect
- Sleep hangs the machine; only a power cycle recovers it

A community patcher for this model fixes the display, sound and brightness: [omarchy-imac18-3](https://github.com/ahmadtv/omarchy-imac18-3).
