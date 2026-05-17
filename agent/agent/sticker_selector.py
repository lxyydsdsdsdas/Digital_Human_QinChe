import json
import random
from pathlib import Path
from typing import Optional


STICKER_DIR = Path(__file__).parent.parent / "memory" / "emojis" / "qinche"


class StickerSelector:
    def __init__(self, library_path: Optional[Path] = None):
        if library_path is None:
            library_path = Path(__file__).parent.parent / "memory" / "sticker_library.json"
        self.library_path = library_path
        self._library = None
        self._available_stickers = None

    @property
    def library(self) -> dict:
        if self._library is None:
            with open(self.library_path, 'r', encoding='utf-8') as f:
                self._library = json.load(f)
        return self._library

    def get_available_stickers(self) -> list:
        if self._available_stickers is not None:
            return self._available_stickers
        
        if not STICKER_DIR.exists():
            self._available_stickers = []
            return []
        
        stickers = []
        for ext in ['png', 'jpg', 'jpeg', 'gif', 'webp']:
            for f in STICKER_DIR.glob(f'*.{ext}'):
                stem = f.stem
                keywords = self._extract_keywords_from_filename(stem)
                stickers.append({
                    "id": stem,
                    "filename": f.name,
                    "title": stem.replace('_', ' ').title(),
                    "url": f"/api/sticker/qinche/{f.name}",
                    "keywords": keywords
                })
        
        self._available_stickers = stickers
        return stickers

    def _extract_keywords_from_filename(self, filename: str) -> list:
        keywords = []
        name = filename.replace('_', '').replace('-', '')
        
        common_emotions = {
            '开心': ['开心', '高兴', '快乐', '嘻嘻', '哈哈', '心情好'],
            '难过': ['难过', '伤心', '失望', '沮丧'],
            '生气': ['生气', '愤怒', '火大', '怒'],
            '惊讶': ['惊讶', '震惊', '吓'],
            '疑问': ['疑问', '问', '什么', '怎么'],
            '得意': ['得意', '骄傲', '了不起'],
            '无聊': ['无聊', '没意思'],
            '拒绝': ['拒绝', '不要', '不'],
            '晚安': ['晚安', '睡觉', '好梦'],
            '嗨': ['嗨', '你好', 'hello', 'hi'],
            '无语': ['无语', '没话说'],
            '烦': ['烦', '烦躁', '郁闷'],
            '舒服': ['舒服', '爽'],
            '优雅': ['优雅'],
            '冷漠': ['冷漠', '高冷'],
            '可以': ['可以', '行'],
            '唱歌': ['唱歌'],
            '跳舞': ['跳舞', '热舞'],
            '沉思': ['沉思', '思考'],
            '来了': ['来了', '到'],
            '大佬': ['大佬', '厉害'],
            '钱': ['钱', '发财', '富'],
            '花': ['花', '送花'],
            '蹭蹭': ['蹭蹭'],
            '求摸摸': ['求摸摸', '摸'],
            '喵喵': ['喵喵', '猫'],
            '摇摆': ['摇摆'],
            '坐': ['坐'],
            '在干嘛': ['在干嘛', '干嘛']
        }

        for emotion, triggers in common_emotions.items():
            for trigger in triggers:
                if trigger in name:
                    keywords.append(trigger)
        
        if not keywords:
            keywords.append(name)
        
        return keywords

    def select_sticker_by_message(self, message: str) -> Optional[str]:
        available_stickers = self.get_available_stickers()
        if not available_stickers:
            return None
        return self._select_sticker_by_message_with_cache(available_stickers, message)

    def select_sticker(
        self,
        message_context: str = "",
        force_category: Optional[str] = None
    ) -> Optional[dict]:
        available_stickers = self.get_available_stickers()
        if available_stickers:
            return random.choice(available_stickers)

        if force_category and force_category in self.library["categories"]:
            target_categories = [force_category]
        else:
            target_categories = ["日常"]

        if target_categories and target_categories[0] in self.library["categories"]:
            category = random.choice(target_categories)
            stickers = self.library["categories"][category]["stickers"]
            sticker = random.choice(stickers)
            return {
                "id": sticker["id"],
                "category": category,
                "title": sticker["title"],
                "url": f"/api/sticker/qinche/{sticker['filename']}",
                "filename": sticker["filename"]
            }

        return None

    def _get_available_categories(self) -> list:
        return ["日常"]

    def _calculate_category_weights(self, categories: list) -> dict:
        weights = {}
        for cat in categories:
            weights[cat] = 1.0
        return weights

    def _weighted_random_select(self, categories: list, weights: dict) -> list:
        if not categories:
            return ["日常"]
        total = sum(weights.get(c, 1.0) for c in categories)
        selected = []
        remaining = categories.copy()
        for _ in range(min(2, len(categories))):
            if not remaining:
                break
            r = random.uniform(0, total)
            cumsum = 0
            for cat in remaining:
                cumsum += weights.get(cat, 1.0)
                if cumsum >= r:
                    selected.append(cat)
                    remaining.remove(cat)
                    total -= weights.get(cat, 1.0)
                    break
        return selected if selected else ["日常"]

    def select_sticker_by_keyword(self, keyword: str) -> Optional[dict]:
        keyword_lower = keyword.lower()
        for category_name, category_data in self.library["categories"].items():
            for sticker in category_data["stickers"]:
                sticker_keywords = [k.lower() for k in sticker.get("keywords", [])]
                if keyword_lower in sticker_keywords:
                    return {
                        "id": sticker["id"],
                        "category": category_name,
                        "title": sticker["title"],
                        "url": f"/api/sticker/qinche/{sticker['filename']}",
                        "filename": sticker["filename"]
                    }
        return None

    def get_sticker_for_message(self, message: str, reply: str = "") -> Optional[str]:
        available_stickers = self.get_available_stickers()
        if available_stickers:
            return self._select_sticker_by_message_with_cache(available_stickers, message + " " + reply)

        message_lower = message.lower()
        reply_lower = reply.lower() if reply else ""

        try:
            for category_name, category_data in self.library["categories"].items():
                for sticker in category_data["stickers"]:
                    sticker_keywords = [k.lower() for k in sticker.get("keywords", [])]
                    for keyword in sticker_keywords:
                        if keyword in message_lower or keyword in reply_lower:
                            return f"/api/sticker/qinche/{sticker['filename']}"
        except Exception:
            pass

        return self.select_sticker(message)

    def _select_sticker_by_message_with_cache(self, available_stickers: list, message: str) -> Optional[str]:
        message_lower = message.lower()
        
        matched_stickers = []
        for sticker in available_stickers:
            for keyword in sticker.get('keywords', []):
                if keyword.lower() in message_lower:
                    matched_stickers.append(sticker)
                    break

        if matched_stickers:
            return random.choice(matched_stickers)["url"]

        return random.choice(available_stickers)["url"]

    def get_all_categories(self) -> dict:
        return self.library.get("categories", {})

    def get_category_stickers(self, category: str) -> list:
        if category in self.library.get("categories", {}):
            return self.library["categories"][category]["stickers"]
        return []
