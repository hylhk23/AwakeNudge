# Awake Nudge

**Keeps your Windows PC awake while you read, present or wait. Installs nothing.**

<p>
  <a href="https://github.com/hylhk23/AwakeNudge/releases/latest"><img src="https://img.shields.io/github/v/release/hylhk23/AwakeNudge?style=flat-square&label=version" alt="Latest version"></a>
  <img src="https://img.shields.io/badge/Windows%2010%20%7C%2011-64--bit-0078D4?style=flat-square" alt="Windows 10 and 11, 64-bit">
  <a href="#licence"><img src="https://img.shields.io/badge/price-free-1a7f37?style=flat-square" alt="Free"></a>
  <a href="https://buymeacoffee.com/flyingturtle"><img src="https://img.shields.io/badge/Buy%20me%20a%20coffee-FFDD00?style=flat-square&logo=buy-me-a-coffee&logoColor=black" alt="Buy me a coffee"></a>
</p>

A small Windows tool that stops the screen from turning off, locking or going to sleep while you need it on: it gives the computer a small "nudge" at random times, a key press or a short mouse movement, about once a minute. It also asks Windows not to go to sleep, so the computer stays awake even when Windows blocks the nudges. Portable: unzip and run, no installation and no admin rights.

**[Download the latest version](https://github.com/hylhk23/AwakeNudge/releases/latest)** · Windows 10 or 11, 64-bit · free

<p align="center">
  <img src="docs/images/main-window.png" alt="Awake Nudge running: Action set to Press a key with the Test once button, Page Up and Page Down ticked, timing 60 seconds plus or minus 30 percent, Status showing Running with the next nudge in 28 seconds, and the Activity list of nudges" width="720">
  <br><sub>Picture: version 0.1.1. Version 0.1.2 adds "Keep the screen on" under Options and "Sleep request" under Status.</sub>
</p>

## What it does

Many PCs turn off the screen or lock after a few minutes without keyboard or mouse input: in the middle of a long document, a presentation you are following, or a download you are waiting for. Awake Nudge presses a key or moves the mouse a few pixels at random times, about once a minute by default. Windows counts each nudge that gets through as input, so the screen stays on and the computer stays unlocked. While you are using the computer yourself, it does nothing.

| | |
| --- | --- |
| **Key or mouse** | Press a key (Page Up, Page Down, F15 or Shift, one chosen at random from those you tick) or move the pointer a few pixels and back |
| **Random timing** | A wait of 60 seconds on average, each one varying by up to ±30 %; both are settings |
| **Stays awake when nudges are blocked** | Awake Nudge asks Windows not to go to sleep while it runs, and Status shows whether Windows accepted |
| **Stays out of your way** | By default no nudge while you use the keyboard or mouse, and never a key press while you hold Shift, Ctrl, Alt or the Windows key |
| **Pauses when you lock** | Lock the computer with Windows+L when you leave it, and Awake Nudge pauses until you sign in again |
| **See its state at a glance** | A small badge on the taskbar button, and the window title, show whether it is running, paused or blocked |
| **Check before you rely on it** | **Test once** sends one nudge and shows whether Windows accepted it |
| **Command line** | `run-cli.bat` runs straight away with the settings you last saved in the window |
| **Portable and private** | Unzip and run `run.bat`. No installer, no admin rights, no internet connection, no data collected |

> **Free, with no ads, no account and no subscription.** If Awake Nudge saves you from signing in again ten times a day, consider buying me a coffee.
>
> <a href="https://buymeacoffee.com/flyingturtle"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy me a coffee" height="45"></a>

---

## Why it suits the office

### No installation, no admin rights
It is a portable application. Copy the folder to any location you can write to (your Documents, a D: drive, a USB stick) and double-click `run.bat`. Nothing is installed and **no administrator rights are needed**. Settings are saved in a `data` folder inside the program folder. To remove it, delete the folder.

### Unlikely to trigger antivirus false alarms
Python programs packed into an `.exe` with tools such as PyInstaller are sometimes flagged by antivirus engines. Awake Nudge avoids that packing:
- the package contains only **two `.exe` files**: `python.exe` and `pythonw.exe`, the official Python 3.13 interpreter from python.org, **digitally signed by the Python Software Foundation**;
- everything else is plain Python source code (`.py`), which you can read, and library files (`.pyd`, `.dll`) from python.org;
- it uses only Python's standard library: no third-party Python packages;
- `verify-files.bat` checks every file against the SHA-256 list that comes with the package.

### Private
Awake Nudge makes no network connections: no account, no advertising, no analytics. It never reads what you type. It asks Windows only when the keyboard or mouse was last used, whether a key or mouse button is held down, whether the computer is locked and, for the mouse action, where the pointer and the screens are.

### Choose the nudge that suits your work
- **Page Up and Page Down** (ticked by default) move the page in the window in front, for example the selected cell in Excel or the slide in a running PowerPoint show. Untick them if that matters to you.
- **F15** is a function key that most keyboards do not have, so most programs ignore it.
- **Shift** does nothing on its own in most programs.
- **Move the mouse** sends no key at all: the pointer moves up to 10 pixels (a setting, up to 100) in a random direction and, by default, straight back. If you move the mouse yourself during a nudge, Awake Nudge stops and leaves the pointer to you.

### Other useful features
- **Stop after** a number of minutes, for example at the end of a meeting.
- **Also ask Windows not to sleep** (on by default): keeps the computer itself awake (not the screen) even when nudges are blocked or the computer is locked, for downloads or long jobs. If you turn it off, Awake Nudge still asks after two blocked nudges in a row, until a nudge gets through again. It uses more battery on a laptop.
- **Keep the screen on** (off by default): asks Windows to keep the screen on too, for example for a dashboard. The screen may still turn off while the computer is locked.
- **Start when the window opens**, if you open Awake Nudge only when you want it to run.
- The **Activity** list shows the last 50 nudges and skipped waits with their times, and **Status** counts nudges that were sent, skipped and blocked.
- Full keyboard control (F5 Start/Stop, F6 Test once, F1 Help), and number boxes change with the mouse wheel only after you click them, so scrolling never changes a setting by accident.

> Keeping a computer unlocked while you are away lets anyone at your desk use it. Lock it with Windows+L when you leave, and check your organisation's IT policy before you use Awake Nudge on a work computer.

---

## Install

You need Windows 10 or 11 (64-bit). The download is a zip file of about 9.5 MB (26 MB once extracted).

### Option 1: manual download

1. Open the **[latest release](https://github.com/hylhk23/AwakeNudge/releases/latest)** and click **`AwakeNudge-portable-win64.zip`** under *Assets*.
2. In File Explorer, right-click the downloaded zip, choose **Properties**, tick **Unblock** at the bottom (if shown) and click **OK**. This stops Windows from showing security warnings for files that came from the internet.
3. Right-click the zip and choose **Extract All...**, pick a folder you can write to (for example `C:\Users\<you>\Apps`) and click **Extract**. Inside it you get a folder named `AwakeNudge`. (Windows may add a folder named after the zip around it; that is fine.)
4. Open the `AwakeNudge` folder and double-click **`run.bat`**.
5. Optional: double-click **`create-shortcut.bat`** to add Awake Nudge to your Desktop and Start menu. Run it again if you move the folder.

### Option 2: command line

Open **Command Prompt** or **PowerShell** and run these lines. They use `curl` and `tar`, which are built into Windows 10 (version 1803 and later) and Windows 11, and save the program to `C:\Users\<you>\AwakeNudge`.

```bat
cd %USERPROFILE%
curl.exe -L -o AwakeNudge-portable-win64.zip https://github.com/hylhk23/AwakeNudge/releases/latest/download/AwakeNudge-portable-win64.zip
tar -xf AwakeNudge-portable-win64.zip
AwakeNudge\run.bat
```

In PowerShell, replace the first line with `cd $env:USERPROFILE` and the last line with `.\AwakeNudge\run.bat`.

To add the Desktop and Start-menu shortcuts from the command line: `AwakeNudge\create-shortcut.bat`

**Check the download (optional).** Compare the SHA-256 value with the one listed on the release page:

```bat
certutil -hashfile AwakeNudge-portable-win64.zip SHA256
```

### Update to a new version
Close Awake Nudge (and `run-cli.bat` if it is running), download the new zip in the same way, and extract it over the old `AwakeNudge` folder, choosing **Replace** for the files that already exist. Your settings in `AwakeNudge\data` are kept. If you extract it to a new folder instead, copy the `data` folder into it.

### Remove
Close Awake Nudge, run `create-shortcut.bat /remove` if you created shortcuts, then delete the `AwakeNudge` folder. If the program folder could not be written to, settings were saved in `%LOCALAPPDATA%\AwakeNudge` instead; delete that folder too.

---

## Quick start

1. Start Awake Nudge with `run.bat` (or the shortcut).
2. Under **Action**, choose **Press a key** or **Move the mouse**. For keys, tick the ones you want under **Keys to press**.
3. Check **Timing**. The longest wait (interval plus the variation; 78 seconds with the defaults) must be shorter than the time after which your PC turns off the screen or locks.
4. Optional: press **Test once** (F6). **Nudged** under Status goes up if Windows accepted the nudge.
5. Press **Start** (F5). The taskbar button shows a small badge, and the window title ends with *– Running*. You can minimise the window.
6. Press **Stop** (F5) when you no longer need it.

**From the command line.** `run-cli.bat` starts at once with the settings last saved in the window, shows each nudge, and stops with Ctrl+C. Options change one run; add `--save` to keep them:

```bat
AwakeNudge\run-cli.bat --action mouse --distance 20
AwakeNudge\run-cli.bat --keys f15 --interval 120 --stop-after 60
AwakeNudge\run-cli.bat --show
AwakeNudge\run-cli.bat --help
```

Full help: press **F1** in the app.

---

## Troubleshooting

| Problem | What to do |
| --- | --- |
| "Windows protected your PC" or a security warning when running `run.bat` | This is Microsoft Defender SmartScreen, the Windows check on files downloaded from the internet. Unblock the zip (Option 1, step 2) and extract it again. |
| "Some program files are missing", or `run.bat` does nothing | Your antivirus or an unfinished extraction removed a file, or you downloaded *Code > Download ZIP* (the source code only, without Python). Download the **portable** zip from Releases, unblock it and extract it again, then run `verify-files.bat`. |
| The screen still turns off or locks | Make the interval or the variation smaller, so that the longest wait is shorter than the screen and sleep times under Windows **Settings > System > Power** (called *Power & battery* or *Power & sleep* on some PCs). If it still locks, your organisation may set the lock by policy; ask your IT team. |
| **Blocked** goes up and the taskbar badge shows a warning triangle | Read the reason under **Activity**. "It had no effect" usually means that the window in front (or under the pointer) runs as administrator, and Windows does not let ordinary programs send input to it: bring another window to the front. The computer still does not go to sleep, but the screen can turn off or lock. |
| The computer still goes to sleep | Check that **Sleep request** under Status says *on*. If you used version 0.1.1 or earlier, tick **Also ask Windows not to sleep**: your old choice was kept. Awake Nudge cannot stop sleep that a person starts with the power button, the lid or the Start menu, and some laptops on battery go to sleep in spite of the request. To be sure, set Sleep to *Never* under Windows **Settings > System > Power**. |
| "Awake Nudge is already running" | Another Awake Nudge window, or `run-cli.bat`, is open. Use that one, or close it first. |
| No badge on the taskbar button | Windows does not show badges when the taskbar uses small buttons. The window title still shows the state. |
| An error message, or the window does not open | Double-click `Start Awake Nudge (show messages).bat` to see the messages. If Awake Nudge stopped with an error, it wrote the details to `data\crash.txt`. |
| Your organisation blocks programs in your user folders | Some IT policies only allow programs in approved locations. Ask your IT team. |

---

## For developers

The repository holds the Python source code. The portable zip on the Releases page adds the Python runtime in a `python` folder.

```bat
git clone https://github.com/hylhk23/AwakeNudge.git
cd AwakeNudge
py -3.13 app\main_gui.py
```

This needs Python 3.13 (64-bit) from python.org, with Tcl/Tk (ticked by default in the installer); there is nothing else to install. Tests, project layout and how the portable zip is built: [`docs/DEVELOPER.md`](docs/DEVELOPER.md).

---

## Support the project

Awake Nudge is built and maintained by one developer in spare time. It stays free: no ads, no account, no data collection. If it saves you time, a coffee is a simple way to say thanks and helps pay for the time that goes into new features and fixes.

<p align="center">
  <a href="https://buymeacoffee.com/flyingturtle"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy me a coffee at buymeacoffee.com/flyingturtle" height="60"></a>
  <br>
  <a href="https://buymeacoffee.com/flyingturtle">buymeacoffee.com/flyingturtle</a>
</p>

**Other ways to help, at no cost:**
- Click **Star** at the top of this page, so other people can find the app.
- Share it with colleagues whose screen locks while they read.
- Report a problem or suggest a feature under **Issues**, or write to winapp@office.4u.hk.

## Licence

Copyright © 2026 Neo Time Consulting. All rights reserved.

Awake Nudge is freeware: anyone may download and use it free of charge, at home or at work, and share the unmodified release zip from this page. You may not sell it or distribute modified copies. It is provided "as is", without warranty. Awake Nudge is not affiliated with or endorsed by Microsoft.

Full terms: [LICENSE](LICENSE). The Python runtime and Tcl/Tk bundled in the release zip keep their own licences; see [THIRD-PARTY-NOTICES.txt](THIRD-PARTY-NOTICES.txt).
