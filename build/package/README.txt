Awake Nudge {VERSION} – portable for Windows 10 and 11 (64-bit)
Neo Time Consulting · https://software.4u.hk

Awake Nudge keeps your computer awake with a small "nudge" at random times: it
presses a key (Page Up or Page Down by default) or moves the mouse a few pixels,
about once a minute, with each wait varying at random by up to 30%. It also asks
Windows not to go to sleep, so the computer stays awake when nudges are blocked.

Nothing to install, no administrator rights, no internet, no data collected.


NEW IN 0.1.2
- The computer no longer goes to sleep when Windows blocks the nudges: after two
  blocked nudges in a row, Awake Nudge asks Windows not to go to sleep.
- "Also ask Windows not to sleep" is on by default. If you update from an
  earlier version, your old choice is kept: check that the box is ticked.
- New option "Keep the screen on" (off by default).
- Status shows whether Windows accepted the request not to sleep.
- Activity says why a nudge was blocked, and when the computer was asleep.
- The window comes back to a connected screen when a display is unplugged.


START
1. Right-click the zip > Properties > tick "Unblock" > OK (if you see the box).
2. Extract the whole zip (right-click > Extract All...).
3. Open the AwakeNudge folder and double-click run.bat.
   Optional: double-click create-shortcut.bat for Desktop and Start-menu
   shortcuts (create-shortcut.bat /remove deletes them).
4. Choose "Press a key" or "Move the mouse" and check the timing.
5. Optional: press "Test once" (F6). "Nudged" under Status goes up if Windows
   accepts the nudge.
6. Press Start (F5). While it runs, the taskbar button shows a small badge and
   the window title ends with "– Running". Press F1 for Help.


COMMAND LINE
run-cli.bat starts at once with the settings you last saved in the window.
Press Ctrl+C to stop. Options for one run (add --save to keep them):

  run-cli.bat --action mouse --distance 20
  run-cli.bat --action keys --keys f15 --interval 120 --stop-after 60
  run-cli.bat --show        (prints the saved settings)
  run-cli.bat --help        (all options)


GOOD TO KNOW
- Page Up and Page Down move the page, the cell or the slide in the window in
  front (for example the next slide of a running PowerPoint show). F15, Shift
  or the mouse have less visible effect.
- "Only nudge when I'm away" (on by default) does nothing while you are using
  the keyboard or mouse.
- Security: keeping the computer from locking while you are away lets anyone
  at your desk use it. Lock it with Windows+L when you leave; Awake Nudge
  pauses while it is locked. With "Also ask Windows not to sleep" on (the
  default), the computer still stays awake while locked, for downloads or long
  jobs. Untick it if the computer should go to sleep normally once locked.
- Check your organisation's IT policy before using it on a work computer.
- Windows does not let other programs send input to a window that runs as
  administrator; Awake Nudge then shows "Blocked" and a warning badge on its
  taskbar button. The computer still does not go to sleep, but the screen can
  turn off or lock.
- Awake Nudge cannot stop sleep that a person starts (power button, lid, Start
  menu). Some laptops on battery go to sleep in spite of the request. To be
  sure, set Sleep to Never under Windows Settings > System > Power.
- The taskbar badge is not shown when the taskbar uses small icons; the window
  title still shows the state. In run-cli.bat the console title shows it.


UPDATE
Close Awake Nudge (and run-cli.bat), extract the new zip over the old AwakeNudge
folder and choose Replace. Your settings in the "data" folder are kept. If you
extract it to a new folder instead, copy the "data" folder into it.


REMOVE
Run create-shortcut.bat /remove (if you made shortcuts), then delete the
AwakeNudge folder. If your settings were saved in %LOCALAPPDATA%\AwakeNudge
(see Troubleshooting), delete that folder too. Nothing else is left on the
computer.


TROUBLESHOOTING
- Nothing happens / an error: double-click "Start Awake Nudge (show messages).bat"
  to see messages. If Awake Nudge stops with an error it writes data\crash.txt.
- "Some program files are missing": your antivirus or an unfinished extraction
  removed a file. Unblock the zip, extract it again, and run verify-files.bat.
- Settings live in data\settings.json. If the folder cannot be written (for
  example under Program Files), they go to %LOCALAPPDATA%\AwakeNudge.


Comments and bug reports: winapp@office.4u.hk (subject "Awake Nudge {VERSION}")
Free, with no ads, no account and no subscription. If Awake Nudge is useful to
you, you can buy me a coffee: https://buymeacoffee.com/flyingturtle
Copyright © 2026 Neo Time Consulting. All rights reserved. See LICENSE.txt.
