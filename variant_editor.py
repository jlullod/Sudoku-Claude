"""A small manual variant workspace opened from the classic Sudoku app."""
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from sudoku_variants import Clue, LABELS, invalid_pencil_marks, violations

TOOLS = {label: key for key, label in LABELS.items()}
LINE_COLORS = {"renban": "#bd71ea", "entropy": "#ecaa65", "whispers": "#59b783"}
NOTE_FG = '#ccdeff'
INVALID_NOTE_FG = '#ff858c'
SIZE = 50
PAD = 12
EDGE = PAD + 9 * SIZE


class VariantEditor(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Sudoku variants")
        self.resizable(False, False)
        self.givens = [[0]*9 for _ in range(9)]
        self.board = [[0]*9 for _ in range(9)]
        self.notes = {}
        self.clues = []
        self.path = []
        self.active = None
        self.editing = True
        self.history = []
        self.redo_history = []
        self.tool = tk.StringVar(self, "Given digits")
        self.note_mode = tk.BooleanVar(self)
        self.status = tk.StringVar(self)
        controls = ttk.Frame(self, padding=(12, 10, 12, 4))
        controls.pack(fill="x")
        self.tool_box = ttk.Combobox(controls, state="readonly", width=20,
                                    textvariable=self.tool,
                                    values=["Given digits", *TOOLS])
        self.tool_box.pack(side="left")
        self.tool_box.bind("<<ComboboxSelected>>", self.change_tool)
        self.add_button = ttk.Button(controls, text="Add clue", command=self.add_clue)
        self.add_button.pack(side="left", padx=3)
        ttk.Button(controls, text="Clear path", command=self.clear_path).pack(side="left")
        self.play_button = ttk.Button(controls, text="Play", command=self.toggle_play)
        self.play_button.pack(side="right")
        body = ttk.Frame(self, padding=(12, 0, 12, 0))
        body.pack()
        self.canvas = tk.Canvas(body, width=EDGE+PAD, height=EDGE+PAD,
                                bg="#161b2e", highlightthickness=0, takefocus=True)
        self.canvas.pack(side="left")
        self.canvas.bind("<Button-1>", self.click)
        self.canvas.bind("<KeyPress>", self.key)
        panel = ttk.Frame(body, padding=(8, 0, 0, 0))
        panel.pack(side="left", fill="y")
        ttk.Label(panel, text="Clues").pack(anchor="w")
        self.clue_list = tk.Listbox(panel, width=26, height=17, exportselection=False)
        self.clue_list.pack(pady=(4, 4))
        self.clue_list.bind("<<ListboxSelect>>", lambda event: self.draw())
        self.remove_button = ttk.Button(panel, text="Remove selected clue", command=self.remove)
        self.remove_button.pack(fill="x")
        self.note_button = ttk.Checkbutton(panel, text="Pencil marks", variable=self.note_mode)
        self.note_button.pack(anchor="w", pady=(10, 3))
        ttk.Button(panel, text="Undo / Ctrl+Z", command=self.undo).pack(fill="x")
        ttk.Button(panel, text="Redo / Ctrl+Y", command=self.redo).pack(fill="x", pady=3)
        self.check_button = ttk.Button(panel, text="Check puzzle", command=self.check)
        self.check_button.pack(fill="x", pady=6)
        digits = ttk.Frame(self, padding=(12, 4))
        digits.pack()
        for digit in range(1, 10):
            ttk.Button(digits, text=str(digit), width=4,
                       command=lambda d=digit: self.enter_digit(d)).pack(side="left")
        ttk.Button(digits, text="Erase", width=6,
                   command=lambda: self.enter_digit(0)).pack(side="left")
        ttk.Label(self, textvariable=self.status, wraplength=620,
                  padding=(12, 4, 12, 12)).pack(fill="x")
        self.update_mode()

    def change_tool(self, event=None):
        self.clear_path()
        self.update_mode()

    def update_mode(self):
        normal = "normal" if self.editing else "disabled"
        self.remove_button.configure(state=normal)
        self.add_button.configure(state=normal if self.tool.get() in TOOLS else "disabled")
        self.tool_box.configure(state="readonly" if self.editing else "disabled")
        self.note_button.configure(state="disabled" if self.editing else "normal")
        self.play_button.configure(text="Play" if self.editing else "Edit")
        if self.editing:
            hint = ("Arrow: click the bulb first, then the shaft." if self.tool.get() == "Arrow"
                    else "Click the clue cells in order, then choose Add clue."
                    if self.tool.get() in TOOLS
                    else "Click a cell and type a given. Pick a clue tool to draw variant clues.")
        else:
            hint = "Enter digits or pencil marks. Check puzzle validates the rules you drew."
        self.status.set(hint)
        self.draw()

    def clear_path(self):
        self.path.clear()
        self.draw()

    def record(self):
        self.history.append(([row[:] for row in self.board], self.notes.copy()))
        self.redo_history.clear()

    def undo(self):
        if not self.editing and self.history:
            self.redo_history.append((self.board, self.notes))
            self.board, self.notes = self.history.pop()
            self.draw()

    def redo(self):
        if not self.editing and self.redo_history:
            self.history.append((self.board, self.notes))
            self.board, self.notes = self.redo_history.pop()
            self.draw()

    def toggle_play(self):
        if self.editing:
            if violations(self.givens, self.clues):
                self.status.set("Fix conflicting givens or clues before playing.")
                self.draw(violations(self.givens, self.clues))
                return
            self.board = [row[:] for row in self.givens]
        elif self.history and not messagebox.askyesno(
                "Return to setup?", "Your current play entries and pencil marks will be cleared.",
                parent=self):
            return
        self.editing = not self.editing
        self.history.clear()
        self.redo_history.clear()
        self.notes.clear()
        self.clear_path()
        self.update_mode()
        self.canvas.focus_set()

    def click(self, event):
        r, c = (event.y-PAD)//SIZE, (event.x-PAD)//SIZE
        if not (0 <= r < 9 and 0 <= c < 9):
            return
        cell = (r, c)
        self.active = cell
        if self.editing and self.tool.get() in TOOLS:
            if cell in self.path:
                self.path.remove(cell)
            else:
                self.path.append(cell)
        self.draw()
        self.canvas.focus_set()

    def key(self, event):
        if event.state & 4 and event.keysym.lower() in ("z", "y"):
            (self.undo if event.keysym.lower() == "z" else self.redo)()
        elif event.char and event.char in "123456789":
            self.enter_digit(int(event.char))
        elif event.keysym in ("BackSpace", "Delete"):
            self.enter_digit(0)
        elif event.keysym == "Return" and self.editing:
            self.add_clue()

    def enter_digit(self, digit):
        if self.active is None:
            return
        r, c = self.active
        if self.editing:
            if self.tool.get() != "Given digits":
                self.status.set("Choose Given digits before entering numbers in setup.")
                return
            self.givens[r][c] = digit
        elif not self.givens[r][c]:
            if self.note_mode.get() and self.board[r][c] and digit:
                return
            self.record()
            if self.note_mode.get() and digit:
                marks = self.notes.get(self.active, frozenset()) ^ {digit}
                if marks:
                    self.notes[self.active] = marks
                else:
                    self.notes.pop(self.active, None)
            else:
                self.board[r][c] = digit
                self.notes.pop(self.active, None)
        self.draw()
        self.canvas.focus_set()

    def add_clue(self):
        kind = TOOLS.get(self.tool.get()) if self.editing else None
        if not kind:
            return
        total = None
        if kind == "cage" and self.path:
            total = simpledialog.askinteger("Killer cage", "Cage sum (1–45):",
                                            minvalue=1, maxvalue=45, parent=self)
            if total is None:
                return
        try:
            clue = Clue(kind, tuple(self.path), total)
            if clue in self.clues:
                raise ValueError("That clue is already on the board.")
        except ValueError as exc:
            self.status.set(str(exc))
            return
        self.clues.append(clue)
        self.refresh_list()
        self.clear_path()
        self.status.set(f"Added {LABELS[kind]}.")
        self.canvas.focus_set()

    def refresh_list(self):
        self.clue_list.delete(0, "end")
        for clue in self.clues:
            r, c = clue.cells[0]
            total = f" {clue.total}" if clue.total is not None else ""
            self.clue_list.insert("end", f"{LABELS[clue.kind]}{total}  R{r+1}C{c+1}")

    def remove(self):
        indexes = self.clue_list.curselection()
        if self.editing and indexes:
            self.clues.pop(indexes[0])
            self.refresh_list()
            self.draw()

    def check(self):
        board = self.givens if self.editing else self.board
        bad = violations(board, self.clues)
        if bad:
            msg = "Highlighted cells conflict with a Sudoku rule or a drawn clue."
        elif any(not d for row in board for d in row):
            msg = "No rule conflicts found so far. The board is incomplete."
        else:
            msg = "Solved! All classic and drawn rules are satisfied."
        self.status.set(msg)
        self.draw(bad)

    @staticmethod
    def center(cell):
        r, c = cell
        return PAD+SIZE*c+SIZE/2, PAD+SIZE*r+SIZE/2

    def draw(self, bad=()):
        cv = self.canvas
        cv.delete("all")
        board = self.givens if self.editing else self.board
        invalid = {} if self.editing else invalid_pencil_marks(board, self.notes, self.clues)
        selected = self.clue_list.curselection()
        clue_cells = set(self.clues[selected[0]].cells) if selected else set()
        for r in range(9):
            for c in range(9):
                cell = (r,c)
                x,y = PAD+c*SIZE, PAD+r*SIZE
                bg = ("#713c49" if cell in bad else "#535177" if cell in self.path
                      else "#374e70" if cell == self.active else "#384058" if cell in clue_cells
                      else "#242943")
                cv.create_rectangle(x,y,x+SIZE,y+SIZE,fill=bg,outline="")
        for n in range(10):
            p = PAD+n*SIZE
            color, width = ("#a6a9c1", 2) if n%3 == 0 else ("#555b75", 1)
            cv.create_line(PAD,p,EDGE,p,fill=color,width=width)
            cv.create_line(p,PAD,p,EDGE,fill=color,width=width)
        for clue in self.clues:
            self.draw_clue(clue)
        if self.editing and len(self.path) > 1:
            cv.create_line(*(v for cell in self.path for v in self.center(cell)),
                           fill="#e6e8ff", dash=(3,4), width=2)
        for r in range(9):
            for c in range(9):
                xy = self.center((r,c))
                val = board[r][c]
                if val:
                    cv.create_text(*xy,text=str(val),font=("Segoe UI",19,"bold"),
                                   fill="#ffffff" if self.givens[r][c] else "#a6d8ff")
                elif not self.editing and (r,c) in self.notes:
                    x, y = xy
                    rejected = invalid.get((r, c), ())
                    for digit in sorted(self.notes[r, c]):
                        slot_r, slot_c = divmod(digit - 1, 3)
                        cv.create_text(x + (slot_c-1)*12, y + (slot_r-1)*12,
                                       text=str(digit), font=("Segoe UI", 9),
                                       fill=INVALID_NOTE_FG if digit in rejected else NOTE_FG,
                                       tags=("pencil-mark",))
        if self.editing:
            for i,cell in enumerate(self.path,1):
                x,y = self.center(cell)
                cv.create_text(x+16,y-14,text=str(i),fill="#f2e3a2",font=("Segoe UI",8))

    def draw_clue(self, clue):
        cv = self.canvas
        k, cells = clue.kind, clue.cells
        points = [self.center(cell) for cell in cells]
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
                x,y = PAD+c*SIZE,PAD+r*SIZE
                e = SIZE-3
                for neighbor, coords in [
                    ((r-1,c), (x+3,y+3,x+e,y+3)),
                    ((r+1,c), (x+3,y+e,x+e,y+e)),
                    ((r,c-1), (x+3,y+3,x+3,y+e)),
                    ((r,c+1), (x+e,y+3,x+e,y+e)),
                ]:
                    if neighbor not in occupied:
                        cv.create_line(*coords,fill="#e4d4a5",dash=(3,2))
            r,c = min(cells)
            cv.create_text(PAD+c*SIZE+5,PAD+r*SIZE+5,text=str(clue.total),
                           anchor="nw",font=("Segoe UI",8),fill="#f4dd9f")
