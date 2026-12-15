import os
import tkinter as tk
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from sudoku import SudokuApp
from variant_editor import INVALID_NOTE_FG, NOTE_FG, VariantEditor


@unittest.skipUnless(os.environ.get("DISPLAY") or os.name == "nt" or
                     os.environ.get("SUDOKU_GUI_TESTS") == "1", "Needs a display")
class VariantGuiTests(unittest.TestCase):
    def test_classic_button_opens_workspace_and_checks_play(self):
        solution = [[(3*r+r//3+c)%9+1 for c in range(9)] for r in range(9)]
        with patch("sudoku.make_puzzle", return_value=([[0]*9 for _ in range(9)], solution)):
            app = SudokuApp()
        self.addCleanup(app.destroy)
        self.addCleanup(app._stop_timer)

        def widgets(parent):
            for child in parent.winfo_children():
                yield child
                yield from widgets(child)
        button = next(w for w in widgets(app)
                      if isinstance(w, tk.Button) and w.cget("text") == "Variants")
        button.invoke()
        editor = next(w for w in app.winfo_children() if isinstance(w, VariantEditor))
        app.update()
        editor.tool.set("White Kropki dot")
        editor.change_tool()
        for cell in ((0,0),(0,1)):
            x,y = editor.center(cell)
            editor.click(SimpleNamespace(x=int(x),y=int(y)))
        editor.add_button.invoke()
        self.assertEqual(editor.clues[0].kind, "white")
        self.assertIn("oval", {editor.canvas.type(i) for i in editor.canvas.find_all()})
        editor.play_button.invoke()
        for cell, value in (((0,0),1),((0,1),4)):
            x,y = editor.center(cell)
            editor.click(SimpleNamespace(x=int(x),y=int(y)))
            editor.enter_digit(value)
        editor.check_button.invoke()
        self.assertIn("conflict", editor.status.get())
        editor.undo()
        editor.enter_digit(2)
        editor.check_button.invoke()
        self.assertIn("incomplete", editor.status.get())
        self.assertEqual(app.board, [[0]*9 for _ in range(9)])

    def test_pencil_redraw_after_entry_undo_and_redo(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        editor = VariantEditor(root)
        editor.play_button.invoke()

        def colors():
            cv = editor.canvas
            return {cv.itemcget(i, "text"): cv.itemcget(i, "fill")
                    for i in cv.find_withtag("pencil-mark")}

        editor.active = (0,0)
        editor.note_button.invoke()
        editor.enter_digit(2)
        editor.enter_digit(7)
        self.assertEqual(colors(), {"2": NOTE_FG, "7": NOTE_FG})
        editor.note_button.invoke()
        editor.active = (0,5)
        editor.enter_digit(2)
        self.assertEqual(colors(), {"2": INVALID_NOTE_FG, "7": NOTE_FG})
        self.assertEqual(editor.notes[(0,0)], {2,7})
        editor.undo()
        self.assertEqual(colors(), {"2": NOTE_FG, "7": NOTE_FG})
        editor.redo()
        self.assertEqual(colors(), {"2": INVALID_NOTE_FG, "7": NOTE_FG})
