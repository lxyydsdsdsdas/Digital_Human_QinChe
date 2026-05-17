from PySide6.QtGui import QPixmap

ONE_SHOT_STATES = {"jumping", "failed"}

# Per-state frame speed: lower = slower (divider applied to base FPS)
_SLOW_STATES = {
    "sleep": 2,  # half speed (2 FPS instead of 4)
}

# Fallback for pet.json files that omit the "rows" field (Codex newer format)
_DEFAULT_ROWS = {
    "idle": 0,
    "running-right": 1,
    "running-left": 2,
    "waving": 3,
    "jumping": 4,
    "failed": 5,
    "waiting": 6,
    "running": 7,
    "review": 8,
    "qa": 1,
    "voice": 2,
    "sit": 3,
    "sleep": 4,
    "wakeup": 5,
    "turn": 6,
    "landing": 7,
    "fall": 8,
}


class SpriteAnimator:
    CELL_W = 192
    CELL_H = 208
    COLS = 8
    ROWS = 9
    FPS = 4

    def __init__(self, spritesheet_path: str, pet_json: dict):
        sheet = QPixmap(spritesheet_path)
        self._row_map: dict = pet_json.get("rows") or _DEFAULT_ROWS
        self._current_state = "idle"
        self._frame = 0

        # Pre-crop every cell and detect per-row actual frame count
        total_rows = max(self._row_map.values(), default=0) + 1
        img = sheet.toImage()
        self._frames: list[list[QPixmap]] = []
        self._row_frame_counts: list[int] = []
        for row in range(total_rows):
            row_frames = []
            last_nonempty = 0
            for col in range(self.COLS):
                row_frames.append(sheet.copy(col * self.CELL_W, row * self.CELL_H, self.CELL_W, self.CELL_H))
                # Sample a grid of pixels to find the rightmost non-transparent column
                for y in range(4, self.CELL_H, 16):
                    for x in range(4, self.CELL_W, 16):
                        if img.pixel(col * self.CELL_W + x, row * self.CELL_H + y) >> 24 > 0:
                            last_nonempty = col
                            break
            self._frames.append(row_frames)
            self._row_frame_counts.append(last_nonempty + 1)

        self._current_row = self._row_map.get("idle", 0)
        self._tick_count = 0

    def set_state(self, state_name: str) -> None:
        if state_name not in self._row_map:
            state_name = "idle"
        if state_name == self._current_state:
            return
        self._current_state = state_name
        self._current_row = self._row_map.get(state_name, 0)
        self._frame = 0
        self._tick_count = 0

    def next_frame(self) -> tuple:
        """Returns (QPixmap, loop_complete)."""
        count = self._row_frame_counts[self._current_row]

        divider = _SLOW_STATES.get(self._current_state, 1)
        self._tick_count += 1
        loop_complete = False
        if self._tick_count >= divider:
            self._tick_count = 0
            prev = self._frame
            self._frame = (self._frame + 1) % count
            loop_complete = self._frame < prev

        pixmap = self._frames[self._current_row][self._frame]
        return pixmap, loop_complete

    def is_one_shot(self) -> bool:
        return self._current_state in ONE_SHOT_STATES

    def current_state(self) -> str:
        return self._current_state
