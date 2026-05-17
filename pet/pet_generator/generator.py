"""
PetGenerator — orchestrates the full image-generation → spritesheet pipeline.

Flow:
  1. Call image API for each state (except running-left)
  2. Derive running-left by horizontally flipping running-right
  3. Generate 8 animation frames per state with PIL transforms
  4. Compose 1536 × 1872 spritesheet and write pet.json
"""
import base64
import io
import os
import time
from typing import Callable, Optional

from PIL import Image

from .animator import generate_frames
from .composer import compose_spritesheet, write_pet_json
from .prompts import (
    CELL_W, CELL_H,
    STATES_ORDER, GENERATION_ORDER,
    build_prompt,
)

USER_PETS_DIR = os.path.join(os.path.expanduser("~"), ".agent-pet", "pets")
_DEFAULT_MODEL = os.environ.get("OPENAI_IMAGE_MODEL", "gpt-image-1")
_DEFAULT_SIZE  = "1024x1024"


class PetGenerator:
    def __init__(self, api_key: str, model: str = _DEFAULT_MODEL):
        try:
            from openai import OpenAI
        except ImportError:
            raise ImportError("需要安装 openai: pip install agent-pet[openai]")
        self._client = OpenAI(api_key=api_key)
        self._model  = model

    # ── public API ────────────────────────────────────────────────────────

    def generate(
        self,
        concept: str,
        pet_name: str,
        output_dir: Optional[str] = None,
        on_progress: Optional[Callable[[str, int, int], None]] = None,
    ) -> str:
        """Generate a complete pet and return its output directory path."""
        out_dir = output_dir or os.path.join(USER_PETS_DIR, pet_name)
        os.makedirs(out_dir, exist_ok=True)

        total = len(GENERATION_ORDER)
        base_images: dict[str, Image.Image] = {}

        # Step 1 — generate one base image per state (API calls)
        for step, state in enumerate(GENERATION_ORDER, 1):
            if on_progress:
                on_progress(state, step, total)
            prompt = build_prompt(concept, state)
            base_images[state] = self._call_api(prompt)

        # Step 2 — derive running-left (free: just flip)
        if "running-right" in base_images:
            base_images["running-left"] = base_images["running-right"].transpose(
                Image.FLIP_LEFT_RIGHT
            )

        # Step 3 — animate: 8 frames per state
        frames_by_state: dict[str, list] = {}
        for state in STATES_ORDER:
            img = base_images.get(state) or base_images.get("idle")
            frames_by_state[state] = generate_frames(
                img, state, cell_w=CELL_W, cell_h=CELL_H
            )

        # Step 4 — compose spritesheet + pet.json
        sheet = compose_spritesheet(frames_by_state)
        sheet.save(os.path.join(out_dir, "spritesheet.webp"), "WEBP", quality=90)
        write_pet_json(pet_name, out_dir)

        return out_dir

    # ── internal helpers ──────────────────────────────────────────────────

    def _call_api(self, prompt: str, retries: int = 3) -> Image.Image:
        """Call the image API with exponential-backoff retry."""
        last_err = None
        for attempt in range(retries):
            try:
                return self._fetch_image(prompt)
            except Exception as exc:
                last_err = exc
                if attempt < retries - 1:
                    time.sleep(2 ** attempt)
        raise RuntimeError(f"图像生成失败（{retries} 次重试后）: {last_err}") from last_err

    def _fetch_image(self, prompt: str) -> Image.Image:
        # Try b64_json first (no extra network round-trip)
        try:
            resp = self._client.images.generate(
                model=self._model,
                prompt=prompt,
                n=1,
                size=_DEFAULT_SIZE,
                response_format="b64_json",
            )
            raw = base64.b64decode(resp.data[0].b64_json)
        except Exception:
            # Fallback: URL response
            resp = self._client.images.generate(
                model=self._model,
                prompt=prompt,
                n=1,
                size=_DEFAULT_SIZE,
            )
            import urllib.request
            with urllib.request.urlopen(resp.data[0].url, timeout=30) as r:
                raw = r.read()

        img = Image.open(io.BytesIO(raw)).convert("RGBA")
        return _remove_background(img)


# ── background removal ─────────────────────────────────────────────────────

def _remove_background(img: Image.Image, threshold: int = 28) -> Image.Image:
    """
    If the image already has meaningful transparency, return as-is.
    Otherwise treat the corner colour as background and make it transparent.
    """
    pixels = list(img.getdata())

    # Heuristic: if >1 % of sampled pixels are already transparent, trust them
    sample = pixels[::max(1, len(pixels) // 500)]
    if sum(1 for p in sample if p[3] < 200) / len(sample) > 0.01:
        return img

    # Derive background colour from the four corners
    w, h = img.size
    corners = [pixels[0], pixels[w - 1], pixels[w * (h - 1)], pixels[w * h - 1]]
    bg = tuple(sum(c[i] for c in corners) // 4 for i in range(3))

    new_pixels = []
    for r, g, b, a in pixels:
        dist = abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2])
        new_pixels.append((r, g, b, 0) if dist < threshold * 3 else (r, g, b, 255))

    result = Image.new("RGBA", img.size)
    result.putdata(new_pixels)
    return result
