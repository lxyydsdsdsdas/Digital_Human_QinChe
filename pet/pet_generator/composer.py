"""Assembles per-state frame lists into a single spritesheet."""
import json
import os

from PIL import Image

from .prompts import STATES_ORDER, CELL_W, CELL_H, COLS


def compose_spritesheet(frames_by_state: dict) -> Image.Image:
    """Stitch frames into a (COLS*CELL_W) × (ROWS*CELL_H) RGBA image."""
    rows = len(STATES_ORDER)
    sheet = Image.new("RGBA", (COLS * CELL_W, rows * CELL_H), (0, 0, 0, 0))
    for row_idx, state in enumerate(STATES_ORDER):
        frames = frames_by_state.get(state, [])
        for col_idx, frame in enumerate(frames[:COLS]):
            sheet.paste(frame, (col_idx * CELL_W, row_idx * CELL_H))
    return sheet


def write_pet_json(pet_name: str, out_dir: str) -> None:
    data = {
        "name":          pet_name,
        "version":       "1.0",
        "rows":          {s: i for i, s in enumerate(STATES_ORDER)},
        "frames_per_row": COLS,
        "frame_width":   CELL_W,
        "frame_height":  CELL_H,
    }
    path = os.path.join(out_dir, "pet.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
