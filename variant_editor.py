"""Clue editing controls for the existing Sudoku board."""
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from sudoku_variants import Clue, LABELS, violations

TOOLS = {label: key for key, label in LABELS.items()}
LINE_COLORS = {"renban": "#bd71ea", "entropy": "#ecaa65", "whispers": "#59b783"}


class ClueEditor:
    editing_clues = False
    clues = ()

    def _build_clue_tools(self, outer, topbar):
        self.clue_path = []
        self.clue_tool = tk.StringVar(self, "Given digits")
        self.clue_bar = ttk.Frame(outer)
        self.clue_tool_box = ttk.Combobox(self.clue_bar, state="readonly", width=17,
                                          textvariable=self.clue_tool,
                                          values=["Given digits", *TOOLS])
        self.clue_tool_box.pack(side="left")
        self.clue_tool_box.bind("<<ComboboxSelected>>", self._clear_clue_path)
        for label, action in (("Add", self._add_clue), ("Clear path", self._clear_clue_path),
                              ("Remove…", self._remove_clue), ("Blank", self._blank_clue_draft)):
            ttk.Button(self.clue_bar, text=label, command=action).pack(side="left", padx=1)
        self.edit_clues_btn = ttk.Button(topbar, text="Edit Clues", command=self._edit_or_apply_clues)
        self.edit_clues_btn.pack(side="left", padx=3)
        self.cancel_clues_btn = ttk.Button(self.clue_bar, text="Cancel", command=self._cancel_clues)
        self.cancel_clues_btn.pack(side="left", padx=1)

    def _editing_status(self):
        tool = self.clue_tool.get()
        parts = {"Arrow": "Click the bulb first, then the shaft.",
                 "Given digits": "Click a cell and type its given digit or erase it."}
        self.status_lbl.config(text=parts.get(tool, "Click the clue cells, then Add."),
                               fg="#e0e0e0")

    def _clear_clue_path(self, event=None):
        self.clue_path.clear()
        self._editing_status()
        self._redraw()
        self.focus_set()

    def _blank_clue_draft(self):
        self.draft_givens = [[0]*9 for _ in range(9)]
        self.draft_clues = []
        self._clear_clue_path()

    def _add_clue(self):
        kind = TOOLS.get(self.clue_tool.get())
        if not self.editing_clues or not kind:
            return
        total = None
        if kind == "cage" and self.clue_path:
            total = simpledialog.askinteger("Killer cage", "Cage sum (1–45):",
                                            minvalue=1, maxvalue=45, parent=self)
            if total is None:
                return
        try:
            clue = Clue(kind, tuple(self.clue_path), total)
            if clue in self.draft_clues:
                raise ValueError("That clue is already on the board.")
        except ValueError as exc:
            self.status_lbl.config(text=str(exc), fg="#ff9999")
            return
        self.draft_clues.append(clue)
        self._clear_clue_path()
        self.status_lbl.config(text=f"Added {LABELS[kind]}.")

    def _remove_clue(self):
        if not self.draft_clues:
            return
        entries = []
        for i, clue in enumerate(self.draft_clues, 1):
            cells = ", ".join(f"R{r+1}C{c+1}" for r,c in clue.cells[:4])
            entries.append(f"{i}. {LABELS[clue.kind]}: {cells}")
        if len(entries) <= 15:
            prompt = "Remove which clue?\n\n" + "\n".join(entries)
        else:
            # Keep the numbered chooser bounded even on very busy boards.
            prompt = f"Remove which clue (1–{len(entries)}, in creation order)?"
        index = simpledialog.askinteger("Remove clue", prompt, minvalue=1,
                                        maxvalue=len(entries), parent=self)
        if index is not None:
            self.draft_clues.pop(index-1)
            self._clear_clue_path()

    def _edit_or_apply_clues(self):
        if not self.editing_clues:
            self.draft_givens = [row[:] for row in self.puzzle]
            self.draft_clues = list(self.clues)
            self.clue_tool.set("Given digits")
            self.editing_clues = True
            self.edit_timer_was_running = self._timer_job is not None
            self._stop_timer()
            self.clue_bar.pack(pady=3, before=self.canvas)
            self.edit_clues_btn.configure(text="Apply & Play")
            self._clear_clue_path()
            return

        if violations(self.draft_givens, self.draft_clues):
            self.status_lbl.config(text="Fix the highlighted givens or clues before playing.",
                                   fg="#ff9999")
            self._redraw()
            return
        givens_changed = self.draft_givens != self.puzzle
        new_clues = tuple(self.draft_clues)
        if not givens_changed and new_clues == self.clues:
            self._cancel_clues()
            return
        if givens_changed:
            has_progress = (self.board != self.puzzle or bool(self.undo_stack))
            if has_progress and not messagebox.askyesno(
                    "Replace current puzzle?", "Changing the givens starts a new puzzle. Continue?",
                    parent=self):
                return
        self._leave_clue_editor()
        self.clues = new_clues
        # Custom puzzles are checked against their rules, not a canonical solution.
        self.solution = None
        if givens_changed:
            self.puzzle = [row[:] for row in self.draft_givens]
            self.board = [row[:] for row in self.puzzle]
            self.corner_marks = [[set() for _ in range(9)] for _ in range(9)]
            self.center_marks = [[set() for _ in range(9)] for _ in range(9)]
            self._reset_annotations()
            self.undo_stack.clear()
            self.redo_stack.clear()
            self._reset_timer()
        elif not self._is_complete() and self._timer_job is None:
            self._timer_job = self.after(1000, self._update_timer)
        self._update_num_btns()
        self.status_lbl.config(text="Custom puzzle ready. Use Check to validate its rules.", fg="#e0e0e0")
        self._redraw()
        self.focus_set()

    def _leave_clue_editor(self):
        self.editing_clues = False
        self.clue_path.clear()
        self.clue_bar.pack_forget()
        self.edit_clues_btn.configure(text="Edit Clues")
        self.selected.clear()
        self.last_selected = None

    def _cancel_clues(self):
        self._leave_clue_editor()
        if self.edit_timer_was_running:
            self._timer_job = self.after(1000, self._update_timer)
        self.status_lbl.config(text="")
        self._redraw()
        self.focus_set()

    def _clue_click(self, cell):
        self.selected = {cell}
        self.last_selected = cell
        if self.clue_tool.get() in TOOLS:
            if cell in self.clue_path:
                self.clue_path.remove(cell)
            else:
                self.clue_path.append(cell)
        self._redraw()
        self.focus_set()

    def _clue_center(self, cell):
        x,y,x1,y1 = self._cell_rect(*cell)
        return (x+x1)/2, (y+y1)/2

    def _draw_clue_overlay(self, clues):
        for clue in clues:
            self._draw_clue(clue)
        if self.editing_clues:
            if len(self.clue_path) > 1 and self.clue_tool.get() != "Killer cage":
                points = [v for cell in self.clue_path for v in self._clue_center(cell)]
                self.canvas.create_line(*points, fill="#eef0ff", dash=(3, 4), width=2)
            for i, cell in enumerate(self.clue_path, 1):
                x,y = self._clue_center(cell)
                self.canvas.create_text(x+13,y-13,text=str(i),fill="#f2e3a2",
                                        font=("Segoe UI", 8))

    def _draw_clue(self, clue):
        cv = self.canvas
        k, cells = clue.kind, clue.cells
        points = [self._clue_center(cell) for cell in cells]
        x,y = points[0]
        if k in LINE_COLORS:
            cv.create_line(*(v for point in points for v in point), fill=LINE_COLORS[k],
                           width=7, capstyle="round", joinstyle="round")
        elif k == "arrow":
            cv.create_line(*(v for point in points for v in point),
                           fill="#969dad",width=3,arrow=tk.LAST)
            cv.create_oval(x-17,y-17,x+17,y+17,fill="#343955",outline="#969dad",width=3)
        elif k in ("white","black"):
            x = (x+points[1][0])/2
            y = (y+points[1][1])/2
            cv.create_oval(x-5,y-5,x+5,y+5,fill="white" if k=="white" else "black",
                           outline="#d1d5e6")
        elif k in ("even","odd"):
            shape = cv.create_rectangle if k=="even" else cv.create_oval
            shape(x-15,y-15,x+15,y+15,outline="#a8aec4",width=2)
        elif k == "cage":
            occupied = set(cells)
            for r,c in cells:
                x,y,x1,_ = self._cell_rect(r,c)
                e = x1-x-3
                for neighbor, coords in [
                    ((r-1,c), (x+3,y+3,x+e,y+3)),
                    ((r+1,c), (x+3,y+e,x+e,y+e)),
                    ((r,c-1), (x+3,y+3,x+3,y+e)),
                    ((r,c+1), (x+e,y+3,x+e,y+e)),
                ]:
                    if neighbor not in occupied:
                        cv.create_line(*coords,fill="#e4d4a5",dash=(3,2))
            r,c = min(cells)
            x,y,_,_ = self._cell_rect(r,c)
            cv.create_text(x+5,y+5,text=str(clue.total),
                           anchor="nw",font=("Segoe UI",8),fill="#f4dd9f")
