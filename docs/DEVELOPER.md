# Awake Nudge: developer notes

End-user download and installation: see the main [README](../README.md). User help is built into the app (**F1**, text in `app/awakenudge/gui/helptext.py`).

## About the code

Awake Nudge is a small Windows 10/11 (64-bit) tool written in Python 3.13 with Tkinter. It keeps the computer awake by sending a key press or a short mouse movement at random times. It uses only the Python standard library; Windows is reached through `ctypes`.

---

## 1. Run it from source

```bat
git clone https://github.com/hylhk23/AwakeNudge.git
cd AwakeNudge
py -3.13 app\main_gui.py
py -3.13 app\main_cli.py --help
```

You need Python 3.13 (64-bit) from <https://www.python.org/downloads/windows/> with **Tcl/Tk and IDLE** ticked (the default). There are no packages to install. Settings are written to a `data` folder beside `app` (see [Settings file](#5-settings-file)).

The portable zip on the Releases page contains the same `app` folder plus a `python` folder with the runtime; its `run.bat` starts `python\pythonw.exe app\main_gui.py`.

## 2. Project layout

| Path | What it is |
| --- | --- |
| `app/main_gui.py` | Starts the window. Under `pythonw.exe` it sends stdout/stderr to nowhere and writes `data\crash.txt` on an unexpected error. |
| `app/main_cli.py` | Command line (`run-cli.bat` in the package). |
| `app/make_shortcut.py`, `app/verify_files.py` | Used by `create-shortcut.bat` and `verify-files.bat` in the package. |
| `app/awakenudge/engine/` | The logic, with no UI, threads, files, clock or Windows calls: settings and their ranges (`settings.py`), timing (`schedule.py`), keys (`keys.py`), mouse paths (`mousemove.py`), the run state machine (`runner.py`), texts (`texts.py`) and the state shown outside the window (`status.py`). |
| `app/awakenudge/service.py` | The worker thread. It owns every call that sends input or asks Windows to stay awake; the window and the command line talk to it only through commands and snapshots. |
| `app/awakenudge/platform/` | `win32.py`: the Windows calls (SendInput, GetLastInputInfo, session lock state, SetThreadExecutionState, the taskbar badge, the console title, single instance). `com.py`: minimal COM helpers. `fake.py`: a scripted platform and clock for the tests. |
| `app/awakenudge/gui/` | The Tkinter window (`app.py`), dialogs (`windows.py`), widgets and colours (`widgets.py`), click-to-change number boxes (`fieldguard.py`), keeping windows on a connected screen (`screens.py`) and the Help text (`helptext.py`). |
| `app/awakenudge/store.py` | Data folder and the settings file. |
| `app/awakenudge/shortcut.py` | Desktop and Start-menu shortcuts through Windows' IShellLinkW, so folders with non-English names work. |
| `app/awakenudge/version.py` | Version, name, website and feedback address, in one place. |
| `tests/` | The test suite (`unittest`). |
| `build/` | Builds and checks the portable zip, draws the icons; `build/package/` holds the README and licence that go into the zip. |
| `tools/` | `gui_preview.py` and `screenshot.py`: open a demo window with fake input and save a picture of it. `windows_check.py`: calls each Windows function the app uses on a real PC and writes a report (it presses F15 only into its own test window, and moves the pointer once by up to 10 pixels and back). |

## 3. How it works

