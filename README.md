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

## Cell coloring and pencil marks
- Select one or more cells and use the palette to color their backgrounds.
- Clear and Clear all remove cell colors without changing digits or pencil marks.
- Corner and center pencil marks stay visible and turn red when placed digits or active clues rule them out.
- A normal window close saves your board, clues, marks, colors, timer, and up to 200 undo/redo entries in each direction. Reopen Sudoku to continue. Only one game is saved locally.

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

## Variant clues on the main board

Choose **Edit Clues** above the board. Keep the current givens or choose **Blank** to draft from scratch. In **Given digits** mode, click a cell and type a given or erase it. To draw a clue, choose its tool, then click its cells in order and choose **Add**. For an arrow, pick the bulb first. For a cage, enter its sum. **Apply & Play** commits the edits on the same board. **Cancel** leaves the current game untouched. Changing the givens starts a new game; changing only clues keeps your play entries. Use **Check** to validate all placed digits against the active rules.

| Clue | Rule |
| --- | --- |
| Arrow | The single bulb equals the sum of the shaft digits. |
| Killer cage | Digits are distinct and sum to the cage total. |
| White / black Kropki | White: consecutive digits. Black: one is twice the other. Unmarked pairs have no extra restriction. |
| Renban | Distinct consecutive digits, in any order. |
| Entropic line | Every three adjacent cells use one digit each from 1–3, 4–6, and 7–9. |
| German whispers | Neighboring digits on the line differ by at least five. |
| Even square / odd circle | The marked cell must have the indicated parity. |

Classic row, column and box rules still apply. A custom puzzle uses the same coloring, marks, timer, history and local save as a generated puzzle. Check does not prove uniqueness; URL import, variant generation and automatic variant solving are not included.
