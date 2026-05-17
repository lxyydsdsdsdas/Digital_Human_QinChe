CELL_W, CELL_H = 192, 208
COLS, ROWS = 8, 9

# Canonical row order — must match pet.json "rows" dict
STATES_ORDER = [
    "idle",
    "running",
    "running-right",
    "running-left",
    "waving",
    "review",
    "jumping",
    "failed",
    "custom",
]

# running-left is always derived from running-right (horizontal flip), no API call
DERIVED_STATES = {"running-left"}
GENERATION_ORDER = [s for s in STATES_ORDER if s not in DERIVED_STATES]

_STATE_DESC = {
    "idle":          "calm, neutral standing pose, relaxed, gentle smile",
    "running":       "running forward energetically, legs in mid-stride, determined expression",
    "running-right":  "sprinting to the right, leaning forward, highly dynamic",
    "waving":        "enthusiastically waving one arm up in greeting, joyful expression",
    "review":        "thoughtful pose, one hand on chin, examining something carefully",
    "jumping":       "leaping joyfully high in the air, both arms raised, celebrating",
    "failed":        "sad defeated pose, head hanging down, shoulders slumped, tearful",
    "custom":        "special expressive pose, playful, unique, full of personality",
}


def build_prompt(concept: str, state: str) -> str:
    desc = _STATE_DESC.get(state, "neutral pose")
    return (
        f"{concept}. "
        "Pixel art sprite, chibi character style, transparent or white background, "
        "full body visible, no text, no watermark, clean sharp edges, "
        "8-bit retro game aesthetic, cute kawaii look. "
        f"The character is {desc}."
    )
