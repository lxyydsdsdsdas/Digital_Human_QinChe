import base64
import urllib.request
from agent.config import QIANWEN_API_KEY, QIANWEN_VISION_MODEL, TEMP_DIR


def analyze_image(image_url: str) -> str | None:
    try:
        ext = image_url.split('.')[-1].lower()
        if ext not in ('jpg', 'jpeg', 'png', 'gif', 'webp'):
            ext = 'png'

        req = urllib.request.Request(image_url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=10) as response:
            image_data = response.read()

        if not QIANWEN_API_KEY:
            return None

        image_base64 = base64.b64encode(image_data).decode()

        try:
            from openai import OpenAI

            client = OpenAI(
                api_key=QIANWEN_API_KEY,
                base_url="https://dashscope.aliyuncs.com/compatible-mode/v1"
            )

            completion = client.chat.completions.create(
                model=QIANWEN_VISION_MODEL,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/{ext};base64,{image_base64}"
                                },
                            },
                            {"type": "text", "text": "请描述这张图片的内容，包括人物表情、动作、文字内容和整体情绪，用简洁的中文回答。"},
                        ],
                    },
                ],
                timeout=30
            )

            description = completion.choices[0].message.content.strip()
            return description if description else None

        except ImportError:
            return None
        except Exception as e:
            print(f"[Vision] API Error: {e}")
            return None

    except Exception as e:
        print(f"[Vision] Error: {e}")
        return None