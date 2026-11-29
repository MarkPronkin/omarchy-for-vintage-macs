# Omarchy for Vintage Macs

Omarchy for Vintage Macs is a community fork that expands Omarchy’s support for older Mac hardware. It’s primarily for developers and beta testers who want to try new features on their own Macs and help verify fixes before they land in upstream Omarchy.

David Heinemeier Hansson (DHH) created Omarchy, and the upstream contributors maintain it. MarkPronkin maintains this fork. [Upstream Omarchy](https://github.com/omacom/omarchy) · [Omarchy website](https://omarchy.org)

## Testing on a vintage Mac

The `vintage-macs` branch includes experimental support for the 15-inch 2011 MacBook Pro (`MacBookPro8,2`). It adds Intel HD 3000 video decoding and a tool for importing a display color profile. The backlight workaround targets machines whose discrete AMD GPU is already disabled and requires the companion backlight package. [Model-specific notes](docs/macbookpro-2011.md) · [Companion package changes](https://github.com/omacom/omarchy-pkgs/pull/2574)

The 12-inch Retina MacBook (2016, `MacBook9,1`) has automatic CS4208 speaker tuning, headphone and microphone routing, FaceTime HD, and an ICC profile for the matching internal panel. Its deep-sleep setup handles the Apple S3X SSD and restores the speaker codec on wake. [MacBook9,1 installation and verification](docs/macbook91.md)

The fork also carries T1 Touch Bar, Apple SPI haptics, and model-specific speaker and sleep support. The package and ISO branches contain the corresponding build sources. [Intel Mac support and test coverage](docs/intel-mac-hardware.md) · [Package recipes](https://github.com/MarkPronkin/omarchy-for-vintage-macs/tree/vintage-macs-packages/pkgbuilds) · [ISO installer](https://github.com/MarkPronkin/omarchy-for-vintage-macs/tree/vintage-macs-iso)

When reporting a result, include your Mac’s model identifier, the commit you tested, what you tried, and what happened. For the 2011 MacBook Pro, clean-install, reboot, and suspend/resume results are especially helpful. [Upstream review of the 2011 MacBook Pro changes](https://github.com/omacom/omarchy/pull/18571)

## The Omarchy Manual

The manual lives in [`manual/`](manual/), which is its authoritative source.

- [Welcome to Omarchy!](manual/01-welcome-to-omarchy.md)

**The Basics**

- [Getting Started](manual/02-getting-started.md)
- [Coming From Mac or Windows](manual/03-coming-from-mac-or-windows.md)
- [Navigation](manual/04-navigation.md)
- [The top bar](manual/05-the-top-bar.md)
- [Themes](manual/06-themes.md)
- [Hotkeys](manual/07-hotkeys.md)
- [Unified Clipboard & History](manual/08-unified-clipboard-history.md)
- [Reminders](manual/09-reminders.md)
- [Notices](manual/10-notices.md)
- [Text Extraction & Dictation](manual/11-text-extraction-dictation.md)
- [Screenshots & Recording](manual/12-screenshots-recording.md)
- [Toggles, idle & screensaver](manual/13-toggles-idle-screensaver.md)
- [Omarchy CLI](manual/14-omarchy-cli.md)

**The Applications**

- [Terminal](manual/15-terminal.md)
- [Neovim](manual/16-neovim.md)
- [AI](manual/17-ai.md)
- [Development Tools](manual/18-development-tools.md)
- [Shell Tools](manual/19-shell-tools.md)
- [Shell Functions](manual/20-shell-functions.md)
- [TUIs](manual/21-tuis.md)
- [GUIs](manual/22-guis.md)
- [Browsers](manual/23-browsers.md)
- [Commercial apps/services](manual/24-commercial-apps-services.md)
- [Web Apps](manual/25-web-apps.md)
- [Gaming](manual/26-gaming.md)
- [Filling out PDFs](manual/27-filling-out-pdfs.md)
- [Windows VM](manual/28-windows-vm.md)
- [Other Packages](manual/29-other-packages.md)

**Configuration**

- [Updates](manual/30-updates.md)
- [Dotfiles](manual/31-dotfiles.md)
- [Shell plugins](manual/32-shell-plugins.md)
- [Monitors](manual/33-monitors.md)
- [Keyboard, Mouse, Trackpad](manual/34-keyboard-mouse-trackpad.md)
- [Networking](manual/35-networking.md)
- [System sleep](manual/36-system-sleep.md)
- [Hardware authentication](manual/37-hardware-authentication.md)
- [Fonts](manual/38-fonts.md)
- [Backgrounds](manual/39-backgrounds.md)
- [Prompt](manual/40-prompt.md)
- [Branding](manual/41-branding.md)
- [Common tweaks](manual/42-common-tweaks.md)
- [Making your own theme](manual/43-making-your-own-theme.md)

**The Rest**

- [Mac support](manual/44-mac-support.md)
- [Troubleshooting](manual/45-troubleshooting.md)
- [FAQ](manual/46-faq.md)
- [System snapshots](manual/47-system-snapshots.md)
- [Security](manual/48-security.md)
- [Omarchy on...](manual/49-omarchy-on.md)
- [Dual Boot Install](manual/50-dual-boot-install.md)
- [Unattended Installs](manual/51-unattended-installs.md)

## License

Omarchy is released under the [MIT License](LICENSE).
