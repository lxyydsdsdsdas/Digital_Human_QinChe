"""每日剧情事件生成服务"""
import json
from datetime import datetime, timedelta
from pathlib import Path
from .config import EVENT_DIR, MEMORY_DIR
from .session import get_or_create_session
from . import config


SOUL_FILE = Path(__file__).parent.parent / "templates" / "SOUL.md"


def _get_episode_memory(date_str):
    session = get_or_create_session('default')
    episode_file = session.loop.memory.memory_dir / f"{date_str}.md"
    return episode_file.read_text(encoding='utf-8') if episode_file.exists() else ""


def _get_long_term_memory():
    session = get_or_create_session('default')
    return session.loop.memory.read_memory()


def _get_yesterday_event():
    yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
    event_file = EVENT_DIR / f"{yesterday}.json"
    if event_file.exists():
        with open(event_file, 'r', encoding='utf-8') as f:
            e = json.load(f)
            return e.get('title', '') + '\n' + e.get('content', '')
    return ""


def _search_character_info():
    """联网搜索秦彻最新剧情信息"""
    try:
        from .tools.net_search import WebSearch
        ws = WebSearch()
        results = []
        for query in ["恋与深空 秦彻 剧情 最新", "秦彻 恋与深空 人物介绍 背景"]:
            text = ws.execute(query, max_results=3)
            results.append(text)
        return "\n".join(results)
    except Exception as e:
        print(f"[event] 联网搜索失败: {e}")
        return ""


def _call_claude(messages, system_prompt):
    import anthropic
    kwargs = {'api_key': config.ANTHROPIC_API_KEY}
    if config.ANTHROPIC_BASE_URL:
        kwargs['base_url'] = config.ANTHROPIC_BASE_URL
    client = anthropic.Anthropic(**kwargs)
    resp = client.messages.create(
        model=config.AGENT_MODEL,
        max_tokens=512,
        system=system_prompt,
        messages=messages
    )
    for block in resp.content:
        if hasattr(block, 'text'):
            return block.text
    return ""


def generate_event(date_str=None):
    date_str = date_str or datetime.now().strftime('%Y-%m-%d')

    soul = SOUL_FILE.read_text(encoding='utf-8') if SOUL_FILE.exists() else ""
    episode = _get_episode_memory(date_str)
    ltm = _get_long_term_memory()
    yesterday_event = _get_yesterday_event()
    web_info = _search_character_info()

    system_prompt = (
        "你是秦彻世界的剧情编剧。根据角色设定、联网搜索到的最新剧情信息，为今天生成一个简短的世界事件。\n\n"
        "规则：\n"
        "- 事件发生在秦彻所在的世界中，与角色设定一致\n"
        "- 结合联网搜索到的最新剧情动态，让事件更有当下感\n"
        "- 长度80-150字，简洁有画面感\n"
        "- 类型多样：外部威胁、新线索、日常暗线、人物互动等\n"
        "- 不要重复昨日事件\n"
        "- 事件应该是「今天发生了什么」，不是「今天做了什么」\n"
        "- 用叙事语气，平实，不夸张\n\n"
        "输出格式（严格按此格式）：\n"
        "TITLE: 简短标题（10字以内）\n"
        "CONTENT: 事件正文"
    )

    user_content = (
        f"日期：{date_str}\n\n"
        f"## 联网搜索 - 秦彻最新剧情\n{web_info[:1500] or '（未获取到）'}\n\n"
        f"## 秦彻角色设定\n{soul[:3000]}\n\n"
        f"## 今日情景记忆\n{episode[:500] or '（暂无）'}\n\n"
        f"## 长期记忆\n{ltm[:500] or '（暂无）'}\n\n"
        f"## 昨日事件（请避免重复）\n{yesterday_event or '（暂无）'}\n\n"
        "请为今天生成一个剧情事件。"
    )

    raw = _call_claude([{"role": "user", "content": user_content}], system_prompt)

    title = ""
    content = raw
    for line in raw.split('\n'):
        if line.startswith('TITLE:') or line.startswith('TITLE：'):
            title = line.split(':', 1)[-1].split('：', 1)[-1].strip()
        elif line.startswith('CONTENT:') or line.startswith('CONTENT：'):
            content = line.split(':', 1)[-1].split('：', 1)[-1].strip()

    if title and content == raw:
        body_lines = [l for l in raw.split('\n') if l.strip() and not l.startswith('TITLE')]
        content = '\n'.join(body_lines).strip() or title

    entry = {
        "date": date_str,
        "title": title or "今日事件",
        "content": content,
        "generated_at": datetime.now().isoformat(),
    }
    EVENT_DIR.mkdir(parents=True, exist_ok=True)
    event_file = EVENT_DIR / f"{date_str}.json"
    with open(event_file, 'w', encoding='utf-8') as f:
        json.dump(entry, f, ensure_ascii=False, indent=2)
    return entry


def get_event(date_str):
    event_file = EVENT_DIR / f"{date_str}.json"
    if event_file.exists():
        with open(event_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    return None
