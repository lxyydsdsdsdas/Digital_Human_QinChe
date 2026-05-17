"""朋友圈生成服务"""
import json
import uuid
from datetime import datetime
from .config import MOMENTS_FILE, MOMENTS_IMAGE_DIR, WANX_MODEL, QIANWEN_API_KEY
from .session import get_or_create_session
from .event import get_event
from . import config


def _get_episode_memory(date_str):
    session = get_or_create_session('default')
    episode_file = session.loop.memory.memory_dir / f"{date_str}.md"
    return episode_file.read_text(encoding='utf-8') if episode_file.exists() else ""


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


def _generate_moment_image(moment_text):
    if not QIANWEN_API_KEY:
        print("[image] API Key 未配置")
        return None

    try:
        img_prompt = _call_claude(
            [{"role": "user", "content": (
                f"根据以下朋友圈文字，生成一个AI 绘图提示词（20-30词）。"
                f"风格：电影感、极简、情绪化、无人物面孔。只输出提示词，不要其他内容。\n\n{moment_text}"
            )}],
            "你是 AI 绘图提示词专家。只输出中文提示词。"
        ).strip()
        print(f"[image] 生成的提示词: {img_prompt}")
    except Exception as e:
        print(f"[image] 生成提示词失败: {e}")
        return None

    try:
        import dashscope
        from dashscope import ImageSynthesis
        import httpx

        dashscope.api_key = QIANWEN_API_KEY

        response = ImageSynthesis.call(
            model=WANX_MODEL,
            prompt=img_prompt,
            n=1,
            size='1024*1024'
        )

        if response.status_code == 200 and response.output and response.output.results:
            image_url = response.output.results[0].url
            filename = f"{uuid.uuid4()}.png"
            img_path = MOMENTS_IMAGE_DIR / filename

            resp = httpx.get(image_url)
            resp.raise_for_status()
            img_path.write_bytes(resp.content)
            return f"/api/moments/image/{filename}"
        else:
            print(f"[image] 生图失败，状态码: {response.status_code}, 响应: {response}")
            return None
    except Exception as e:
        print(f"[image] 调用 ImageSynthesis 失败: {e}")
        return None


def generate_moment(date_str=None):
    date_str = date_str or datetime.now().strftime('%Y-%m-%d')

    event = get_event(date_str)
    event_text = ""
    if event:
        event_text = f"标题：{event.get('title', '')}\n内容：{event.get('content', '')}"
    else:
        event_text = "（今日暂无事件）"

    episode_mem = _get_episode_memory(date_str)
    episode_ctx = episode_mem if episode_mem else "（今日暂无情景记忆）"

    system_prompt = (
        "你是秦彻，深沉睿智、偶尔温柔的男主角，正在发一条朋友圈。"
        "内容以今天发生的剧情事件为核心，结合情景记忆中的互动细节。"
        "风格：不做作，真实，有意境，偶尔引用一个细节。50-120字，不要用「今天」开头。"
    )
    user_content = (
        f"以秦彻视角写一条朋友圈，今日事件是主要参考，情景记忆为辅助参考。\n\n"
        f"## 今日事件（主要参考）\n{event_text}\n\n"
        f"## 情景记忆（辅助参考）\n{episode_ctx}"
    )

    content = _call_claude([{"role": "user", "content": user_content}], system_prompt)
    image_url = _generate_moment_image(content)

    moment = {
        "id": str(uuid.uuid4()),
        "date": date_str,
        "type": "emotional",
        "content": content,
        "image_url": image_url,
        "created_at": datetime.now().isoformat(),
    }
    with open(MOMENTS_FILE, 'a', encoding='utf-8') as f:
        f.write(json.dumps(moment, ensure_ascii=False) + "\n")
    return moment
