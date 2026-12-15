import tkinter as tk
from tkinter import messagebox
import random
import time
import copy
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from sudoku_variants import Clue, invalid_pencil_marks, violations
from variant_editor import ClueEditor

SESSION_PATH = Path.home() / '.sudoku-claude' / 'session.json'

# ─── Sudoku Logic ─────────────────────────────────────────────────────────────

def is_valid(grid, row, col, num):
    if num in grid[row]:
        return False
    if num in [grid[r][col] for r in range(9)]:
        return False
    br, bc = (row // 3) * 3, (col // 3) * 3
    for r in range(br, br + 3):
        for c in range(bc, bc + 3):
            if grid[r][c] == num:
                return False
    return True

def fill_grid(grid):
    for r in range(9):
        for c in range(9):
            if grid[r][c] == 0:
                nums = list(range(1, 10))
                random.shuffle(nums)
                for n in nums:
                    if is_valid(grid, r, c, n):
                        grid[r][c] = n
                        if fill_grid(grid):
                            return True
                        grid[r][c] = 0
                return False
    return True

def solve_grid(grid):
    for r in range(9):
        for c in range(9):
            if grid[r][c] == 0:
                for n in range(1, 10):
                    if is_valid(grid, r, c, n):
                        grid[r][c] = n
                        if solve_grid(grid):
                            return True
                        grid[r][c] = 0
                return False
    return True

def count_solutions(grid, limit=2):
    count = [0]
    def _solve(g):
        for r in range(9):
            for c in range(9):
                if g[r][c] == 0:
                    for n in range(1, 10):
                        if is_valid(g, r, c, n):
                            g[r][c] = n
                            _solve(g)
                            g[r][c] = 0
                            if count[0] >= limit:
                                return
                    return
        count[0] += 1
    _solve([row[:] for row in grid])
    return count[0]

def make_puzzle(difficulty):
    """Generate a full solution, then remove cells."""
    removes = {"Easy": 36, "Medium": 46, "Hard": 52, "Expert": 58}
    grid = [[0] * 9 for _ in range(9)]
    fill_grid(grid)
    solution = [row[:] for row in grid]

    cells = list(range(81))
    random.shuffle(cells)
    removed = 0
    target = removes[difficulty]

    for idx in cells:
        if removed >= target:
            break
        r, c = idx // 9, idx % 9
        backup = grid[r][c]
        grid[r][c] = 0
        if count_solutions(grid) == 1:
            removed += 1
        else:
            grid[r][c] = backup

    return grid, solution


# ─── App ──────────────────────────────────────────────────────────────────────

CELL = 56          # cell pixel size
GAP = 1            # thin gap
THICK = 3          # thick box border
PAD = 8            # padding around grid

BG        = "#1a1a2e"
GRID_BG   = "#16213e"
CELL_BG   = "#1a1a2e"
SEL_BG    = "#1a5cb8"
HIGH_BG   = "#1e3a5f"
SAME_BG   = "#1e3a5f"
GIVEN_FG  = "#e2b96f"
USER_FG   = "#a8d8ea"
ERROR_FG  = "#ff6b6b"
ERROR_BG  = "#3a1a1a"
NOTES_FG  = "#7a9abf"
ACCENT    = "#e2b96f"
BTN_BG    = "#e2b96f"
BTN_FG    = "#1a1a2e"
SEC_BG    = "#16213e"
SEC_FG    = "#a8d8ea"
# Annotation colors: dark cell backgrounds and matching bright pencil marks.
ANNOTATION_COLORS = {
    "Green":  ("#285345", "#94e2b5"),
    "Blue":   ("#284b70", "#9bcfff"),
    "Yellow": ("#5c4b25", "#ffe08a"),
    "Pink":   ("#623e56", "#ffb3d9"),
    "Purple": ("#4e406a", "#d6baff"),
    "Orange": ("#68422d", "#ffb486"),
}



class SudokuApp(ClueEditor, tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Sudoku")
        self.resizable(False, False)
        self.configure(bg=BG)

        # State
        self.puzzle        = [[0]*9 for _ in range(9)]
        self.solution      = [[0]*9 for _ in range(9)]
        self.board         = [[0]*9 for _ in range(9)]
        self.corner_marks  = [[set() for _ in range(9)] for _ in range(9)]
        self.center_marks  = [[set() for _ in range(9)] for _ in range(9)]
        self._reset_annotations()
        self.selected      = set()  # Set of (r, c) tuples
        self.last_selected = None   # For shift-click range selection
        self.input_mode    = "normal"   # "normal" | "corner" | "center"
        self.timer_sec       = 0
        self._timer_job      = None
        self.undo_stack      = []
        self.redo_stack      = []
        self._drag_active    = False
        self._drag_additive  = False
        self._drag_last_cell = None

        self.clues = ()
        self._live_note_feedback = True
        self._build_ui()
        self.protocol('WM_DELETE_WINDOW', self._close_game)
        if not self._restore_game():
            self.new_game()

    # ─── UI Construction ───────────────────────────────────────────────────

    def _build_ui(self):
        outer = tk.Frame(self, bg=BG, padx=20, pady=16)
        outer.pack()

        # Title
        tk.Label(outer, text="S U D O K U", bg=BG, fg=ACCENT,
                 font=("Segoe UI", 22, "bold")).pack()

        # Top bar
        topbar = tk.Frame(outer, bg=BG)
        topbar.pack(pady=(8, 12))

        self.timer_lbl = tk.Label(topbar, text="0:00", bg=BG, fg="#a8d8ea",
                                  font=("Segoe UI", 14, "bold"), width=5)
        self.timer_lbl.pack(side=tk.LEFT, padx=6)

        self.diff_var = tk.StringVar(value="Medium")
        diff_menu = tk.OptionMenu(topbar, self.diff_var, "Easy", "Medium", "Hard", "Expert")
        diff_menu.config(bg=GRID_BG, fg="#e0e0e0", activebackground=SEL_BG,
                         activeforeground="#e0e0e0", highlightthickness=0,
                         font=("Segoe UI", 10), relief="flat", bd=0)
        diff_menu["menu"].config(bg=GRID_BG, fg="#e0e0e0", activebackground=SEL_BG)
        diff_menu.pack(side=tk.LEFT, padx=6)

        for text, cmd in [("New Game", self.new_game),
                          ("Check",    self.check_solution),
                          ("Solve",    self.solve_puzzle)]:
            is_sec = text != "New Game"
            tk.Button(topbar, text=text, command=cmd,
                      bg=SEC_BG if is_sec else BTN_BG,
                      fg=SEC_FG if is_sec else BTN_FG,
                      activebackground=HIGH_BG if is_sec else "#f0c97a",
                      font=("Segoe UI", 10, "bold"),
                      relief="flat", padx=12, pady=4, cursor="hand2"
                      ).pack(side=tk.LEFT, padx=4)

        self._build_clue_tools(outer, topbar)

        # Grid canvas
        size = CELL * 9 + GAP * 8 + THICK * 2 + PAD * 2
        self.canvas = tk.Canvas(outer, width=size, height=size,
                                bg=GRID_BG, highlightthickness=2,
                                highlightbackground=ACCENT)
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.bind("<KeyPress>", self._on_key)
        self._drag_active = False

        # Numpad
        numpad = tk.Frame(outer, bg=BG)
        numpad.pack(pady=(12, 0))
        self.num_btns = {}
        for n in range(1, 10):
            btn = tk.Button(numpad, text=str(n), width=4, height=2,
                            command=lambda x=n: self.input_number(x),
                            bg=GRID_BG, fg="#e0e0e0",
                            activebackground=SEL_BG, activeforeground="#e0e0e0",
                            font=("Segoe UI", 12, "bold"),
                            relief="flat", cursor="hand2")
            btn.grid(row=0, column=n-1, padx=2, pady=2)
            self.num_btns[n] = btn

        tk.Button(numpad, text="Erase", width=4, height=2,
                  command=lambda: self.input_number(0),
                  bg=GRID_BG, fg="#ff9999",
                  activebackground=SEL_BG, font=("Segoe UI", 9, "bold"),
                  relief="flat", cursor="hand2"
                  ).grid(row=1, column=0, columnspan=2, padx=2, pady=2, sticky="ew")

        # Corner mark button (Snyder notation) — keyboard shortcut C
        self.corner_btn = tk.Button(numpad, text="Corner [C]", width=7, height=2,
                                    command=lambda: self.set_mode("corner"),
                                    bg=GRID_BG, fg=SEC_FG,
                                    activebackground=SEL_BG, font=("Segoe UI", 9, "bold"),
                                    relief="flat", cursor="hand2")
        self.corner_btn.grid(row=1, column=2, columnspan=3, padx=2, pady=2, sticky="ew")

        # Center mark button — keyboard shortcut M
        self.center_btn = tk.Button(numpad, text="Center [M]", width=7, height=2,
                                    command=lambda: self.set_mode("center"),
                                    bg=GRID_BG, fg=SEC_FG,
                                    activebackground=SEL_BG, font=("Segoe UI", 9, "bold"),
                                    relief="flat", cursor="hand2")
        self.center_btn.grid(row=1, column=5, columnspan=3, padx=2, pady=2, sticky="ew")

        # Coloring controls. Color buttons apply to the current selection.
        colorbar = tk.Frame(outer, bg=BG)
        colorbar.pack(pady=(8, 0))
        tk.Label(colorbar, text="Cell color:", bg=BG, fg=SEC_FG,
                 font=("Segoe UI", 10, "bold")).pack(side=tk.LEFT, padx=4)
        # Saved legacy candidate colors are accepted, but only cells are editable.
        self.color_scope = tk.StringVar(value="Cell")
        self.color_digit = tk.StringVar(value="1")

        palette = tk.Frame(outer, bg=BG)
        palette.pack(pady=(4, 0))
        for name, (dark, light) in ANNOTATION_COLORS.items():
            tk.Button(palette, text=name, command=lambda x=name: self.apply_color(x),
                      bg=dark, fg=light, activebackground=dark,
                      activeforeground=light, relief="flat", padx=6,
                      font=("Segoe UI", 9, "bold"), cursor="hand2"
                      ).pack(side=tk.LEFT, padx=2)
        for text, cmd in [("Clear", lambda: self.apply_color(None)),
                          ("Clear all", self.clear_all_colors)]:
            tk.Button(palette, text=text, command=cmd, bg=GRID_BG, fg=SEC_FG,
                      activebackground=HIGH_BG, activeforeground=SEC_FG,
                      relief="flat", padx=6, font=("Segoe UI", 9),
                      cursor="hand2").pack(side=tk.LEFT, padx=2)

        # Status bar
        self.status_lbl = tk.Label(outer, text="", bg=BG, fg=SEC_FG,
                                   font=("Segoe UI", 10))
        self.status_lbl.pack(pady=(8, 0))

        # Undo / Redo buttons
        undo_bar = tk.Frame(outer, bg=BG)
        undo_bar.pack(pady=(6, 4))
        self.undo_btn = tk.Button(undo_bar, text="⟵ Undo", width=8, height=1,
                                  command=self.undo,
                                  bg=GRID_BG, fg=SEC_FG,
                                  activebackground=SEL_BG, activeforeground="#e0e0e0",
                                  font=("Segoe UI", 10, "bold"),
                                  relief="flat", cursor="hand2")
        self.undo_btn.pack(side=tk.LEFT, padx=6)
        self.redo_btn = tk.Button(undo_bar, text="Redo ⟶", width=8, height=1,
                                  command=self.redo,
                                  bg=GRID_BG, fg=SEC_FG,
                                  activebackground=SEL_BG, activeforeground="#e0e0e0",
                                  font=("Segoe UI", 10, "bold"),
                                  relief="flat", cursor="hand2")
        self.redo_btn.pack(side=tk.LEFT, padx=6)

    # ─── Cell geometry ─────────────────────────────────────────────────────

    def _cell_rect(self, r, c):
        """Return (x0, y0, x1, y1) pixel coords of a cell."""
        x = PAD + c * (CELL + GAP) + (c // 3) * (THICK - GAP)
        y = PAD + r * (CELL + GAP) + (r // 3) * (THICK - GAP)
        return x, y, x + CELL, y + CELL

    def _click_to_cell(self, px, py):
        for r in range(9):
            for c in range(9):
                x0, y0, x1, y1 = self._cell_rect(r, c)
                if x0 <= px <= x1 and y0 <= py <= y1:
                    return r, c
        return None, None

    # ─── Drawing ───────────────────────────────────────────────────────────

    def _redraw(self):
        self.canvas.delete("all")
        board = self.draft_givens if self.editing_clues else self.board
        givens = board if self.editing_clues else self.puzzle
        clues = self.draft_clues if self.editing_clues else self.clues
        invalid_digits = (violations(board, clues)
                          if self.editing_clues or self.solution is None else set())
        notes = {(r,c): self.corner_marks[r][c] | self.center_marks[r][c]
                 for r in range(9) for c in range(9)
                 if not self.editing_clues and (self.corner_marks[r][c] or self.center_marks[r][c])}
        self._invalid_notes = invalid_pencil_marks(board, notes, clues)

        # Draw box borders
        for box_r in range(3):
            for box_c in range(3):
                r0, c0 = box_r * 3, box_c * 3
                r1, c1 = r0 + 2, c0 + 2
                bx0, by0, _, _ = self._cell_rect(r0, c0)
                _, _, bx1, by1 = self._cell_rect(r1, c1)
                self.canvas.create_rectangle(
                    bx0 - THICK, by0 - THICK, bx1 + THICK, by1 + THICK,
                    outline=ACCENT, width=2
                )

        sel_vals = [board[r][c] for r, c in self.selected if board[r][c]]
        sel_val = sel_vals[0] if sel_vals else 0

        for r in range(9):
            for c in range(9):
                x0, y0, x1, y1 = self._cell_rect(r, c)
                val = board[r][c]

                # Background
                is_selected = (r, c) in self.selected or (self.editing_clues and (r,c) in self.clue_path)
                if is_selected:
                    bg = SEL_BG
                elif self.selected and self._is_highlighted(r, c):
                    bg = HIGH_BG
                else:
                    bg = CELL_BG

                # Same-number highlight
                if sel_val and val == sel_val and not is_selected:
                    bg = SAME_BG

                # Manual annotations override peer/number shading. The
                # selection border and error feedback remain visible.
                cell_color = None if self.editing_clues else self.cell_colors[r][c]
                if cell_color:
                    bg = ANNOTATION_COLORS[cell_color][0]

                # Error
                is_error = bool(val and ((r,c) in invalid_digits or
                    (not self.editing_clues and self.solution is not None
                     and not givens[r][c] and val != self.solution[r][c])))
                if is_error:
                    bg = ERROR_BG

                self.canvas.create_rectangle(x0, y0, x1, y1,
                                             fill=bg, outline="", width=0)
                if is_selected:
                    self.canvas.create_rectangle(x0 + 1, y0 + 1, x1 - 1, y1 - 1,
                                                 fill="", outline="#5ba3f5", width=2)

                if is_error and cell_color:
                    # Preserve a small annotation marker even on error cells.
                    self.canvas.create_rectangle(
                        x0 + 4, y1 - 7, x0 + 14, y1 - 4,
                        fill=ANNOTATION_COLORS[cell_color][1], outline="")

        # Draw thin grid lines
        for r in range(9):
            for c in range(9):
                x0, y0, x1, y1 = self._cell_rect(r, c)
                self.canvas.create_rectangle(x0 - 1, y0 - 1, x1 + 1, y1 + 1,
                                             outline="#0f3460", width=1)

        self._draw_clue_overlay(clues)
        for r in range(9):
            for c in range(9):
                x0, y0, x1, y1 = self._cell_rect(r, c)
                val = board[r][c]
                if val:
                    is_error = ((r,c) in invalid_digits or
                        (not self.editing_clues and self.solution is not None
                         and not givens[r][c] and val != self.solution[r][c]))
                    fg = ERROR_FG if is_error else (GIVEN_FG if givens[r][c] else USER_FG)
                    self.canvas.create_text((x0+x1)//2, (y0+y1)//2, text=str(val),
                                            fill=fg, font=("Segoe UI", 18, "bold"))
                elif not self.editing_clues:
                    self._draw_corner_marks(r, c, x0, y0, x1, y1)
                    self._draw_center_marks(r, c, x0, y0, x1, y1)

    def _draw_corner_marks(self, r, c, x0, y0, x1, y1):
        """Corner (Snyder) marks: each digit occupies its fixed position in the cell's
        3x3 sub-grid. When center marks are also present the 3 rows are compressed
        into the top 58% of the cell so they don't overlap."""
        marks = self.corner_marks[r][c]
        if not marks:
            return
        has_center = bool(self.center_marks[r][c])
        sub_w = (x1 - x0) / 3
        cell_h = y1 - y0
        available_h = cell_h * 0.58 if has_center else cell_h
        sub_h = available_h / 3
        font_size = 7 if has_center else 8
        for n in range(1, 10):
            if n not in marks:
                continue
            gr, gc = (n - 1) // 3, (n - 1) % 3
            nx = x0 + gc * sub_w + sub_w / 2
            ny = y0 + gr * sub_h + sub_h / 2
            self.canvas.create_text(
                nx, ny, text=str(n),
                fill=self._candidate_fg(r, c, n, GIVEN_FG),
                font=("Segoe UI", font_size, "bold"))

    def _draw_center_marks(self, r, c, x0, y0, x1, y1):
        """Center marks: all digits packed together in the middle of the cell.
        When corner marks are also present they shift to the lower portion."""
        marks = self.center_marks[r][c]
        if not marks:
            return
        has_corner = bool(self.corner_marks[r][c])
        cx = (x0 + x1) // 2
        cell_h = y1 - y0
        # Shift center-mark anchor down when sharing the cell with corner marks
        cy = int(y0 + cell_h * (0.78 if has_corner else 0.5))
        sorted_nums = sorted(marks)
        row_gap = 6 if not has_corner else 5
        if len(sorted_nums) <= 5:
            lines = [(sorted_nums, cy)]
        else:
            mid = (len(sorted_nums) + 1) // 2
            lines = [(sorted_nums[:mid], cy - row_gap),
                     (sorted_nums[mid:], cy + row_gap)]
        # Draw each digit separately so invalid notes can turn red.
        for digits, y in lines:
            for i, n in enumerate(digits):
                x = cx + (i - (len(digits) - 1) / 2) * 9
                self.canvas.create_text(
                    x, y, text=str(n), fill=self._candidate_fg(r, c, n, USER_FG),
                    font=("Segoe UI", 9, "bold"))

    def _candidate_fg(self, r, c, digit, default):
        if self.__dict__.get("_live_note_feedback", False):
            return "#ff858c" if digit in self._invalid_notes.get((r, c), ()) else default
        color = self.candidate_colors[r][c].get(digit)
        return ANNOTATION_COLORS[color][1] if color else default

    def _is_highlighted(self, r, c):
        if not self.selected:
            return False
        for sr, sc in self.selected:
            if (r == sr or c == sc or
                (r // 3 == sr // 3 and c // 3 == sc // 3)):
                return True
        return False

    # ─── Game logic ────────────────────────────────────────────────────────

    def new_game(self):
        if self.editing_clues:
            self.status_lbl.config(text="Apply or cancel clue editing before starting a new game.")
            return
        self.clues = ()
        self.status_lbl.config(text="Generating puzzle…")
        self.update()
        diff = self.diff_var.get()
        self.game_difficulty = diff
        self.puzzle, self.solution = make_puzzle(diff)
        self.board         = [row[:] for row in self.puzzle]
        self.corner_marks  = [[set() for _ in range(9)] for _ in range(9)]
        self.center_marks  = [[set() for _ in range(9)] for _ in range(9)]
        self._reset_annotations()
        self.selected      = set()
        self.last_selected = None
        self.undo_stack    = []
        self.redo_stack    = []
        self.set_mode("normal", redraw=False)
        self._reset_timer()
        self.status_lbl.config(text="")
        self._update_num_btns()
        self._redraw()

    def _update_num_btns(self):
        """Gray out numpad buttons for digits already placed 9 times."""
        counts = {n: 0 for n in range(1, 10)}
        for row in self.board:
            for val in row:
                if val in counts:
                    counts[val] += 1
        for n, btn in self.num_btns.items():
            if counts[n] >= 9:
                btn.config(fg="#555577", activeforeground="#555577", cursor="")
            else:
                btn.config(fg="#e0e0e0", activeforeground="#e0e0e0", cursor="hand2")

    # ─── Color annotations ─────────────────────────────────────────────────

    def _reset_annotations(self):
        self.cell_colors = [[None for _ in range(9)] for _ in range(9)]
        self.candidate_colors = [[{} for _ in range(9)] for _ in range(9)]

    def _update_color_controls(self, _value=None):
        self.color_digit_menu.config(
            state="normal" if self.color_scope.get() == "Candidate" else "disabled")

    def apply_color(self, color):
        if self.editing_clues:
            return
        """Apply a color (or None to clear) to selected cells or marked digits."""
        if color is not None and color not in ANNOTATION_COLORS:
            return
        if self.color_scope.get() == "Cell":
            targets = [(r, c) for r, c in self.selected
                       if self.cell_colors[r][c] != color]
            if not targets:
                return
            self._snapshot()
            for r, c in targets:
                self.cell_colors[r][c] = color
        else:
            digit = int(self.color_digit.get())
            targets = [(r, c) for r, c in self.selected
                       if self.board[r][c] == 0
                       and digit in (self.corner_marks[r][c] | self.center_marks[r][c])
                       and self.candidate_colors[r][c].get(digit) != color]
            if not targets:
                return
            self._snapshot()
            for r, c in targets:
                if color is None:
                    self.candidate_colors[r][c].pop(digit, None)
                else:
                    self.candidate_colors[r][c][digit] = color
        self._redraw()

    def clear_all_colors(self):
        if self.editing_clues:
            return
        if not (any(color for row in self.cell_colors for color in row)
                or any(colors for row in self.candidate_colors for colors in row)):
            return
        self._snapshot()
        self._reset_annotations()
        self._redraw()

    def _prune_candidate_colors(self):
        """Remove annotations for erased, eliminated or filled candidates."""
        for r in range(9):
            for c in range(9):
                if self.board[r][c]:
                    self.candidate_colors[r][c].clear()
                else:
                    marks = self.corner_marks[r][c] | self.center_marks[r][c]
                    for n in list(self.candidate_colors[r][c]):
                        if n not in marks:
                            del self.candidate_colors[r][c][n]

    def _snapshot(self):
        """Push current board/marks state onto the undo stack."""
        self.undo_stack.append((
            copy.deepcopy(self.board),
            copy.deepcopy(self.corner_marks),
            copy.deepcopy(self.center_marks),
            copy.deepcopy(self.cell_colors),
            copy.deepcopy(self.candidate_colors),
        ))
        self.redo_stack.clear()

    def undo(self):
        if self.editing_clues:
            return
        if not self.undo_stack:
            return
        was_solved = self._is_complete()
        self.redo_stack.append((
            copy.deepcopy(self.board),
            copy.deepcopy(self.corner_marks),
            copy.deepcopy(self.center_marks),
            copy.deepcopy(self.cell_colors),
            copy.deepcopy(self.candidate_colors),
        ))
        (self.board, self.corner_marks, self.center_marks,
         self.cell_colors, self.candidate_colors) = self.undo_stack.pop()
        self._sync_history_completion(was_solved)
        self._update_num_btns()
        self._redraw()

    def redo(self):
        if self.editing_clues:
            return
        if not self.redo_stack:
            return
        was_solved = self._is_complete()
        self.undo_stack.append((
            copy.deepcopy(self.board),
            copy.deepcopy(self.corner_marks),
            copy.deepcopy(self.center_marks),
            copy.deepcopy(self.cell_colors),
            copy.deepcopy(self.candidate_colors),
        ))
        (self.board, self.corner_marks, self.center_marks,
         self.cell_colors, self.candidate_colors) = self.redo_stack.pop()
        self._sync_history_completion(was_solved)
        self._update_num_btns()
        self._redraw()

    def _sync_history_completion(self, was_solved):
        """Keep timer and completion status consistent across history changes."""
        is_solved = self._is_complete()
        if is_solved and not was_solved:
            self._stop_timer()
            self.status_lbl.config(text="Puzzle completed.", fg=SEC_FG)
        elif was_solved and not is_solved:
            self.status_lbl.config(text="", fg=SEC_FG)
            if self._timer_job is None:
                self._update_timer()

    def input_number(self, n):
        if self.editing_clues:
            if self.clue_tool.get() == "Given digits" and self.last_selected:
                r,c = self.last_selected
                self.draft_givens[r][c] = n
                self._redraw()
            return
        if not self.selected:
            return
        self._snapshot()

        for r, c in self.selected:
            if self.puzzle[r][c] != 0:
                continue
            if n == 0:
                # Erase: clear digit and all marks on this cell
                self.board[r][c] = 0
                self.corner_marks[r][c].clear()
                self.center_marks[r][c].clear()
            elif self.input_mode == "corner":
                if self.board[r][c] != 0:
                    continue
                self.corner_marks[r][c].symmetric_difference_update({n})
            elif self.input_mode == "center":
                if self.board[r][c] != 0:
                    continue
                self.center_marks[r][c].symmetric_difference_update({n})
            else:
                self.board[r][c] = n
                self.corner_marks[r][c].clear()
                self.center_marks[r][c].clear()
                if not self.__dict__.get('_live_note_feedback', False):
                    self._clear_related_marks(r, c, n)
        self._prune_candidate_colors()
        self._update_num_btns()
        self._redraw()
        self._check_win()

    def _clear_related_marks(self, row, col, num):
        """When a digit is placed, remove that digit's pencil marks in its row/col/box."""
        br, bc = (row // 3) * 3, (col // 3) * 3
        for i in range(9):
            self.corner_marks[row][i].discard(num)
            self.center_marks[row][i].discard(num)
            self.corner_marks[i][col].discard(num)
            self.center_marks[i][col].discard(num)
        for r in range(br, br + 3):
            for c in range(bc, bc + 3):
                self.corner_marks[r][c].discard(num)
                self.center_marks[r][c].discard(num)

    def set_mode(self, mode, redraw=True):
        if self.editing_clues:
            return
        """Switch input mode: 'normal', 'corner', or 'center'."""
        # Toggle off if already active
        if self.input_mode == mode and mode != "normal":
            mode = "normal"
        self.input_mode = mode
        # Update button appearances
        active_bg   = "#1e3a5f"
        inactive_bg = GRID_BG
        corner_active = (mode == "corner")
        center_active = (mode == "center")
        self.corner_btn.config(
            bg=active_bg if corner_active else inactive_bg,
            fg=ACCENT    if corner_active else SEC_FG)
        self.center_btn.config(
            bg=active_bg if center_active else inactive_bg,
            fg=ACCENT    if center_active else SEC_FG)
        if redraw:
            self._redraw()

    def _is_complete(self):
        return (self.board == self.solution if self.solution is not None else
                all(all(row) for row in self.board) and not violations(self.board, self.clues))

    def check_solution(self):
        if self.editing_clues:
            return
        if self.solution is None:
            if violations(self.board, self.clues):
                self.status_lbl.config(text="Highlighted cells break a rule.", fg="#ff9999")
            elif self._is_complete():
                self.status_lbl.config(text="Solved: all rules satisfied.", fg=SEC_FG)
            else:
                self.status_lbl.config(text="No rule conflicts found so far.", fg=SEC_FG)
            self._redraw()
            return
        has_errors = False
        is_complete = True
        for r in range(9):
            for c in range(9):
                v = self.board[r][c]
                if v == 0:
                    is_complete = False
                elif self.puzzle[r][c] == 0 and v != self.solution[r][c]:
                    has_errors = True
        if has_errors:
            self.status_lbl.config(text="There are some errors — keep trying!", fg="#ff9999")
        elif not is_complete:
            self.status_lbl.config(text="No errors so far — keep going!", fg=SEC_FG)
        else:
            self._check_win()

    def solve_puzzle(self):
        if self.editing_clues:
            return
        if self.solution is None:
            self.status_lbl.config(text="Auto-solve is not available for custom puzzles.")
            return
        if self.board == self.solution:
            return
        self._snapshot()
        for r in range(9):
            for c in range(9):
                self.board[r][c] = self.solution[r][c]
                self.corner_marks[r][c].clear()
                self.center_marks[r][c].clear()
        self._prune_candidate_colors()
        self._stop_timer()
        self.status_lbl.config(text="Puzzle solved automatically.", fg=SEC_FG)
        self._update_num_btns()
        self._redraw()

    def _check_win(self):
        if not self._is_complete():
            return
        if self.solution is None and self._timer_job is None:
            return
        self._stop_timer()
        m, s = divmod(self.timer_sec, 60)
        time_str = f"{m}m {s}s" if m else f"{s}s"
        messagebox.showinfo("Congratulations!",
                            f"You solved the puzzle!\n\nTime: {time_str}")

    # ─── Timer ─────────────────────────────────────────────────────────────

    @staticmethod
    def _session_matrix(value, decode):
        if not isinstance(value, list) or len(value) != 9 or any(
                not isinstance(row, list) or len(row) != 9 for row in value):
            raise ValueError("Expected a 9 by 9 grid")
        return [[decode(cell) for cell in row] for row in value]

    @staticmethod
    def _session_digit(value, low=0):
        if type(value) is not int or not low <= value <= 9:
            raise ValueError("Invalid digit")
        return value

    @staticmethod
    def _session_color(value):
        if value is not None and value not in ANNOTATION_COLORS:
            raise ValueError("Invalid color")
        return value

    @classmethod
    def _decode_snapshot(cls, snapshot):
        def marks(values):
            if not isinstance(values, list):
                raise ValueError("Invalid pencil marks")
            return {cls._session_digit(v, 1) for v in values}

        def candidate_colors(values):
            if not isinstance(values, dict):
                raise ValueError("Invalid candidate colors")
            return {cls._session_digit(int(k), 1): cls._session_color(v)
                    for k, v in values.items() if v is not None}

        board, corner, center, colors, candidates = snapshot
        return tuple(cls._session_matrix(field, decode) for field, decode in zip(
            (board, corner, center, colors, candidates),
            (cls._session_digit, marks, marks, cls._session_color, candidate_colors)))

    def _save_game(self):
        path = SESSION_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        state = {
            "version": 1,
            "difficulty": self.game_difficulty,
            "puzzle": self.puzzle,
            "solution": self.solution,
            "clues": [{"kind": c.kind, "cells": c.cells, "total": c.total} for c in self.clues],
            "current": (self.board, self.corner_marks, self.center_marks,
                        self.cell_colors, self.candidate_colors),
            "undo": self.undo_stack[-200:],
            "redo": self.redo_stack[-200:],
            "timer": self.timer_sec,
        }
        temp = None
        try:
            with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                    delete=False) as output:
                temp = Path(output.name)
                json.dump(state, output, default=sorted, separators=(',', ':'))
            temp.replace(path)
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)

    def _restore_game(self):
        try:
            with SESSION_PATH.open(encoding='utf-8') as source:
                saved = json.load(source)
            if saved["version"] != 1:
                return False
            difficulty = saved["difficulty"]
            timer = saved["timer"]
            if difficulty not in ("Easy", "Medium", "Hard", "Expert") or (
                    type(timer) is not int or timer < 0):
                return False
            puzzle = self._session_matrix(saved["puzzle"], self._session_digit)
            solution = (None if saved["solution"] is None else
                        self._session_matrix(saved["solution"], lambda n: self._session_digit(n, 1)))
            clues = tuple(Clue(c["kind"], tuple(tuple(cell) for cell in c["cells"]),
                               c.get("total")) for c in saved.get("clues", []))
            if solution is not None and clues:
                return False
            present = self._decode_snapshot(saved["current"])
            undo = [self._decode_snapshot(x) for x in saved["undo"][-200:]]
            redo = [self._decode_snapshot(x) for x in saved["redo"][-200:]]
            if any(puzzle[r][c] and ((solution is not None and puzzle[r][c] != solution[r][c]) or
                   any(x[0][r][c] != puzzle[r][c] for x in [present] + undo + redo))
                   for r in range(9) for c in range(9)):
                return False
        except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError):
            return False

        self.puzzle, self.solution = puzzle, solution
        self.clues = clues
        (self.board, self.corner_marks, self.center_marks,
         self.cell_colors, self.candidate_colors) = present
        self.undo_stack, self.redo_stack = undo, redo
        self.game_difficulty = difficulty
        self.diff_var.set(difficulty)
        self._stop_timer()
        self.timer_sec = timer
        m, s = divmod(max(0, timer - 1), 60)
        self.timer_lbl.config(text=f"{m}:{s:02d}")
        solved = self._is_complete()
        self.status_lbl.config(text="Puzzle completed." if solved else "Game resumed",
                               fg=SEC_FG)
        if not solved:
            self._timer_job = self.after(1000, self._update_timer)
        self._update_num_btns()
        self._redraw()
        return True

    def _close_game(self):
        if self.editing_clues and (self.draft_givens != self.puzzle or
                tuple(self.draft_clues) != self.clues):
            if not messagebox.askyesno("Discard draft edits?",
                    "Apply your clue edits first to save them. Close without applying?",
                    parent=self):
                return
        try:
            self._save_game()
        except OSError:
            if not messagebox.askyesno("Could not save",
                                       "Could not save your Sudoku. Close anyway?",
                                       parent=self):
                return
        self._stop_timer()
        self.destroy()

    def _stop_timer(self):
        if self._timer_job is not None:
            self.after_cancel(self._timer_job)
            self._timer_job = None

    def _reset_timer(self):
        self._stop_timer()
        self.timer_sec = 0
        self._update_timer()

    def _update_timer(self):
        m, s = divmod(self.timer_sec, 60)
        self.timer_lbl.config(text=f"{m}:{s:02d}")
        self.timer_sec += 1
        self._timer_job = self.after(1000, self._update_timer)

    # ─── Events ────────────────────────────────────────────────────────────

    def _on_click(self, event):
        r, c = self._click_to_cell(event.x, event.y)
        if r is None:
            self._drag_active = False
            return

        cell = (r, c)
        if self.editing_clues:
            self._clue_click(cell)
            return
        is_ctrl  = event.state & 0x4
        is_shift = event.state & 0x1

        if is_shift and self.last_selected:
            # Shift+click: rectangular range selection
            self._drag_active = False
            self.selected.clear()
            start_r = min(self.last_selected[0], r)
            end_r   = max(self.last_selected[0], r)
            start_c = min(self.last_selected[1], c)
            end_c   = max(self.last_selected[1], c)
            for row in range(start_r, end_r + 1):
                for col in range(start_c, end_c + 1):
                    self.selected.add((row, col))
        elif is_ctrl:
            # Ctrl+click: toggle cell, keep rest; drag will ADD more
            self._drag_active = True
            self._drag_additive = True
            if cell in self.selected:
                self.selected.remove(cell)
            else:
                self.selected.add(cell)
        else:
            # Plain click: start fresh drag selection
            self._drag_active = True
            self._drag_additive = False
            self.selected.clear()
            self.selected.add(cell)

        self._drag_last_cell = cell
        self.last_selected   = cell
        self._redraw()
        self.focus_set()

    def _on_drag(self, event):
        if self.editing_clues:
            return
        if not self._drag_active:
            return
        r, c = self._click_to_cell(event.x, event.y)
        if r is None:
            return
        cell = (r, c)
        if cell == self._drag_last_cell:
            return
        if not self._drag_additive:
            # Plain drag: clear and re-select a rectangle from last_selected to here
            if self.last_selected:
                self.selected.clear()
                start_r = min(self.last_selected[0], r)
                end_r   = max(self.last_selected[0], r)
                start_c = min(self.last_selected[1], c)
                end_c   = max(self.last_selected[1], c)
                for row in range(start_r, end_r + 1):
                    for col in range(start_c, end_c + 1):
                        self.selected.add((row, col))
        else:
            # Ctrl+drag: keep adding cells
            self.selected.add(cell)
        self._drag_last_cell = cell
        self._redraw()

    def _simulate_click(self, r, c):
        """Simulate clicking on a cell for keyboard navigation."""
        cell = (r, c)
        self.selected.clear()
        self.selected.add(cell)
        self.last_selected = cell

    def _on_key(self, event):
        key = event.keysym
        if self.editing_clues:
            if key == "Return":
                self._add_clue()
            elif key == "Escape":
                self._clear_clue_path()
            elif key in tuple("123456789"):
                self.input_number(int(key))
            elif key in ("0", "BackSpace", "Delete"):
                self.input_number(0)
            return
        ctrl = event.state & 0x4
        if ctrl and key.lower() == "z":
            self.undo()
            return
        if ctrl and key.lower() == "y":
            self.redo()
            return
        if key in "123456789":
            self.input_number(int(key))
        elif key in ("0", "BackSpace", "Delete"):
            self.input_number(0)
        elif key.lower() == "c":
            self.set_mode("corner")
        elif key.lower() == "m":
            self.set_mode("center")
        elif self.last_selected:
            r, c = self.last_selected
            if key == "Up"    and r > 0: 
                new_r, new_c = r - 1, c
                self._simulate_click(new_r, new_c)
            elif key == "Down"  and r < 8: 
                new_r, new_c = r + 1, c
                self._simulate_click(new_r, new_c)
            elif key == "Left"  and c > 0: 
                new_r, new_c = r, c - 1
                self._simulate_click(new_r, new_c)
            elif key == "Right" and c < 8: 
                new_r, new_c = r, c + 1
                self._simulate_click(new_r, new_c)
            self._redraw()


if __name__ == "__main__":
    app = SudokuApp()
    app.mainloop()
