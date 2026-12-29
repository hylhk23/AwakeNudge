"""Windows stay on a connected screen, also after a display is unplugged. Needs Tk and a display."""

import unittest
from unittest import mock

from test_gui import HAVE_TK, GuiBase

from awakenudge.engine import settings as st

if HAVE_TK:
    import tkinter as tk
    from awakenudge.gui import screens, windows

LAPTOP = (0, 0, 1280, 752)
OFFICE = [LAPTOP, (1280, 0, 1920, 1032), (3200, 0, 1920, 1032)]
ABOVE = (0, -1080, 1920, 1040)


@unittest.skipUnless(HAVE_TK, "Tk and a display are needed")
class RuleTests(unittest.TestCase):
    def test_rule(self):
        window = (1500, 200, 740, 560)
        self.assertIsNone(screens.fit_rect(window, OFFICE, LAPTOP))          # its display is there: not moved
        new = screens.fit_rect(window, [LAPTOP], LAPTOP)
        self.assertTrue(screens.on_screens(new, [LAPTOP]))
        self.assertEqual(new[2:], (740, 560))
        cases = [((-300, 100, 740, 560), True), ((-500, 100, 740, 560), False), ((100, -60, 740, 560), False),
                 ((100, 740, 740, 560), False), ((-1500, 100, 740, 560), False), ((100, 100, 0, 0), False)]
        for rect, stays in cases:
            self.assertIs(screens.on_screens(rect, [LAPTOP]), stays, rect)
        self.assertFalse(screens.on_screens(window, []))
        self.assertTrue(screens.on_screens((-900, 100, 740, 560), [LAPTOP, (-1920, 0, 1920, 1032)]))
        big = screens.fit_rect((5000, 0, 3000, 2000), [LAPTOP], LAPTOP)
        self.assertEqual(big, (24, 24, 1232, 704))                           # made smaller to fit

    def test_dialog_place(self):
        x, y, height = screens.place_over((200, -1000, 740, 560), 460, 1500, [LAPTOP, ABOVE], 40)
        self.assertEqual((y, height), (-1080, 1000))                         # on the main window's screen
        x, y, height = screens.place_over((900, 100, 740, 560), 600, 300, [LAPTOP, ABOVE], 40)
        self.assertLessEqual(x + 600, 1280)


@unittest.skipUnless(HAVE_TK, "Tk and a display are needed")
class WindowTests(GuiBase):
    def areas(self, *areas):
        patcher = mock.patch.object(screens, "work_areas", lambda widget: list(areas))
        patcher.start()
        self.addCleanup(patcher.stop)

    def reachable(self, win, *areas):
        self.root.update()
        return screens.on_screens(screens.outer_rect(win), list(areas))

    def test_saved_place_on_a_display_that_is_gone(self):
        self.areas(LAPTOP)
        self.build(st.update(st.DEFAULTS, window_x=1500, window_y=200))
        self.assertTrue(self.reachable(self.root, LAPTOP))

    def test_display_unplugged_while_running(self):
        self.build()
        self.root.geometry("+1500+200")
        self.root.update()
        self.areas(*OFFICE)
        self.app.keep_windows_on_screen()
        self.root.update()
        self.assertEqual(self.root.winfo_x(), 1500)                          # still connected: left alone
        self.areas(LAPTOP)
        self.assertFalse(self.reachable(self.root, LAPTOP))
        size = self.root.winfo_width(), self.root.winfo_height()
        self.app._ticks = 8                                                  # the check that comes every 2 s
        self.app._tick()
        self.assertTrue(self.reachable(self.root, LAPTOP))
        self.assertEqual((self.root.winfo_width(), self.root.winfo_height()), size)

    def test_dialogs_follow_and_fit(self):
        self.areas(LAPTOP)
        self.build()
        win, text = windows.show_text_window(self.root, "t", "line\n" * 90, ("TkDefaultFont", 24))
        self.root.update()
        self.assertLessEqual(win.winfo_y() + win.winfo_height(), 752)        # taller than the screen: made to fit
        close = [w for w in win.winfo_children() if w.winfo_class() == "TButton"][0]
        self.assertLessEqual(close.winfo_y() + close.winfo_height(), win.winfo_height())     # button still there
        win.geometry("+3000+200")
        self.root.update()
        self.app.keep_windows_on_screen()
        self.assertTrue(self.reachable(win, LAPTOP))

    def test_hidden_window_is_left_alone(self):
        self.build()
        self.root.withdraw()
        self.root.update()
        self.assertFalse(screens.keep_on_screen(self.root))
        dead = tk.Toplevel(self.root)
        dead.destroy()
        self.assertFalse(screens.keep_on_screen(dead))
        with mock.patch.object(screens, "work_areas", side_effect=RuntimeError):
            self.root.deiconify()
            self.root.update()
            self.assertFalse(screens.keep_on_screen(self.root))              # never stops the program


if __name__ == "__main__":
    unittest.main()
