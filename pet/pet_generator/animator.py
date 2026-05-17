"""
PIL-based frame animator.
Generates 8 animation frames from a single base image using geometric transforms.
"""
import math
from PIL import Image, ImageEnhance


def generate_frames(
    base_img: Image.Image,
    state: str,
    cols: int = 8,
    cell_w: int = 192,
    cell_h: int = 208,
) -> list:
    """Return *cols* RGBA frames (already resized to cell_w × cell_h)."""
    func = _DISPATCH.get(state, _bob)
    frames = []
    for i in range(cols):
        frame = func(base_img.convert("RGBA"), i, cols)
        frames.append(frame.resize((cell_w, cell_h), Image.LANCZOS))
    return frames


# ── helpers ────────────────────────────────────────────────────────────────

def _blank(img: Image.Image) -> Image.Image:
    return Image.new("RGBA", img.size, (0, 0, 0, 0))


def _paste(canvas: Image.Image, src: Image.Image, dx: int, dy: int) -> Image.Image:
    mask = src if src.mode == "RGBA" else None
    canvas.paste(src, (dx, dy), mask)
    return canvas


# ── per-state animation functions ──────────────────────────────────────────

def _bob(img: Image.Image, frame: int, cols: int, amp: int = 5) -> Image.Image:
    dy = int(amp * math.sin(frame / cols * 2 * math.pi))
    return _paste(_blank(img), img, 0, dy)


def _idle(img: Image.Image, frame: int, cols: int) -> Image.Image:
    return _bob(img, frame, cols, amp=4)


def _running(img: Image.Image, frame: int, cols: int) -> Image.Image:
    t = frame / cols
    dy = int(8 * abs(math.sin(t * 4 * math.pi)))
    dx = int(3 * math.sin(t * 4 * math.pi))
    return _paste(_blank(img), img, dx, dy)


def _waving(img: Image.Image, frame: int, cols: int) -> Image.Image:
    angle = 7 * math.sin(frame / cols * 4 * math.pi)
    rotated = img.rotate(angle, resample=Image.BICUBIC, expand=False)
    return _paste(_blank(img), rotated, 0, 0)


def _review(img: Image.Image, frame: int, cols: int) -> Image.Image:
    angle = 4 * math.sin(frame / cols * 2 * math.pi)
    rotated = img.rotate(angle, resample=Image.BICUBIC, expand=False)
    return _paste(_blank(img), rotated, 0, 0)


def _jumping(img: Image.Image, frame: int, cols: int) -> Image.Image:
    t = frame / cols
    dy   = -int(35 * math.sin(t * math.pi))       # arc up then down
    scale = 1.0 + 0.18 * math.sin(t * math.pi)    # stretch at peak
    w, h  = img.size
    new_w = max(1, int(w / scale))
    new_h = max(1, int(h * scale))
    scaled = img.resize((new_w, new_h), Image.LANCZOS)
    canvas = _blank(img)
    px = (w - new_w) // 2
    py = dy + max(0, h - new_h)
    return _paste(canvas, scaled, px, py)


def _failed(img: Image.Image, frame: int, cols: int) -> Image.Image:
    t = frame / cols
    dx = int(3 * math.sin(t * 2 * math.pi))
    dy = int(6 * abs(math.sin(t * math.pi)))
    grey = ImageEnhance.Color(img).enhance(0.35)
    return _paste(_blank(img), grey, dx, dy)


def _custom(img: Image.Image, frame: int, cols: int) -> Image.Image:
    t = frame / cols
    scale = 1.0 + 0.06 * math.sin(t * 4 * math.pi)
    w, h  = img.size
    new_w = max(1, int(w * scale))
    new_h = max(1, int(h * scale))
    scaled = img.resize((new_w, new_h), Image.LANCZOS)
    canvas = _blank(img)
    px = (w - new_w) // 2
    py = (h - new_h) // 2
    return _paste(canvas, scaled, px, py)


_DISPATCH = {
    "idle":          _idle,
    "running":       _running,
    "running-right": _running,   # same motion; base image already faces right
    "running-left":  _running,   # base image will be pre-flipped
    "waving":        _waving,
    "review":        _review,
    "jumping":       _jumping,
    "failed":        _failed,
    "custom":        _custom,
}
