import random
import tkinter as tk


CELL_SIZE = 30
BOARD_WIDTH = 10
BOARD_HEIGHT = 20
BOARD_COLOR = "#111827"
GRID_COLOR = "#263244"

SHAPES = [
    ("#38bdf8", [[1, 1, 1, 1]]),
    ("#facc15", [[1, 1], [1, 1]]),
    ("#c084fc", [[0, 1, 0], [1, 1, 1]]),
    ("#4ade80", [[0, 1, 1], [1, 1, 0]]),
    ("#f87171", [[1, 1, 0], [0, 1, 1]]),
    ("#60a5fa", [[1, 0, 0], [1, 1, 1]]),
    ("#fb923c", [[0, 0, 1], [1, 1, 1]]),
]


class Tetris:
    def __init__(self, root):
        self.root = root
        self.root.title("Tkinter Tetris")
        self.root.resizable(False, False)
        self.root.configure(bg="#0b1220")

        container = tk.Frame(root, bg="#0b1220", padx=16, pady=16)
        container.pack()

        self.canvas = tk.Canvas(
            container,
            width=BOARD_WIDTH * CELL_SIZE,
            height=BOARD_HEIGHT * CELL_SIZE,
            bg=BOARD_COLOR,
            highlightthickness=0,
        )
        self.canvas.grid(row=0, column=0, rowspan=2)

        side = tk.Frame(container, bg="#0b1220", padx=16)
        side.grid(row=0, column=1, sticky="n")

        tk.Label(
            side, text="NEXT", font=("Arial", 12, "bold"),
            fg="#cbd5e1", bg="#0b1220",
        ).pack(anchor="w")
        self.next_canvas = tk.Canvas(
            side, width=120, height=100, bg="#111827", highlightthickness=0
        )
        self.next_canvas.pack(pady=(6, 18))

        self.score_label = self._make_label(side, "Score: 0")
        self.lines_label = self._make_label(side, "Lines: 0")
        self.level_label = self._make_label(side, "Level: 1")

        tk.Label(
            side,
            text="CONTROLS\n\n← / →  Move\n↓  Soft drop\n↑  Rotate\nSpace  Hard drop\nP  Pause\nR  Restart",
            justify="left",
            font=("Arial", 10),
            fg="#94a3b8",
            bg="#0b1220",
        ).pack(anchor="w", pady=(20, 0))

        self.root.bind("<KeyPress>", self.on_key)
        self.reset_game()

    @staticmethod
    def _make_label(parent, text):
        label = tk.Label(
            parent,
            text=text,
            font=("Arial", 13, "bold"),
            fg="#f8fafc",
            bg="#0b1220",
        )
        label.pack(anchor="w", pady=3)
        return label

    def reset_game(self):
        if hasattr(self, "after_id") and self.after_id is not None:
            self.root.after_cancel(self.after_id)

        self.board = [[None for _ in range(BOARD_WIDTH)] for _ in range(BOARD_HEIGHT)]
        self.score = 0
        self.lines = 0
        self.level = 1
        self.paused = False
        self.game_over = False
        self.next_piece = self.random_piece()
        self.spawn_piece()
        self.update_labels()
        self.draw()
        self.schedule_tick()

    @staticmethod
    def random_piece():
        color, shape = random.choice(SHAPES)
        return color, [row[:] for row in shape]

    def spawn_piece(self):
        color, shape = self.next_piece
        self.piece = {
            "color": color,
            "shape": [row[:] for row in shape],
            "x": (BOARD_WIDTH - len(shape[0])) // 2,
            "y": 0,
        }
        self.next_piece = self.random_piece()
        self.draw_next_piece()
        if self.collides(self.piece["x"], self.piece["y"], self.piece["shape"]):
            self.game_over = True

    def collides(self, x, y, shape):
        for row_index, row in enumerate(shape):
            for col_index, cell in enumerate(row):
                if not cell:
                    continue
                board_x = x + col_index
                board_y = y + row_index
                if (
                    board_x < 0
                    or board_x >= BOARD_WIDTH
                    or board_y >= BOARD_HEIGHT
                    or (board_y >= 0 and self.board[board_y][board_x] is not None)
                ):
                    return True
        return False

    def move(self, dx, dy):
        new_x = self.piece["x"] + dx
        new_y = self.piece["y"] + dy
        if not self.collides(new_x, new_y, self.piece["shape"]):
            self.piece["x"] = new_x
            self.piece["y"] = new_y
            if dy > 0:
                self.score += dy
                self.update_labels()
            return True
        return False

    def rotate(self):
        shape = self.piece["shape"]
        rotated = [list(row) for row in zip(*shape[::-1])]
        for offset in (0, -1, 1, -2, 2):
            if not self.collides(self.piece["x"] + offset, self.piece["y"], rotated):
                self.piece["x"] += offset
                self.piece["shape"] = rotated
                return

    def lock_piece(self):
        for row_index, row in enumerate(self.piece["shape"]):
            for col_index, cell in enumerate(row):
                if cell:
                    board_y = self.piece["y"] + row_index
                    board_x = self.piece["x"] + col_index
                    if board_y >= 0:
                        self.board[board_y][board_x] = self.piece["color"]

        full_rows = [row for row in self.board if all(cell is not None for cell in row)]
        if full_rows:
            self.board = [row for row in self.board if not all(cell is not None for cell in row)]
            self.board = [[None for _ in range(BOARD_WIDTH)] for _ in full_rows] + self.board
            cleared = len(full_rows)
            self.lines += cleared
            self.score += (0, 100, 300, 500, 800)[cleared] * self.level
            self.level = self.lines // 10 + 1

        self.update_labels()
        self.spawn_piece()

    def hard_drop(self):
        while self.move(0, 1):
            pass
        self.lock_piece()

    def update_labels(self):
        self.score_label.config(text="Score: {}".format(self.score))
        self.lines_label.config(text="Lines: {}".format(self.lines))
        self.level_label.config(text="Level: {}".format(self.level))

    def draw_cell(self, canvas, x, y, color, size=CELL_SIZE):
        padding = max(1, size // 12)
        canvas.create_rectangle(
            x * size + padding,
            y * size + padding,
            (x + 1) * size - padding,
            (y + 1) * size - padding,
            fill=color,
            outline="#0b1220",
        )

    def draw(self):
        self.canvas.delete("all")
        for row_index, row in enumerate(self.board):
            for col_index, color in enumerate(row):
                if color:
                    self.draw_cell(self.canvas, col_index, row_index, color)

        if not self.game_over:
            for row_index, row in enumerate(self.piece["shape"]):
                for col_index, cell in enumerate(row):
                    if cell:
                        self.draw_cell(
                            self.canvas,
                            self.piece["x"] + col_index,
                            self.piece["y"] + row_index,
                            self.piece["color"],
                        )

        for x in range(0, BOARD_WIDTH * CELL_SIZE + 1, CELL_SIZE):
            self.canvas.create_line(x, 0, x, BOARD_HEIGHT * CELL_SIZE, fill=GRID_COLOR)
        for y in range(0, BOARD_HEIGHT * CELL_SIZE + 1, CELL_SIZE):
            self.canvas.create_line(0, y, BOARD_WIDTH * CELL_SIZE, y, fill=GRID_COLOR)

        if self.paused or self.game_over:
            message = "GAME OVER\nPress R to restart" if self.game_over else "PAUSED"
            self.canvas.create_rectangle(
                24, 245, BOARD_WIDTH * CELL_SIZE - 24, 355,
                fill="#0b1220", outline="#64748b",
            )
            self.canvas.create_text(
                BOARD_WIDTH * CELL_SIZE // 2,
                300,
                text=message,
                fill="#f8fafc",
                font=("Arial", 17, "bold"),
                justify="center",
            )

    def draw_next_piece(self):
        self.next_canvas.delete("all")
        color, shape = self.next_piece
        size = 22
        shape_width = len(shape[0]) * size
        shape_height = len(shape) * size
        offset_x = (120 - shape_width) // 2
        offset_y = (100 - shape_height) // 2
        for row_index, row in enumerate(shape):
            for col_index, cell in enumerate(row):
                if cell:
                    self.next_canvas.create_rectangle(
                        offset_x + col_index * size + 1,
                        offset_y + row_index * size + 1,
                        offset_x + (col_index + 1) * size - 1,
                        offset_y + (row_index + 1) * size - 1,
                        fill=color,
                        outline="#0b1220",
                    )

    def tick(self):
        self.after_id = None
        if not self.game_over:
            if not self.paused and not self.move(0, 1):
                self.lock_piece()
            self.draw()
            self.schedule_tick()

    def schedule_tick(self):
        delay = max(100, 700 - (self.level - 1) * 55)
        self.after_id = self.root.after(delay, self.tick)

    def on_key(self, event):
        key = event.keysym
        if key.lower() == "r":
            self.reset_game()
            return
        if key.lower() == "p" and not self.game_over:
            self.paused = not self.paused
            self.draw()
            return
        if self.paused or self.game_over:
            return

        if key == "Left":
            self.move(-1, 0)
        elif key == "Right":
            self.move(1, 0)
        elif key == "Down":
            if not self.move(0, 1):
                self.lock_piece()
        elif key == "Up":
            self.rotate()
        elif key == "space":
            self.hard_drop()
        self.draw()


def main():
    root = tk.Tk()
    Tetris(root)
    root.mainloop()


if __name__ == "__main__":
    main()
