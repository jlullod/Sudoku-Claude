# Sudoku Game Documentation

## Introduction
Sudoku is a logic-based, combinatorial number placement puzzle. The objective of the game is to fill a 9×9 grid with digits so that each column, each row, and each of the nine 3×3 subgrids that compose the grid contain all of the digits from 1 to 9.

## How to Play
1. **Understand the Rules**: 
   - Each number can only appear once in each row, column, and 3×3 grid.
   - The puzzle starts with some numbers already filled in.

2. **Start Solving**:
   - Look for rows, columns, and grids that are nearly complete and fill in the missing numbers as you deduce them.

3. **Use Logic**: 
   - Keep track of possible numbers for each empty cell to help you make decisions.
   - Avoid guessing; use logic and deduction to find the correct numbers.

## Features
- **Level of Difficulty**: Puzzles can range from easy to difficult, providing challenges for players of all skill levels.

## Coloring
- Select one or more cells, using the existing click, drag, Ctrl-click or Shift-click controls.
- Choose **Cell** in the Color menu and click one of the six color buttons to shade the selected cells.
- Choose **Candidate**, select a digit (1–9), and click a color to annotate that digit wherever it is already pencil-marked in the selected cells. Corner and center marks for the same digit share its color.
- **Clear** removes the selected cell or candidate annotation; **Clear all** removes every color annotation without changing numbers or pencil marks.
- Undo and Redo include coloring actions. Candidate colors disappear when the corresponding marks are eliminated; cell colors remain until cleared or a new game begins.
- A new game resets all colors.
- **Solve** fills the puzzle and clears pencil marks and candidate colors, but preserves cell colors. Undo restores the previous board and annotations; Redo reapplies the solved board.

## Save and resume

Close the window normally to save the current game on this computer. Launch Sudoku again to resume the same puzzle with your entries, pencil marks, colors, timer, and up to the last 200 entries in each undo/redo stack. Time with the app closed does not count. New Game starts a different puzzle. The app keeps one local save and does not sync between devices.

## Installation
To run the Sudoku game locally:
1. Clone the repository:
   ```bash
   git clone https://github.com/jlullod/Sudoku-Claude.git
   ```
2. Navigate to the project directory:
   ```bash
   cd Sudoku-Claude
   ```
3. Follow the instructions in the repository to set up and run the game.

## Tests
Run the headless regression tests from the project directory (Python with Tkinter installed):

```bash
python -m unittest -v test_coloring
```

Run the real-widget integration tests with an available graphical display:

```bash
python -m unittest -v test_coloring_gui
```

On headless Linux, use `xvfb-run -a python3 -m unittest -v test_coloring_gui` (install Tkinter, Xvfb and xauth first). On macOS set `SUDOKU_GUI_TESTS=1` when running GUI tests from a desktop session. GitHub Actions runs both suites on pull requests and pushes to main.

## Contribution
Feel free to contribute by creating issues or pull requests. Make sure to follow the contribution guidelines provided in the repository.

## License
This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Acknowledgments
- Special thanks to the original creators of the Sudoku game concept.
- Thank you to all contributors for their continued support in improving the game.

## Contact
For any queries or feedback, please open an issue in this repository or contact the maintainer.
