import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).parent.parent
MEMORY_DIR = BASE_DIR / "memory"
CONTACTS_FILE = MEMORY_DIR / "contacts.json"
USER_PROFILE_FILE = MEMORY_DIR / "user_profile.json"
PROFILE_FILE = MEMORY_DIR / "profile.json"
EMOJI_DIR = MEMORY_DIR / "emojis"
QINCHE_STICKER_DIR = MEMORY_DIR / "emojis" / "qinche"
AUDIO_DIR = MEMORY_DIR / "audio"
AVATARS_DIR = MEMORY_DIR / "avatars"
TEMP_DIR = MEMORY_DIR / "temp"

DIARY_DIR = MEMORY_DIR / "diary"
MOMENTS_DIR = MEMORY_DIR / "moments"
MOMENTS_FILE = MOMENTS_DIR / "moments.jsonl"
MOMENTS_IMAGE_DIR = MOMENTS_DIR / "images"
EVENT_DIR = MEMORY_DIR / "events"

for dir_path in [MEMORY_DIR, EMOJI_DIR, QINCHE_STICKER_DIR, AUDIO_DIR, AVATARS_DIR, TEMP_DIR, DIARY_DIR, MOMENTS_DIR, MOMENTS_IMAGE_DIR, EVENT_DIR]:
    dir_path.mkdir(parents=True, exist_ok=True)

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
ANTHROPIC_BASE_URL = os.environ.get("ANTHROPIC_BASE_URL", "")

AGENT_MODEL = os.environ.get("AGENT_MODEL", "claude-haiku-4-5-20251001")

QIANWEN_API_KEY = os.environ.get("QIANWEN_API_KEY", "")
QIANWEN_VISION_MODEL = os.environ.get("QIANWEN_VISION_MODEL", "qwen3.6-plus")
WANX_MODEL = os.environ.get("WANX_MODEL", "wanx2.1-t2i-turbo")

RUNNINGHUB_API_KEY = os.environ.get("RUNNINGHUB_API_KEY", "")
RUNNINGHUB_APP_ID = os.environ.get("RUNNINGHUB_APP_ID", "")
RUNNINGHUB_NODE_ID = os.environ.get("RUNNINGHUB_NODE_ID", "")

VOICE_MODE = os.environ.get("VOICE_MODE", "disabled")