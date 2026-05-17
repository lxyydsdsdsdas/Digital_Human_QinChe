"""
生成默认占位精灵图 spritesheet.webp。
main.py 首次启动时若缺失此文件会自动调用本脚本。
可手动运行：python scripts/make_placeholder_sprite.py
"""
import math
import os
import sys

try:
    from PIL import Image, ImageDraw
except ImportError:
    print("需要 Pillow：pip install pillow")
    sys.exit(1)

COLS = 8
ROWS = 9
CELL_W = 192
CELL_H = 208

STATES = [
    ("idle",          (120, 180, 255)),
    ("running",       (80,  210, 110)),
    ("running-right", (0,   210, 220)),
    ("running-left",  (0,   175, 195)),
    ("waving",        (255, 220, 60)),
    ("review",        (255, 150, 50)),
    ("jumping",       (255, 120, 160)),
    ("failed",        (155, 155, 155)),
    ("custom",        (180, 100, 255)),
]


def _draw_frame(draw: ImageDraw.ImageDraw, ox: int, oy: int,
                color: tuple, frame: int, state: str) -> None:
    t = frame / COLS  # animation progress 0.0–1.0
    bob = int(math.sin(t * 2 * math.pi) * 5)
    cx = ox + CELL_W // 2
    cy = oy + CELL_H // 2 + bob
    r, g, b = color

    # Body
    br = 33
    draw.ellipse(
        [cx - br, cy - br, cx + br, cy + br],
        fill=(r, g, b, 215),
        outline=(max(0, r - 45), max(0, g - 45), max(0, b - 45), 255),
        width=2,
    )

    # Ears
    ear_bob = int(math.sin(t * 2 * math.pi + 0.4) * 2)
    draw.ellipse([cx - 26, cy - br - 15 + ear_bob, cx - 10, cy - br + ear_bob],
                 fill=(r, g, b, 200))
    draw.ellipse([cx + 10, cy - br - 15 + ear_bob, cx + 26, cy - br + ear_bob],
                 fill=(r, g, b, 200))

    # Eyes — blink on frame 0
    blink = (frame % COLS == 0)
    ey_h = 3 if blink else 8
    draw.ellipse([cx - 16, cy - 13, cx - 6,  cy - 13 + ey_h], fill=(255, 255, 255, 255))
    draw.ellipse([cx + 6,  cy - 13, cx + 16, cy - 13 + ey_h], fill=(255, 255, 255, 255))
    if not blink:
        draw.ellipse([cx - 13, cy - 12, cx - 9, cy - 8], fill=(20, 20, 20, 255))
        draw.ellipse([cx + 9,  cy - 12, cx + 13, cy - 8], fill=(20, 20, 20, 255))

    # Mouth
    if state == "failed":
        draw.arc([cx - 10, cy + 4, cx + 10, cy + 14], 0, 180,
                 fill=(80, 80, 80, 210), width=2)
    else:
        draw.arc([cx - 10, cy + 2, cx + 10, cy + 12], 200, 340,
                 fill=(80, 50, 30, 220), width=2)

    # Feet / legs
    if state == "jumping":
        lift = int(abs(math.sin(t * math.pi)) * 22)
        draw.ellipse([cx - 10, cy + br - lift, cx + 10, cy + br + 12 - lift],
                     fill=(r, g, b, 160))
    else:
        draw.ellipse([cx - 18, cy + br, cx + 18, cy + br + 12],
                     fill=(r, g, b, 165))

    # State-specific extras
    if state == "waving":
        wave = int(math.sin(t * 4 * math.pi) * 18)
        draw.line([cx + br, cy - 4, cx + br + 18, cy - 4 + wave],
                  fill=(r, g, b, 220), width=5)

    if "running" in state:
        for i in range(3):
            lx = ox + 8 + i * 18
            ly = oy + CELL_H - 38 - i * 6
            draw.line([lx, ly, lx + 28, ly], fill=(210, 210, 210, 90), width=1)

    if state == "review":
        # Magnifying glass icon top-right
        draw.ellipse([cx + 18, cy - 32, cx + 36, cy - 14],
                     outline=(255, 210, 0, 210), width=2)
        draw.line([cx + 34, cy - 16, cx + 42, cy - 8],
                  fill=(255, 210, 0, 210), width=2)

    if state == "custom":
        # Star sparkle
        for i in range(4):
            angle = t * 2 * math.pi + i * math.pi / 2
            sx = cx + int(math.cos(angle) * 40)
            sy = cy - 20 + int(math.sin(angle) * 12)
            draw.ellipse([sx - 3, sy - 3, sx + 3, sy + 3], fill=(255, 255, 255, 180))


def make_spritesheet(output_path: str) -> None:
    sheet = Image.new("RGBA", (COLS * CELL_W, ROWS * CELL_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(sheet)

    for row_idx, (state_name, color) in enumerate(STATES):
        for col_idx in range(COLS):
            _draw_frame(draw, col_idx * CELL_W, row_idx * CELL_H,
                        color, col_idx, state_name)

    sheet.save(output_path, "WEBP", quality=90)
    kb = os.path.getsize(output_path) // 1024
    print(f"[OK] 精灵图已生成: {output_path}  ({kb} KB)")
    print(f"  规格: {COLS * CELL_W}x{ROWS * CELL_H}px  |  每格: {CELL_W}x{CELL_H}px  |  {COLS}列x{ROWS}行")


if __name__ == "__main__":
    default_dir = os.path.join(
        os.path.dirname(__file__), "..", "pet_window", "assets", "default"
    )
    os.makedirs(default_dir, exist_ok=True)
    make_spritesheet(os.path.join(default_dir, "spritesheet.webp"))
