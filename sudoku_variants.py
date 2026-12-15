"""Rules for manually constructed 9x9 variant Sudoku puzzles."""
from dataclasses import dataclass
from itertools import combinations

DIGITS = frozenset(range(1, 10))
LABELS = {
    "arrow": "Arrow", "cage": "Killer cage", "white": "White Kropki dot",
    "black": "Black Kropki dot", "renban": "Renban", "entropy": "Entropic line",
    "whispers": "German whispers", "even": "Even square", "odd": "Odd circle",
}

Cell = tuple[int, int]


def adjacent(a, b, diagonal=False):
    dr, dc = abs(a[0] - b[0]), abs(a[1] - b[1])
    return (max(dr, dc) if diagonal else dr + dc) == 1


@dataclass(frozen=True)
class Clue:
    kind: str
    cells: tuple[Cell, ...]
    total: int | None = None

    def __post_init__(self):
        cells = self.cells
        n = len(cells)
        if self.kind not in LABELS:
            raise ValueError("Unknown clue type.")
        if not cells or not all(0 <= r < 9 and 0 <= c < 9 for r, c in cells):
            raise ValueError("Pick cells on the board.")
        if len(set(cells)) != n:
            raise ValueError("Use each cell at most once per clue.")
        k = self.kind
        if k in ("even", "odd") and n != 1:
            raise ValueError("Pick one cell.")
        if k in ("white", "black") and (n != 2 or not adjacent(*cells)):
            raise ValueError("Pick two cells sharing an edge.")
        if k in ("arrow", "renban", "entropy", "whispers"):
            if n < (3 if k == "entropy" else 2):
                raise ValueError("Pick more cells for this clue.")
            if any(not adjacent(a, b, True) for a, b in zip(cells, cells[1:])):
                raise ValueError("Each step must touch the previous cell or its corner.")
            if (k == "renban" and n > 9) or (k == "arrow" and n > 10):
                raise ValueError("This clue is too long.")
        if k == "cage":
            if n > 9 or self.total not in {
                sum(digits) for digits in combinations(sorted(DIGITS), n)
            }:
                raise ValueError("The cage sum is impossible for that many distinct digits.")
            reached = {cells[0]}
            while True:
                expanded = reached | {c for c in cells if any(adjacent(c, p) for p in reached)}
                if expanded == reached:
                    break
                reached = expanded
            if len(reached) != n:
                raise ValueError("Cage cells must form one edge-connected area.")

    def accepts(self, board):
        """False means the known digits already break this individual clue."""
        values = [board[r][c] for r, c in self.cells]
        known = [x for x in values if x]
        k = self.kind
        if k in ("even", "odd"):
            return not known or known[0] % 2 == (k == "odd")
        if k == "white":
            return len(known) < 2 or abs(values[0] - values[1]) == 1
        if k == "black":
            return len(known) < 2 or max(values) == 2 * min(values)
        if k == "whispers":
            return all(not a or not b or abs(a-b) >= 5
                       for a, b in zip(values, values[1:]))
        if k == "entropy":
            for i in range(len(values) - 2):
                groups = {(x-1)//3 for x in values[i:i+3] if x}
                if len(groups) < sum(bool(x) for x in values[i:i+3]):
                    return False
            return True
        if k == "renban":
            n = len(values)
            return len(set(known)) == len(known) and any(
                all(start <= d < start+n for d in known)
                for start in range(1, 11-n))
        if k == "arrow":
            bulb, *shaft = values
            remaining = shaft.count(0)
            minimum = sum(shaft) + remaining
            maximum = sum(shaft) + 9*remaining
            return minimum <= (bulb or 9) and (not bulb or bulb <= maximum)
        remaining = len(values) - len(known)
        return len(set(known)) == len(known) and any(
            sum(extra) == self.total - sum(known)
            for extra in combinations(sorted(DIGITS - set(known)), remaining))


def violations(board, clues=()):
    """Return cells at odds with classic Sudoku or explicitly drawn clues."""
    groups = [[(r,c) for c in range(9)] for r in range(9)]
    groups += [[(r,c) for r in range(9)] for c in range(9)]
    groups += [[(r,c) for r in range(br,br+3) for c in range(bc,bc+3)]
               for br in (0,3,6) for bc in (0,3,6)]
    errors = set()
    for group in groups:
        by_digit = {}
        for r,c in group:
            digit = board[r][c]
            if digit:
                by_digit.setdefault(digit, []).append((r,c))
        errors.update(cell for cells in by_digit.values() if len(cells) > 1 for cell in cells)
    for clue in clues:
        if not clue.accepts(board):
            errors.update(clue.cells)
    return errors

def invalid_pencil_marks(board, notes, clues=()):
    """Return {cell: rejected digits}, derived without changing board or notes.

    Only currently consistent clues are used for candidate feedback. An
    already-broken clue belongs in Check, not in every affected note.
    """
    affected = {}
    for clue in clues:
        if clue.accepts(board):
            for cell in clue.cells:
                if cell in notes:
                    affected.setdefault(cell, []).append(clue)
    rejected = {}
    trial = [row[:] for row in board]
    for (r, c), digits in notes.items():
        if board[r][c]:
            continue
        br, bc = 3 * (r // 3), 3 * (c // 3)
        blocked = set(board[r]) | {row[c] for row in board}
        blocked.update(board[i][j] for i in range(br, br+3)
                       for j in range(bc, bc+3))
        applicable = affected.get((r, c), ())
        invalid = set()
        for digit in digits:
            if digit in blocked:
                invalid.add(digit)
            elif applicable:
                trial[r][c] = digit
                if any(not clue.accepts(trial) for clue in applicable):
                    invalid.add(digit)
        trial[r][c] = 0
        if invalid:
            rejected[(r, c)] = invalid
    return rejected
