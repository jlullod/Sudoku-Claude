import unittest

from sudoku_variants import Clue, invalid_pencil_marks, violations


def grid(cells, values):
    board = [[0]*9 for _ in range(9)]
    for (r,c), value in zip(cells, values):
        board[r][c] = value
    return board


class VariantRulesTests(unittest.TestCase):
    def expect(self, kind, values, expected, total=None):
        cells = tuple((0,c) for c in range(len(values)))
        clue = Clue(kind, cells, total)
        self.assertEqual(clue.accepts(grid(cells, values)), expected, (kind, values))

    def test_arrows(self):
        for values, expected in [([6, 4, 2], True), ([6, 4, 3], False),
                                 ([6, 4, 0], True), ([0, 6, 4], False),
                                 ([3, 3, 0], False), ([4, 2, 2], True)]:
            self.expect("arrow", values, expected)

    def test_killer_cages(self):
        for values, expected in [([1, 2, 4], True), ([1, 2, 3], False),
                                 ([2, 2, 3], False), ([1, 0, 0], True),
                                 ([6, 0, 0], False)]:
            self.expect("cage", values, expected, total=7)

    def test_white_dots(self):
        self.expect("white", [6, 5], True)
        self.expect("white", [6, 4], False)
        self.expect("white", [6, 0], True)
        self.expect("white", [1, 2], True)

    def test_black_dots(self):
        self.expect("black", [8, 4], True)
        self.expect("black", [8, 5], False)
        self.expect("black", [1, 2], True)

    def test_renban_unordered_no_repeats(self):
        self.expect("renban", [5, 3, 4], True)
        self.expect("renban", [5, 3, 3], False)
        self.expect("renban", [7, 0, 3], False)
        self.expect("renban", [5, 0, 3], True)

    def test_entropy_checks_every_rolling_triple(self):
        self.expect("entropy", [1, 4, 9, 2, 5, 8], True)
        self.expect("entropy", [1, 4, 9, 5], False)
        self.expect("entropy", [1, 0, 2], False)
        self.expect("entropy", [1, 0, 8], True)

    def test_german_whispers_minimum_gap(self):
        self.expect("whispers", [1, 6, 1, 7], True)
        self.expect("whispers", [1, 6, 2], False)
        self.expect("whispers", [1, 0, 2], True)

    def test_parity(self):
        self.expect("even", [8], True)
        self.expect("even", [7], False)
        self.expect("odd", [9], True)
        self.expect("odd", [8], False)
        self.expect("odd", [0], True)

    def test_invalid_clue_shapes(self):
        for kind, cells, total in [("white", ((0,0),(1,1)), None),
                                   ("renban", ((0,0),(0,2)), None),
                                   ("cage", ((0,0),(0,2)), 7),
                                   ("cage", ((0,0),(0,1)), 2),
                                   ("arrow", ((0,0),(0,0)), None),
                                   ("entropy", ((0,0),(0,1)), None)]:
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                Clue(kind, cells, total)

    def test_combined_rules_no_negative_kropki_constraint(self):
        cells = ((0,0),(0,1),(1,0),(1,1))
        board = grid(cells, [1,2,3,4])
        self.assertEqual(violations(board), set())
        clues = [Clue("black", cells[:2]), Clue("odd", (cells[2],)),
                 Clue("even", (cells[3],))]
        self.assertEqual(violations(board, clues), set())
        board[1][1] = 3
        self.assertEqual(violations(board, clues), {cells[2], cells[3]})

    def test_valid_complete_classic_board_with_variants(self):
        board = [[(3*r + r//3 + c) % 9 + 1 for c in range(9)] for r in range(9)]
        clues = [Clue("black", ((0,0),(0,1))), Clue("cage", ((0,2),(0,3)), 7),
                 Clue("arrow", ((0,4),(0,3),(1,2))), Clue("even", ((0,1),))]
        self.assertEqual(violations(board, clues[:2] + clues[3:]), set())
        self.assertTrue(violations(board, clues))

    def test_pencil_marks_check_row_column_box_without_erasing(self):
        board = grid(((4,0),(0,4),(3,3),(8,8)), [2,3,4,8])
        notes = {(4,4): frozenset((2,3,4,5,8))}
        self.assertEqual(invalid_pencil_marks(board, notes), {(4,4): {2,3,4}})
        self.assertEqual(notes[(4,4)], {2,3,4,5,8})
        self.assertEqual(board[4][4], 0)
        board[4][0] = 0
        self.assertEqual(invalid_pencil_marks(board, notes), {(4,4): {3,4}})

    def test_pencil_marks_check_variant_clues_without_mutating_board(self):
        board = grid(((0,0),(1,3)), [5,2])
        notes = {(0,1): {4,6,8}, (1,4): {2,5,6}, (8,8): {2,3}}
        clues = [Clue("white", ((0,0),(0,1))),
                 Clue("cage", ((1,3),(1,4)), 7),
                 Clue("odd", ((8,8),))]
        self.assertEqual(invalid_pencil_marks(board, notes, clues),
                         {(0,1): {8}, (1,4): {2,6}, (8,8): {2}})
        self.assertEqual(board, grid(((0,0),(1,3)), [5,2]))

    def test_already_broken_clue_does_not_reject_every_note(self):
        board = grid(((0,0),(0,1)), [1,2])
        clue = Clue("whispers", ((0,0),(0,1),(0,2)))
        self.assertFalse(clue.accepts(board))
        self.assertEqual(invalid_pencil_marks(board, {(0,2): {3,9}}, [clue]), {})
