
    _______          _              __   _____   _____
	|  ____|        (_)            /_ | /  _  \ /  _  \
	| |__ _   _ ___  _  ___  _ __   | | \ (_) / | | | |
	|  __| | | / __|| |/ _ \| '_ \  | | /  _  \ | | | |
	| |  | |_| \__ \| | (_) | | | | | ||  (_)  || |_| |
	|_|   \__,_|__ /|_|\___/|_| |_| |_| \_____/ \_____/

						 Turn Fusion 180° toward Linux.


Fusion180 is an unofficial, community-driven guide and script set for running **Autodesk Fusion** natively on Linux, using **GE-Proton** directly.

![Screenshot](assets/Screenshot_20261212_170541.png)

## Why Fusion180?

Running Fusion on Linux through Wine/Proton has a few well-known pain points.
Fusion180 addresses them directly:

- **No one-frame mouse lag** — The canvas cursor lag that makes vertex
  selection painful in other setups is fixed by the bundled
  Fusion180RefreshForcer add-in, combined with the recommended graphics
  settings.
- **No grey overlay** — A small watcher detects the full-screen grey
  dialog that can cover the Fusion window under Wine and removes it
  automatically.
- **No Steam required** — GE-Proton is downloaded and managed directly
  (sha512-verified), with automatic updates that keep the newest three
  generations and never delete a pinned one.
- **Pre-flight checks** — The installer verifies your GPU driver and
  Vulkan setup before installing, and `diagnose.sh` collects your
  environment info into one report file for issue reports.
- **Desktop integration** — Application-menu entry, `adsk://` /
  `adskidmgr://` URI handlers for browser sign-in, and an icon, all set up automatically.
- **Management GUI** — Fusion180 Toolbox sits in your application menu: check for updates, run diagnostics, and install plugins without a terminal.

---

## Prerequisites

### Tested Environment

| Component        | Requirement |
|-------------------|---------------------------------------|
| Distro            | Arch(CachyOS, EndeavourOS), Fedora, Debian, Ubuntu |
| Desktop           | KDE Plasma 6 |
| Display server    | Wayland |
| Compatibility tool | GE-Proton 11-1 ~ 11-19 |

### Hardware Tested On

| Component | Model                         |
|-----------|--------------------------------|
| CPU       | Intel i7-12700H , Intel i5-6500T |
| GPU       | NVIDIA RTX 4050 , Intel Iris Xe , Intel HD Graphics 530 |

---

## Installation

**1. GPU drivers**

| GPU    | What you need |
|--------|---------------|
| NVIDIA | The proprietary NVIDIA driver  |
| AMD    | Mesa RADV on the `amdgpu` kernel driver. |
| Intel  | Mesa ANV (`mesa-vulkan-drivers` / `vulkan-intel`) |

The installer checks your GPU and Vulkan setup and tells you which side is missing if something is wrong.

**2. Get the Fusion180 scripts**

```bash
git clone https://github.com/Kotya31415/Fusion180.git
cd Fusion180
```

**3. Run the installer script**

```bash
./installer.sh
```

**4. Launch Fusion**

```bash
~/launch-fusion.sh
```
**5. Set Graphics Driver**

Configure the graphics driver as shown in the photo below.
![Screenshot](assets/Screenshot_20261212_164311.png)
![Sreenshot](assets/Screenshot_20261212_164334.png)

---

## Fusion180 Toolbox

![Screenshot](assets/Screenshot_20261219_171808.png)

After installation, **Fusion180 Toolbox** appears in your application menu. It is a small management window for the things you would otherwise do in a terminal:

- **Updates** — check for and apply Fusion180 script updates
- **GE-Proton** — see installed versions and pin a specific one
- **Diagnose** — run `diagnose.sh` and open the report folder, ready to attach to an issue
- **Tools** — terminate a frozen Fusion, install a plugin (`.exe` / `.msi`), or open winecfg

> **Note:** After changing settings in winecfg, terminate Fusion once with the Toolbox's **Terminate Fusion** button, then launch fusion again. The change does not apply to a Fusion that is already running.

You can also run it directly:

```bash
python3 toolbox.py
```

---

## Uninstallation

```bash
# Fusion180 prefix created by the installer
rm -rf ~/.fusion180
# Launcher and Window-fix program
rm -f ~/launch-fusion.sh ~/fusion-window-fix.py

# Application-menu entry, URI handlers and icon
rm -f ~/.local/share/applications/fusion180.desktop \
      ~/.local/share/applications/adsk-fusion360.desktop \
      ~/.local/share/applications/adskidmgr.desktop \
      ~/.local/share/applications/adskidmgr-handler.sh \ 
      ~/.local/share/applications/fusion180-toolbox.desktop \
      ~/.local/share/icons/hicolor/256x256/apps/fusion180.png \
      ~/.local/share/icons/hicolor/256x256/apps/fusion180-toolbox.png 
      
update-desktop-database ~/.local/share/applications 2>/dev/null

# On KDE Plasma, if the entries still show in the application menu, rebuild the menu cache:
# kbuildsycoca6
```

This removes the directory at `~/.fusion180`. 




## Known Issues

| # | Symptom | Status / Workaround |
|---|----------|----------------------|
| 1 | A login screen appears during Fusion installation. | This is expected — **do not log in here.** Continue the install normally. |
| 2 | After signing in through the browser, Fusion shows a login error on its interface. | This is normal. Click **OK** to continue; you should be signed in correctly afterward. |
| 3 | Sign-in window black or frozen on newer AMD/Intel GPUs | On some newer GPUs (reported on AMD RX 9070 XT /RADV and Intel Arc) the WebView2 sign-in window renders black or freezes. The install itself is fine; use the [Manual sign-in](manual-sign-in.md) workaround to sign in. Normal launches while signed in are unaffected.

**If you run into something not listed here, please open an issue with your distro, kernel version, and full console output.**

---

## Disclaimer

> This project makes partial use of generative AI.\
> This project is an unofficial community guide and is not affiliated with or endorsed by Autodesk.\
> Fusion is proprietary software and must be downloaded from Autodesk's official website.
