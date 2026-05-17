"""日记生成服务"""
from datetime import datetime
import json
from pathlib import Path
from .config import DIARY_DIR, MEMORY_DIR
from .session import get_or_create_session
from . import config


def _get_today_history(date_str=None, max_msgs=30):
    today = date_str or datetime.now().strftime('%Y-%m-%d')
    session = get_or_create_session('default')
    history_file = session.loop.memory.history_file
    if not history_file.exists():
        return []
    messages = []
    with open(history_file, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
                if row.get('role') in ('user', 'assistant') and row.get('ts', '').startswith(today):
                    messages.append(row)
            except json.JSONDecodeError:
                continue
    return messages[-max_msgs:]


def _get_episode_memory(date_str):
    session = get_or_create_session('default')
    episode_file = session.loop.memory.memory_dir / f"{date_str}.md"
    return episode_file.read_text(encoding='utf-8') if episode_file.exists() else ""


def _get_long_term_memory():
    session = get_or_create_session('default')
    return session.loop.memory.read_memory()


def _call_claude(messages, system_prompt):
    import anthropic
    kwargs = {'api_key': config.ANTHROPIC_API_KEY}
    if config.ANTHROPIC_BASE_URL:
        kwargs['base_url'] = config.ANTHROPIC_BASE_URL
    client = anthropic.Anthropic(**kwargs)
    resp = client.messages.create(
        model=config.AGENT_MODEL,
        max_tokens=1024,
        system=system_prompt,
        messages=messages
    )
    for block in resp.content:
        if hasattr(block, 'text'):
            return block.text
    return ""


def generate_diary(date_str):
    today_msgs = _get_today_history(date_str)
    episode = _get_episode_memory(date_str)
    ltm = _get_long_term_memory()

    chat_lines = []
    for m in today_msgs:
        role = "我" if m.get('role') == 'user' else "秦彻"
        chat_lines.append(f"{role}: {m.get('content','')[:200]}")
    chat_summary = "\n".join(chat_lines) if chat_lines else "（今天暂无聊天记录）"

    system_prompt = (
        "你是一个日记生成助手。根据提供的聊天记录、情景记忆和长期记忆，"
        "以秦彻第一人称写一篇今日日记，写一个具体的事情，不要写流水账，例如：上午干嘛了，下午干嘛了、晚上干嘛了这种东西。\n"
        "风格：真实、感性、有细节，像秦彻在睡前写下的真实感受。\n"
        "格式：Markdown，包含日期标题和正文段落。长度200-400字。\n"
        "角色对应：聊天记录中的 role: \"assistant\" 是秦彻（你），role: \"user\" 是用户。\n"
        "要求：不要在日记中提及\"秦彻\"这个名字，让日记更有代入感。"
    )
    user_content = (
        f"日期：{date_str}\n\n"
        f"## 角色说明\n历史消息中，role: \"assistant\" 对应的是秦彻（你），role: \"user\" 对应的是用户。\n"
        f"请以秦彻的视角、第一人称来写日记。\n\n"
        f"## 今日聊天记录\n{chat_summary}\n\n"
        f"## 情景记忆\n{episode or '（暂无）'}\n\n"
        f"## 长期记忆关键信息\n{ltm[:500] or '（暂无）'}\n\n"
        "请根据以上内容，以秦彻第一人称写今天的日记。"
    )
    content = _call_claude([{"role": "user", "content": user_content}], system_prompt)

    entry = {
        "date": date_str,
        "content": content,
        "generated_at": datetime.now().isoformat(),
    }
    diary_file = DIARY_DIR / f"{date_str}.json"
    with open(diary_file, 'w', encoding='utf-8') as f:
        json.dump(entry, f, ensure_ascii=False, indent=2)
    return entry
