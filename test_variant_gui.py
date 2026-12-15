import os
import tkinter as tk
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import sudoku
from sudoku_variants import Clue


@unittest.skipUnless(os.environ.get("DISPLAY") or os.name == "nt" or
                     os.environ.get("SUDOKU_GUI_TESTS") == "1", "Needs a display")
class UnifiedBoardTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        session = patch.object(sudoku, "SESSION_PATH", Path(tmp.name) / "session.json")
        session.start()
        self.addCleanup(session.stop)
        solution = [[(3*r+r//3+c)%9+1 for c in range(9)] for r in range(9)]
        puzzle = [[0]*9 for _ in range(9)]
        puzzle[8][8] = solution[8][8]
        with patch("sudoku.make_puzzle", return_value=(puzzle, solution)):
            self.app = sudoku.SudokuApp()
        self.addCleanup(self.cleanup_app)
        self.app.update()

    def cleanup_app(self):
        if self.app is not None:
            self.app._stop_timer()
            self.app.destroy()

    def click(self, row, col):
        x0,y0,x1,y1 = self.app._cell_rect(row,col)
        self.app.canvas.event_generate("<Button-1>",x=(x0+x1)//2,y=(y0+y1)//2)
        self.app.update()

    def test_same_board_build_check_and_reopen(self):
        a = self.app
        original_canvas = a.canvas
        a.edit_clues_btn.invoke()
        a.clue_tool.set("White Kropki dot")
        a._clear_clue_path()
        self.click(0,0)
        self.click(0,1)
        a._add_clue()
        a.edit_clues_btn.invoke()
        self.assertIs(a.canvas, original_canvas)
        self.assertFalse(any(isinstance(w, tk.Toplevel) for w in a.winfo_children()))
        self.assertEqual(a.clues, (Clue("white", ((0,0),(0,1))),))
        self.assertTrue(any(a.canvas.type(i) == "oval" for i in a.canvas.find_all()))
        self.click(0,0)
        a.input_number(1)
        self.click(0,1)
        a.input_number(4)
        a.check_solution()
        self.assertIn("break", a.status_lbl.cget("text"))
        a.undo()
        a.apply_color("Green")
        a.set_mode("corner")
        a.input_number(2)
        a.input_number(4)

        def mark_colors(app):
            return {app.canvas.itemcget(i,"text"): app.canvas.itemcget(i,"fill")
                    for i in app.canvas.find_all() if app.canvas.type(i) == "text"
                    and app.canvas.itemcget(i,"text") in ("2","4")}
        self.assertEqual(mark_colors(a), {"2": sudoku.GIVEN_FG, "4": "#ff858c"})
        a._close_game()
        self.app = None
        with patch("sudoku.make_puzzle", side_effect=AssertionError("Generated another board")):
            self.app = sudoku.SudokuApp()
        self.assertEqual(self.app.clues, (Clue("white", ((0,0),(0,1))),))
        self.assertEqual(self.app.corner_marks[0][1], {2,4})
        self.assertEqual(self.app.cell_colors[0][1], "Green")
        self.assertEqual(self.app.board[0][0], 1)
        self.assertEqual(mark_colors(self.app), {"2": sudoku.GIVEN_FG, "4": "#ff858c"})
        self.app.undo()
        self.assertEqual(self.app.corner_marks[0][1], {2})

    def test_cancelling_draft_preserves_classic_play(self):
        a = self.app
        a.edit_clues_btn.invoke()
        a._blank_clue_draft()
        a.cancel_clues_btn.invoke()
        self.assertEqual(a.board[8][8], a.solution[8][8])
        self.assertEqual(a.clues, ())
        self.assertFalse(a.editing_clues)
