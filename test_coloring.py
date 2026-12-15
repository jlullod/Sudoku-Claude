"""Color-annotation regression tests for Sudoku-Claude PR #2.

Place beside sudoku.py and run: python -m unittest -v test_coloring
No display or third-party dependencies are required. UI side effects are mocked;
the real SudokuApp state-transition methods are exercised.
"""
import copy
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import sudoku


def grid(factory):
    return [[factory() for _ in range(9)] for _ in range(9)]


def state(app):
    return copy.deepcopy((app.board, app.corner_marks, app.center_marks,
                          app.cell_colors, app.candidate_colors))


class ColoringTests(unittest.TestCase):
    def setUp(self):
        # Do not call Tk.__init__: this suite tests state, not widget creation.
        a = self.app = object.__new__(sudoku.SudokuApp)
        a.puzzle = grid(lambda: 0)
        a.board = copy.deepcopy(a.puzzle)
        a.solution = [[(3*r + r//3 + c) % 9 + 1 for c in range(9)]
                      for r in range(9)]
        a.corner_marks = grid(set)
        a.center_marks = grid(set)
        a.selected = set()
        a.last_selected = None
        a.input_mode = 'normal'
        a.undo_stack = []
        a.redo_stack = []
        a._timer_job = None
        for name in ('_redraw', '_update_num_btns', '_check_win',
                     '_reset_timer', '_update_timer', 'update', 'after_cancel', 'status_lbl',
                     'corner_btn', 'center_btn', 'canvas', 'color_digit_menu'):
            setattr(a, name, Mock(name=name))
        a.color_scope = Mock()
        a.color_scope.get.return_value = 'Cell'
        a.color_digit = Mock()
        a.color_digit.get.return_value = '1'
        a.diff_var = Mock()
        a.diff_var.get.return_value = 'Medium'
        a._reset_annotations()

    def color(self, cells, color, digit=None):
        a = self.app
        a.selected = set(cells)
        a.color_scope.get.return_value = 'Cell' if digit is None else 'Candidate'
        if digit is not None:
            a.color_digit.get.return_value = str(digit)
        a.apply_color(color)

    def enter(self, cells, digit, mode='normal'):
        a = self.app
        a.selected = set(cells)
        a.input_mode = mode
        a.input_number(digit)

    def assert_no_colors(self):
        a = self.app
        self.assertEqual(a.cell_colors, grid(lambda: None))
        self.assertEqual(a.candidate_colors, grid(dict))

    def test_cell_palette_multiselect_recolor_and_given(self):
        a = self.app
        a.puzzle[0][0] = a.board[0][0] = 1
        a.corner_marks[0][1].add(5)
        original = state(a)[:3]
        for color in sudoku.ANNOTATION_COLORS:
            with self.subTest(color=color):
                before = len(a.undo_stack)
                self.color({(0, 0), (0, 1)}, color)
                expected = grid(lambda: None)
                expected[0][0] = expected[0][1] = color
                self.assertEqual(a.cell_colors, expected)
                self.assertEqual(len(a.undo_stack), before + 1)
                self.assertEqual(state(a)[:3], original)
                self.assertEqual(a.candidate_colors, grid(dict))
        self.assertEqual(len(sudoku.ANNOTATION_COLORS), 6)

    def test_candidate_targets_and_recolor(self):
        a = self.app
        a.corner_marks[0][0].update({3, 7})
        a.center_marks[0][1].add(3)
        a.corner_marks[0][2].add(3)
        a.center_marks[0][2].add(3)
        a.corner_marks[0][3].add(7)  # requested digit absent
        a.board[0][4] = 5
        a.corner_marks[0][4].add(3)  # stale mark: filled cell must be ignored
        a.corner_marks[0][5].add(3)  # not selected
        self.color({(0, c) for c in range(5)}, 'Blue', 3)
        expected = grid(dict)
        for c in range(3):
            expected[0][c] = {3: 'Blue'}
        self.assertEqual(a.candidate_colors, expected)
        self.color({(0, 0)}, 'Pink', 7)
        self.color({(0, 0)}, 'Orange', 3)
        expected[0][0] = {3: 'Orange', 7: 'Pink'}
        self.assertEqual(a.candidate_colors, expected)
        self.assertEqual(a.cell_colors, grid(lambda: None))

    def test_clear_selected_cell_and_candidate_independently(self):
        a = self.app
        for c in (0, 1):
            a.corner_marks[0][c].update({3, 7})
        both = {(0, 0), (0, 1)}
        self.color(both, 'Green')
        self.color(both, 'Blue', 3)
        self.color(both, 'Pink', 7)
        original = state(a)[:3]
        self.color({(0, 0)}, None)
        self.assertIsNone(a.cell_colors[0][0])
        self.assertEqual(a.cell_colors[0][1], 'Green')
        self.assertEqual(a.candidate_colors[0][0], {3: 'Blue', 7: 'Pink'})
        self.color({(0, 1)}, None, 3)
        self.assertEqual(a.candidate_colors[0][1], {7: 'Pink'})
        self.assertEqual(a.candidate_colors[0][0], {3: 'Blue', 7: 'Pink'})
        self.assertEqual(a.cell_colors[0][1], 'Green')
        self.assertEqual(state(a)[:3], original)

    def test_clear_all_is_global_and_undoable(self):
        a = self.app
        self.enter({(2, 2)}, 4)
        self.enter({(0, 0)}, 3, 'corner')
        self.color({(2, 2), (8, 8)}, 'Purple')
        self.color({(0, 0)}, 'Blue', 3)
        before = state(a)
        history = len(a.undo_stack)
        a.selected = set()
        a.clear_all_colors()
        self.assert_no_colors()
        self.assertEqual(state(a)[:3], before[:3])
        self.assertEqual(len(a.undo_stack), history + 1)
        a.undo()
        self.assertEqual(state(a), before)
        a.redo()
        self.assert_no_colors()
        self.assertEqual(state(a)[:3], before[:3])

    def test_noop_colors_preserve_redo(self):
        a = self.app
        self.color({(0, 0)}, 'Green')
        self.color({(0, 0)}, 'Blue')
        a.undo()
        before = state(a)
        history = copy.deepcopy((a.undo_stack, a.redo_stack))
        a._redraw.reset_mock()
        self.color(set(), 'Pink')
        self.color({(0, 0)}, 'Green')
        self.color({(0, 0)}, 'invalid')
        self.color({(1, 1)}, None)
        self.color({(1, 1)}, 'Pink', 4)
        self.color({(1, 1)}, None, 4)
        self.assertEqual(state(a), before)
        self.assertEqual((a.undo_stack, a.redo_stack), history)
        a._redraw.assert_not_called()
        a.redo()
        self.assertEqual(a.cell_colors[0][0], 'Blue')

    def test_empty_clear_all_preserves_redo(self):
        a = self.app
        self.color({(0, 0)}, 'Green')
        a.undo()
        before = copy.deepcopy((a.undo_stack, a.redo_stack))
        a.clear_all_colors()
        self.assertEqual((a.undo_stack, a.redo_stack), before)
        self.assert_no_colors()

    def test_undo_redo_mixed_edits_and_branching(self):
        a = self.app
        cells = {(0, 0), (0, 1)}
        states = [state(a)]
        self.enter(cells, 3, 'corner'); states.append(state(a))
        self.color(cells, 'Green'); states.append(state(a))
        self.color(cells, 'Blue', 3); states.append(state(a))
        self.color({(0, 0)}, None, 3); states.append(state(a))
        for expected in reversed(states[:-1]):
            a.undo()
            self.assertEqual(state(a), expected)
        a.undo()
        self.assertEqual(state(a), states[0])
        for expected in states[1:]:
            a.redo()
            self.assertEqual(state(a), expected)
        a.redo()
        self.assertEqual(state(a), states[-1])
        a.undo()
        self.color(cells, 'Orange', 3)
        self.assertEqual(a.redo_stack, [])
        self.assertEqual(a.candidate_colors[0][0], {3: 'Orange'})
        a.undo()
        self.assertEqual(state(a), states[-2])

    def test_shared_color_survives_until_last_mark_removed(self):
        a = self.app
        cell = {(0, 0)}
        self.enter(cell, 3, 'corner')
        self.enter(cell, 3, 'center')
        self.color(cell, 'Blue', 3)
        self.enter(cell, 3, 'corner')
        self.assertEqual(a.corner_marks[0][0], set())
        self.assertEqual(a.center_marks[0][0], {3})
        self.assertEqual(a.candidate_colors[0][0], {3: 'Blue'})
        before = state(a)
        self.enter(cell, 3, 'center')
        self.assertEqual(a.candidate_colors[0][0], {})
        a.undo()
        self.assertEqual(state(a), before)
        a.redo()
        self.assertEqual(a.candidate_colors[0][0], {})
        self.enter(cell, 3, 'corner')
        self.assertEqual(a.candidate_colors[0][0], {})

    def test_erase_cleans_candidates_but_keeps_cell_color(self):
        a = self.app
        cell = {(0, 0)}
        self.enter(cell, 3, 'corner')
        self.enter(cell, 7, 'center')
        self.color(cell, 'Blue', 3)
        self.color(cell, 'Pink', 7)
        self.color(cell, 'Green')
        before = state(a)
        self.enter(cell, 0)
        self.assertEqual(a.corner_marks[0][0], set())
        self.assertEqual(a.center_marks[0][0], set())
        self.assertEqual(a.candidate_colors[0][0], {})
        self.assertEqual(a.cell_colors[0][0], 'Green')
        after = state(a)
        a.undo(); self.assertEqual(state(a), before)
        a.redo(); self.assertEqual(state(a), after)

    def test_number_entry_prunes_row_column_box_and_filled_cell(self):
        a = self.app
        target = (0, 0)
        peers = {(0, 4), (4, 0), (1, 1)}
        unrelated = (4, 4)
        all_cells = {target, unrelated} | peers
        self.enter(all_cells, 1, 'corner')
        self.enter(all_cells, 1, 'center')
        self.enter(all_cells, 7, 'center')
        self.color(all_cells, 'Blue', 1)
        self.color(all_cells, 'Pink', 7)
        self.color(all_cells, 'Green')
        before = state(a)
        self.enter({target}, 1)
        self.assertEqual(a.board[0][0], 1)
        self.assertEqual(a.candidate_colors[0][0], {})
        self.assertEqual(a.corner_marks[0][0], set())
        self.assertEqual(a.center_marks[0][0], set())
        for r, c in peers:
            self.assertEqual(a.corner_marks[r][c], set())
            self.assertEqual(a.center_marks[r][c], {7})
            self.assertEqual(a.candidate_colors[r][c], {7: 'Pink'})
        self.assertEqual(a.candidate_colors[4][4], {1: 'Blue', 7: 'Pink'})
        self.assertEqual(a.corner_marks[4][4], {1})
        self.assertEqual(a.center_marks[4][4], {1, 7})
        self.assertEqual(a.cell_colors, before[3])
        after = state(a)
        a.undo(); self.assertEqual(state(a), before)
        a.redo(); self.assertEqual(state(a), after)

    def test_solve_clears_marks_and_candidate_colors_but_keeps_cell_colors(self):
        a = self.app
        self.enter({(0, 0), (4, 4)}, 3, 'center')
        self.color({(0, 0), (4, 4)}, 'Blue', 3)
        self.color({(0, 0)}, 'Green')
        before = copy.deepcopy(a.cell_colors)
        a.solve_puzzle()
        self.assertEqual(a.board, a.solution)
        self.assertEqual(a.candidate_colors, grid(dict))
        self.assertEqual(a.cell_colors, before)
        self.assertEqual(a.corner_marks, grid(set))
        self.assertEqual(a.center_marks, grid(set))

    def test_solve_is_one_undoable_action_and_repeated_solve_is_noop(self):
        a = self.app
        self.enter({(0, 0)}, 3, 'corner')
        self.enter({(0, 0)}, 7, 'center')
        self.color({(0, 0)}, 'Blue', 3)
        self.color({(0, 0)}, 'Green')
        self.color({(1, 1)}, 'Pink')
        a.undo()  # Solve must discard the previous redo branch.
        before = state(a)
        history = len(a.undo_stack)
        a._timer_job = 'timer-1'
        a.solve_puzzle()
        after = state(a)
        self.assertEqual(len(a.undo_stack), history + 1)
        self.assertEqual(a.redo_stack, [])
        self.assertIsNone(a._timer_job)
        a.after_cancel.assert_called_once_with('timer-1')
        a.solve_puzzle()
        self.assertEqual(len(a.undo_stack), history + 1)
        self.assertEqual(state(a), after)
        a.undo()
        self.assertEqual(state(a), before)
        a._update_timer.assert_called_once()
        a._timer_job = 'timer-2'  # Simulate the restarted Tk timer.
        a.redo()
        self.assertEqual(state(a), after)
        a.after_cancel.assert_called_with('timer-2')
        self.assertIsNone(a._timer_job)

    def test_new_game_resets_colors_marks_and_both_history_stacks(self):
        a = self.app
        self.enter({(0, 0)}, 3, 'corner')
        self.color({(0, 0)}, 'Blue', 3)
        self.color({(0, 0)}, 'Green')
        self.color({(1, 1)}, 'Orange')
        a.undo()  # both stacks populated, both color types still present
        self.assertTrue(a.undo_stack and a.redo_stack)
        a.last_selected = (1, 1)
        puzzle = grid(lambda: 0)
        puzzle[8][8] = a.solution[8][8]
        solution = copy.deepcopy(a.solution)
        with patch.object(sudoku, 'make_puzzle', return_value=(puzzle, solution)) as make:
            a.new_game()
        make.assert_called_once_with('Medium')
        self.assert_no_colors()
        self.assertEqual(a.board, puzzle)
        self.assertIsNot(a.board[0], puzzle[0])
        self.assertEqual(a.corner_marks, grid(set))
        self.assertEqual(a.center_marks, grid(set))
        self.assertEqual(a.selected, set())
        self.assertIsNone(a.last_selected)
        self.assertEqual(a.input_mode, 'normal')
        self.assertEqual(a.undo_stack, [])
        self.assertEqual(a.redo_stack, [])
        before = state(a)
        a.undo(); a.redo()
        self.assertEqual(state(a), before)
        # Independent dictionaries: painting one candidate cannot leak elsewhere.
        self.enter({(0, 0)}, 3, 'corner')
        self.color({(0, 0)}, 'Pink', 3)
        expected = grid(dict)
        expected[0][0] = {3: 'Pink'}
        self.assertEqual(a.candidate_colors, expected)

    def test_candidate_draw_calls_share_color_and_preserve_other_digits(self):
        a = self.app
        a.corner_marks[0][0].update({3, 7})
        a.center_marks[0][0].update(range(1, 10))
        self.color({(0, 0)}, 'Blue', 3)
        self.color({(0, 0)}, 'Pink', 7)
        a._draw_corner_marks(0, 0, 0, 0, 56, 56)
        a._draw_center_marks(0, 0, 0, 0, 56, 56)
        calls = a.canvas.create_text.call_args_list
        self.assertEqual(len(calls), 11)
        actual = [(c.kwargs['text'], c.kwargs['fill']) for c in calls]
        palette = sudoku.ANNOTATION_COLORS
        for digit, color in [('3', 'Blue'), ('7', 'Pink')]:
            self.assertEqual([fg for text, fg in actual if text == digit],
                             [palette[color][1]] * 2)
        self.assertIn(('1', sudoku.USER_FG), actual)
        self.assertEqual(len({c.args[1] for c in calls[2:]}), 2)
        self.color({(0, 0)}, None, 3)
        self.assertEqual(a._candidate_fg(0, 0, 3, sudoku.GIVEN_FG), sudoku.GIVEN_FG)

    def test_digit_menu_tracks_color_scope(self):
        a = self.app
        a._update_color_controls()
        a.color_digit_menu.config.assert_called_with(state='disabled')
        a.color_scope.get.return_value = 'Candidate'
        a._update_color_controls('Candidate')
        a.color_digit_menu.config.assert_called_with(state='normal')



    def test_session_roundtrip_keeps_marks_colors_history_and_timer(self):
        a = self.app
        a.game_difficulty = 'Hard'
        a.timer_sec = 74
        a.timer_lbl = Mock()
        a.after = Mock(return_value='timer')
        a.corner_marks[0][0].add(2)
        a.center_marks[0][0].add(2)
        self.color({(0, 0)}, next(iter(sudoku.ANNOTATION_COLORS)), digit=2)
        self.color({(0, 0)}, next(iter(sudoku.ANNOTATION_COLORS)))
        a.undo()
        expected = state(a)
        undo, redo = copy.deepcopy((a.undo_stack, a.redo_stack))
        with TemporaryDirectory() as folder:
            with patch.object(sudoku, 'SESSION_PATH', Path(folder) / 'session.json'):
                a._save_game()
                a._reset_annotations()
                a.corner_marks = grid(set)
                a.center_marks = grid(set)
                a.undo_stack = []
                a.redo_stack = []
                self.assertTrue(a._restore_game())
        self.assertEqual(state(a), expected)
        self.assertEqual((a.undo_stack, a.redo_stack), (undo, redo))
        self.assertEqual(a.timer_sec, 74)
        a.timer_lbl.config.assert_called_once_with(text='1:13')
        a.after.assert_called_once_with(1000, a._update_timer)

    def test_missing_or_malformed_session_does_not_change_board(self):
        a = self.app
        before = state(a)
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'session.json'
            with patch.object(sudoku, 'SESSION_PATH', path):
                self.assertFalse(a._restore_game())
                path.write_text('{"version": 1, "difficulty": []}', encoding='utf-8')
                self.assertFalse(a._restore_game())
        self.assertEqual(state(a), before)

    def test_completed_session_does_not_restart_timer(self):
        a = self.app
        a.board = copy.deepcopy(a.solution)
        a.game_difficulty = 'Medium'
        a.timer_sec = 12
        a.timer_lbl = Mock()
        a.after = Mock()
        with TemporaryDirectory() as folder:
            with patch.object(sudoku, 'SESSION_PATH', Path(folder) / 'session.json'):
                a._save_game()
                self.assertTrue(a._restore_game())
        a.after.assert_not_called()
        a.status_lbl.config.assert_called_with(text='Puzzle completed.', fg=sudoku.SEC_FG)


if __name__ == '__main__':
    unittest.main()