- **Timing.** Each wait is the interval plus or minus a random part of it (`schedule.next_wait`), so with 60 s and 30 % every wait is between 42 and 78 s.
- **Only when away.** Before each nudge the service asks Windows how long ago the last keyboard or mouse input was (`GetLastInputInfo`). If you used the computer during the wait, the nudge is skipped and the next wait starts from your last input. No key is pressed while Shift, Ctrl, Alt or a Windows key is held, and no nudge happens while a mouse button is held.
- **Keys** are sent with `SendInput` (Page Up and Page Down as extended keys). **Mouse moves** go in six small steps to a point up to the set distance away, kept 2 px inside the screen the pointer is on, and back by the same path. If the pointer moves by more than 2 px between steps (you moved the mouse), the move stops.
- **Blocked input.** Windows does not let a program send input to a window running at a higher integrity level, for example one running as administrator ([SendInput](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-sendinput)). The service checks afterwards whether the idle timer was reset; if not, it counts the nudge as blocked. The activity list tells three cases apart: `SendInput` took fewer events than it was given, the idle timer did not restart, or the pointer could not be read.
- **When nudges are blocked.** After two blocked nudges in a row the app asks Windows not to sleep even if the option is off, and releases the request when a nudge gets through, on Stop and on exit. The request stays while the computer is locked, because blocked nudges can be what let Windows lock it.
- **Locked computer.** While the session is locked (`WTSQuerySessionInformationW`, `WTSSessionInfoEx`), nudging pauses.
- **Stay awake.** With "Also ask Windows not to sleep" (on by default), the worker thread calls `SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)` while running and clears it when it stops. "Keep the screen on" adds `ES_DISPLAY_REQUIRED` while the computer is not locked. A return value of 0 means Windows refused: the window says so, and the request is tried again at the next step. Neither stops the screen saver or [sleep started by a person](https://learn.microsoft.com/windows/win32/api/winbase/nf-winbase-setthreadexecutionstate).
- **Sleep gaps.** If a step comes more than a minute late, the activity list says for about how long the computer was asleep or suspended.
- **Windows on screen.** Every 2 seconds the window checks that it and its dialogs can still be reached on a connected screen, and moves them back if a display was unplugged.
- **State outside the window.** `engine/status.py` maps each state to a window-title suffix, a taskbar badge (`ITaskbarList3::SetOverlayIcon`) and, for the command line, a console title. Windows shows no overlay when the taskbar uses small buttons.
- **Single instance.** A named mutex stops a second copy (window or command line) from running at the same time.

## 4. Tests

```bat
py -3.13 -m unittest discover -s tests -p "test_*.py"
```

On Linux the GUI tests need Tk and a display, for example `xvfb-run python3 -m unittest discover -s tests -p "test_*.py"`; tests that need Tk are skipped when it is missing.

- The engine, store, service and command line are tested with the fake platform and a fake clock, so the tests send no real input and do not wait.
- `test_combinations.py` runs every set of keys and several mouse settings, each with "only when away", "also ask Windows not to sleep" and "stop after" on and off, and with no lock, a lock during a wait or a lock when a nudge is due (504 runs). It checks, among other things, that only the chosen keys were sent.
- `test_gui.py` builds the real window with the fake platform and checks what it draws, including that the Help text describes every control and menu command.
- `test_win32.py` loads the Windows adapter with Windows-sized `ctypes` stand-ins and checks structure sizes and call arguments, so it also runs on Linux. It does not replace a check on a real Windows PC.
- `test_stay_awake.py` checks that the computer is asked to stay awake whenever nudges are blocked: the fallback, the two requests, refusals, sleep gaps, and a rule over 288 runs that also has to fail when the fallback is switched off.
- `test_screens.py` checks that windows and dialogs stay on a connected screen.
- `test_palette.py` checks text contrast (WCAG, at least 4.5:1) and that the outline and warning colours stay apart under simulated red-green colour vision deficiency.

Branch coverage: `py -3.13 -m coverage run --branch --source=app -m unittest discover -s tests -p "test_*.py"` then `coverage report` (needs `pip install coverage`).

## 5. Settings file

Settings are saved at once to `data\settings.json` beside `app`, written to a temporary file first and then put in place, so a power cut cannot leave half a file. If that folder cannot be written, `%LOCALAPPDATA%\AwakeNudge` is used. On loading, each field is checked on its own: a value out of range or of the wrong type falls back to its default, a file larger than 64 KB or not valid JSON is kept as `settings.json.bad`, and the app says so once.

## 6. Build the portable zip

The zip is built on Linux from the official python.org installer parts for Python 3.13.17 (64-bit): `core.msi`, `exe.msi`, `lib.msi` and `tcltk.msi` from <https://www.python.org/ftp/python/3.13.17/amd64/>. The embeddable package is not used because it has no Tcl/Tk.

```sh
sudo apt install msitools                 # for msiextract
python3 build/build_portable.py <folder with the four .msi files> <empty output folder>
pip install pefile && sudo apt install osslsigncode
python3 build/check_package.py <output folder>/AwakeNudge
```

`build_portable.py` checks each `.msi` against the SHA-256 pinned in the script, extracts it, leaves out what the app does not use (IDLE, tests, pip, venv, SQLite, SSL and others), adds `python313._pth` so no other Python on the PC is used, copies `app`, writes the `.bat` files and texts with Windows line endings, and lists every file's SHA-256 in `SHA256SUMS.txt`. `check_package.py` then checks that:

1. the only `.exe` files are `python\python.exe` and `python\pythonw.exe`;
2. every DLL and `.pyd` import resolves to a file in the package or a Windows system DLL;
3. every signed file is still signed by the Python Software Foundation or Microsoft and its digest matches;
4. every module the app imports is present.

`build/make_icon.py` redraws the icons (needs Pillow, at build time only).

## 7. Code rules

- Keep `engine/` pure, so the logic can be tested without Windows.
- Standard library only. A third-party package needs a stated reason, a compatible licence and an entry in the third-party notices.
- Text colours keep a contrast of at least 4.5:1, and a state is never shown by colour alone.
- The app makes no network connections and collects no data. Keep it that way.
