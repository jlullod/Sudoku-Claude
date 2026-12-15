"""Tkinter integration tests. Run with a display (e.g. xvfb-run -a)."""
import copy
import os
import tkinter as tk
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import sudoku


@unittest.skipUnless(os.environ.get("DISPLAY") or os.name == "nt"
                     or os.environ.get("SUDOKU_GUI_TESTS") == "1",
                     "Requires a graphical display")
class ColoringGuiTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path_patch = patch.object(sudoku, 'SESSION_PATH', Path(folder.name) / 'session.json')
        path_patch.start()
        self.addCleanup(path_patch.stop)
        solution = [[(3*r + r//3 + c) % 9 + 1 for c in range(9)]
                    for r in range(9)]
        puzzle = [[0]*9 for _ in range(9)]
        puzzle[8][8] = solution[8][8]
        with patch.object(sudoku, "make_puzzle",
                          return_value=(copy.deepcopy(puzzle), solution)):
            self.app = sudoku.SudokuApp()
        self.addCleanup(self._cleanup_app)
        self.app.update()

    def _cleanup_app(self):
        if self.app is not None:
            self.app._stop_timer()
            self.app.destroy()

    def test_window_close_reopens_same_game(self):
        a = self.app
        self.click(0, 0)
        self.button("Green")
        self.button("Corner [C]")
        self.button("3")
        old_puzzle = copy.deepcopy(a.puzzle)
        a.timer_sec = 74
        # Invoke the real command registered for the window close button.
        a.tk.call(a.protocol("WM_DELETE_WINDOW"))
        self.app = None
        with patch.object(sudoku, "make_puzzle", side_effect=AssertionError("Generated a new puzzle")):
            self.app = sudoku.SudokuApp()
        self.assertEqual(self.app.puzzle, old_puzzle)
        self.assertEqual(self.app.corner_marks[0][0], {3})
        self.assertEqual(self.app.cell_colors[0][0], "Green")
        self.assertEqual(self.app.timer_lbl.cget("text"), "1:13")
        self.assertTrue(self.app.undo_stack)

    def widgets(self, parent):
        for widget in parent.winfo_children():
            yield widget
            yield from self.widgets(widget)

    def button(self, text):
        matches = [w for w in self.widgets(self.app)
                   if isinstance(w, tk.Button) and w.cget("text") == text]
        self.assertEqual(len(matches), 1, text)
        matches[0].invoke()
        self.app.update_idletasks()

    def click(self, r, c, state=0):
        x0, y0, x1, y1 = self.app._cell_rect(r, c)
        self.app.canvas.event_generate("<Button-1>",
                                       x=(x0+x1)//2, y=(y0+y1)//2,
                                       state=state)
        self.app.update()

    def rectangles(self, coords):
        cv = self.app.canvas
        return [item for item in cv.find_all()
                if cv.type(item) == "rectangle"
                and cv.coords(item) == list(coords)]

    def fills(self, coords):
        return [self.app.canvas.itemcget(item, "fill")
                for item in self.rectangles(coords)]

    def test_palette_buttons_selection_border_and_error_marker(self):
        a = self.app
        self.click(0, 0)
        self.click(1, 1, state=0x4)
        self.assertEqual(a.selected, {(0, 0), (1, 1)})
        self.button("Green")
        dark, light = sudoku.ANNOTATION_COLORS["Green"]
        for r, c in a.selected:
            x0, y0, x1, y1 = a._cell_rect(r, c)
            self.assertIn(dark, self.fills((x0, y0, x1, y1)))
            borders = self.rectangles((x0+1, y0+1, x1-1, y1-1))
            self.assertTrue(any(a.canvas.itemcget(i, "outline") == "#5ba3f5"
                                for i in borders))
        self.click(0, 0)
        wrong = a.solution[0][0] % 9 + 1
        self.button(str(wrong))
        x0, y0, x1, y1 = a._cell_rect(0, 0)
        self.assertIn(sudoku.ERROR_BG, self.fills((x0, y0, x1, y1)))
        self.assertIn(light, self.fills((x0+4, y1-7, x0+14, y1-4)))
        self.button("Clear")
        self.assertIsNone(a.cell_colors[0][0])
        self.assertEqual(a.cell_colors[1][1], "Green")
        self.assertIn(sudoku.ERROR_BG, self.fills((x0, y0, x1, y1)))
        self.assertNotIn(light, self.fills((x0+4, y1-7, x0+14, y1-4)))

    def test_candidate_scope_menu_and_real_canvas_digits(self):
        a = self.app
        self.click(0, 0)
        self.button("Corner [C]")
        self.button("3")
        self.button("Center [M]")
        self.button("3")
        self.button("7")
        scope = next(w for w in self.widgets(a)
                     if isinstance(w, tk.OptionMenu)
                     and str(w.cget("textvariable")) == str(a.color_scope))
        self.assertEqual(a.color_digit_menu.cget("state"), "disabled")
        scope["menu"].invoke(1)
        self.assertEqual(a.color_digit_menu.cget("state"), "normal")
        a.color_digit_menu["menu"].invoke(2)
        self.button("Blue")
        a.color_digit_menu["menu"].invoke(6)
        self.button("Pink")
        cv = a.canvas
        def colors(digit):
            return [cv.itemcget(i, "fill") for i in cv.find_all()
                    if cv.type(i) == "text" and cv.itemcget(i, "text") == digit]
        self.assertEqual(colors("3"), [sudoku.ANNOTATION_COLORS["Blue"][1]]*2)
        self.assertEqual(colors("7"), [sudoku.ANNOTATION_COLORS["Pink"][1]])
        self.button("Clear all")
        self.assertEqual(colors("3"), [sudoku.GIVEN_FG, sudoku.USER_FG])
        self.assertEqual(colors("7"), [sudoku.USER_FG])
        self.assertEqual(a.corner_marks[0][0], {3})
        self.assertEqual(a.center_marks[0][0], {3, 7})

    def test_solve_undo_redo_and_timer_with_real_widgets(self):
        a = self.app
        self.click(0, 0)
        self.button("Corner [C]")
        self.button("3")
        self.button("Green")
        self.assertIsNotNone(a._timer_job)
        self.button("Solve")
        self.assertEqual(a.board, a.solution)
        self.assertIsNone(a._timer_job)
        self.assertEqual(a.corner_marks[0][0], set())
        a.undo_btn.invoke()
        self.assertEqual(a.board[0][0], 0)
        self.assertEqual(a.corner_marks[0][0], {3})
        self.assertEqual(a.cell_colors[0][0], "Green")
        self.assertIsNotNone(a._timer_job)
        a.redo_btn.invoke()
        self.assertEqual(a.board, a.solution)
        self.assertIsNone(a._timer_job)


if __name__ == "__main__":
    unittest.main()
