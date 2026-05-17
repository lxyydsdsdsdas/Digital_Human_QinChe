from __future__ import annotations
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .skills import SkillsLoader

if TYPE_CHECKING:
    from .memory import MemoryStore


class ContextBuilder:
    _BOOTSTRAP_FILES = ["SOUL.md", "USER.md"]
    _QUOTES_KEYWORDS = {
        "A": ["想你", "无聊", "在干嘛", "没事找事", "闲", "闷", "聊天", "看看你", "陪我", "说话", "打发时间", "扯淡", "闲扯", "瞎聊", "无所事事", "发呆", "待着", "随便逛逛"],
        "B": ["累", "心情不好", "压力大", "睡不着", "难过", "伤心", "不爽", "焦虑", "烦躁", "郁闷", "沮丧", "失落", "疲惫", "困", "心累", "不开心", "想哭", "不舒服", "低落", "绷不住"],
        "C": ["麻烦", "害怕", "帮忙", "帮帮我", "求助", "危险", "担心", "救命", "救救", "慌张", "紧张", "不安", "恐惧", "怎么办", "搞不定", "搞砸", "失误", "失败", "受伤", "欺负"],
        "D": ["撩", "逗", "挑衅", "调戏", "想摸", "想碰", "想亲", "想抱", "贴近", "靠近", "喜欢你", "心动", "脸红", "害羞", "心跳", "坏笑", "使坏"],
        "E": ["怎么", "为什么", "如何", "问题", "决策", "选择", "觉得", "看法", "思考", "建议", "意见", "分析", "判断", "纠结", "犹豫", "决定"],
        "F": ["信任", "喜欢", "爱", "在乎", "重要", "属于", "承诺", "永远", "一直", "认定", "属于你", "心", "懂你", "了解", "特别", "唯一"],
    }

    def __init__(
        self,
        docs_dir: Path,
        skills_loader: SkillsLoader,
        memory: MemoryStore | None = None,
    ):
        self.docs_dir = docs_dir
        self.skills = skills_loader
        self.memory = memory
        self._env = Environment(
            loader=FileSystemLoader(docs_dir / "agent", encoding="utf-8"),
            autoescape=select_autoescape(enabled_extensions=("html",)),
        )

    def render_template(self, name: str, **kwargs) -> str:
        try:
            template = self._env.get_template(name)
            return template.render(**kwargs)
        except Exception:
            return ""

    def build_system_prompt(self) -> str:
        parts = []

        bootstrap = "\n\n".join(
            (self.docs_dir / name).read_text(encoding="utf-8").strip()
            for name in self._BOOTSTRAP_FILES
            if (self.docs_dir / name).exists()
        )
        if bootstrap:
            parts.append(bootstrap)

        parts.append("[QUOTES_MARKER]")
        parts.append("[EVENT_MARKER]")
        parts.append("[TIME_LOCATION_MARKER]")

        identity = self.render_template("identity.md", workspace=str(self.docs_dir.parent))
        if identity:
            parts.append(identity)

        if self.memory:
            memory = self.memory.read_memory().strip()
            if memory:
                parts.append(f"# Long-term Memory\n\n{memory}")

        always_skills = self.skills.get_always_skills()
        if always_skills:
            always_content = self.skills.load_skills_for_context(always_skills)
            if always_content:
                parts.append(f"# Active Skills\n\n{always_content}")

        skills_summary = self.skills.build_skills_summary(exclude=set(always_skills))
        if skills_summary:
            parts.append(
                self.render_template("skills_section.md", skills_summary=skills_summary)
            )

        return "\n\n---\n\n".join(parts)

    def _detect_quotes_type(self, text: str) -> str | None:
        text_lower = text.lower()
        for lib_type, keywords in self._QUOTES_KEYWORDS.items():
            if any(kw in text_lower for kw in keywords):
                return lib_type
        return None

    def load_quotes_for_skill(self, skill_name: str, quotes_type: str) -> str | None:
        quotes_file = self.docs_dir.parent / "quotes-library" / f"quotes-library-{quotes_type}.md"
        if quotes_file.exists():
            return quotes_file.read_text(encoding="utf-8")
        return None

    def build_dynamic_system_prompt(
        self,
        base_prompt: str,
        user_msg: str,
        msg_count: int,
        last_inject_count: int,
        last_inject_type: str | None,
        inject_interval: int = 4,
    ) -> tuple[str, int, str | None]:
        new_inject_count = last_inject_count
        new_inject_type = last_inject_type

        if isinstance(user_msg, str):
            if msg_count - last_inject_count >= inject_interval:
                quotes_type = self._detect_quotes_type(user_msg)
                if quotes_type and quotes_type != last_inject_type:
                    quotes_content = self.load_quotes_for_skill("qinche", quotes_type)
                    if quotes_content:
                        quotes_section = f"秦彻参考台词为：\n{quotes_content}"
                        system_prompt = base_prompt.replace("[QUOTES_MARKER]", quotes_section)
                        new_inject_count = msg_count
                        new_inject_type = quotes_type
                    else:
                        system_prompt = base_prompt.replace("[QUOTES_MARKER]", "")
                else:
                    system_prompt = base_prompt
            else:
                system_prompt = base_prompt
        else:
            system_prompt = base_prompt

        system_prompt = system_prompt.replace("[EVENT_MARKER]", self._get_today_event())

        time_location = self._get_time_location_info()
        system_prompt = system_prompt.replace("[TIME_LOCATION_MARKER]", time_location)

        return system_prompt, new_inject_count, new_inject_type

    def _get_time_location_info(self) -> str:
        from datetime import timezone, timedelta
        try:
            import socket
            import urllib.request
            import json
            utc8 = timezone(timedelta(hours=8))
            now = datetime.now(utc8).strftime("%Y年%m月%d日 %H:%M:%S")
            hostname = socket.gethostname()
            local_ip = socket.gethostbyname(hostname)
            try:
                public_ip = urllib.request.urlopen("https://api.ipify.org", timeout=3).read().decode()
                geo_url = f"http://ip-api.com/json/{public_ip}"
                with urllib.request.urlopen(geo_url, timeout=3) as resp:
                    geo = json.loads(resp.read().decode())
                if geo.get("status") == "success":
                    location = f"{geo.get('country', '')}{geo.get('regionName', '')}{geo.get('city', '')}"
                    return f"当前时间：{now}（UTC+8）\n用户位置：{location}"
            except Exception:
                pass
            return f"当前时间：{now}（UTC+8）"
        except Exception:
            return ""

    def _get_today_event(self) -> str:
        from datetime import datetime
        try:
            date_str = datetime.now().strftime('%Y-%m-%d')
            from .config import EVENT_DIR
            import json
            event_file = EVENT_DIR / f"{date_str}.json"
            if event_file.exists():
                with open(event_file, 'r', encoding='utf-8') as f:
                    e = json.load(f)
                return f"# 今日事件\n\n{e.get('content', '')}"
        except Exception:
            pass
        return ""