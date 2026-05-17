"""语音输出模块 - 可扩展架构，支持文字转语音、语音消息、语音通话等"""
from __future__ import annotations
import os
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Literal


class VoiceChannel(ABC):
    """语音通道抽象基类 - 定义语音交互接口"""

    @property
    @abstractmethod
    def name(self) -> str:
        """通道名称"""
        pass

    @property
    def enabled(self) -> bool:
        """是否启用"""
        return True

    @abstractmethod
    def output_text(self, text: str) -> bool:
        """文字转语音输出（单次）"""
        pass

    def send_voice_message(self, text: str) -> bool:
        """发送语音消息（类似微信语音条）"""
        return self.output_text(text)

    def start_voice_call(self, user_input: str) -> None:
        """开始语音通话（接收用户语音输入）"""
        pass

    def end_voice_call(self) -> None:
        """结束语音通话"""
        pass


class DisabledVoiceChannel(VoiceChannel):
    """禁用语音通道"""

    @property
    def name(self) -> str:
        return "disabled"

    @property
    def enabled(self) -> bool:
        return False

    def output_text(self, text: str) -> bool:
        return False


class RunningHubTTSChannel(VoiceChannel):
    """RunningHub 文字转语音通道"""

    BASE_URL = "https://www.runninghub.cn/openapi/v2/run/ai-app"
    POLL_INTERVAL = 5
    MAX_POLL_TIME = 300

    def __init__(
        self,
        api_key: str | None = None,
        app_id: str | None = None,
        node_id: str = "9",
        auto_play: bool = True,
        save_audio: bool = True,
    ):
        import json
        import urllib.request
        import time

        self._api_key = api_key or os.environ.get("RUNNINGHUB_API_KEY", "")
        self._app_id = app_id or os.environ.get("RUNNINGHUB_APP_ID", "2050940764141699074")
        self._node_id = node_id
        self._auto_play = auto_play
        self._save_audio = save_audio
        self._audio_dir = Path(__file__).parent.parent / "memory" / "audio"
        self._audio_dir.mkdir(parents=True, exist_ok=True)

        self._urllib = urllib.request
        self._json = json
        self._time = time

    @property
    def name(self) -> str:
        return "runninghub_tts"

    @property
    def enabled(self) -> bool:
        return bool(self._api_key)

    def output_text(self, text: str) -> bool:
        """文字转语音并播放"""
        if not text or not text.strip():
            return False

        if not self._api_key:
            print("[Voice] 未配置 RUNNINGHUB_API_KEY")
            return False

        audio_path = self.synthesize(text)
        if audio_path and self._auto_play:
            self._play(audio_path)
        return bool(audio_path)

    def synthesize(self, text: str) -> str | None:
        task_id, audio_url = self._submit_task(text)
        if not task_id:
            return None

        if not audio_url:
            audio_url = self._wait_for_result(task_id)
        if not audio_url:
            return None

        return self._download(audio_url, task_id)

    def _submit_task(self, text: str) -> tuple[str, str | None] | tuple[None, None]:
        url = f"{self.BASE_URL}/{self._app_id}"
        payload = {
            "nodeInfoList": [
                {
                    "nodeId": self._node_id,
                    "fieldName": "prompt",
                    "fieldValue": text,
                    "description": "prompt"
                }
            ],
            "instanceType": "default",
            "usePersonalQueue": "false"
        }

        req = self._urllib.Request(
            url,
            data=self._json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self._api_key}"
            },
            method="POST"
        )

        try:
            with self._urllib.urlopen(req, timeout=60) as resp:
                result = self._json.loads(resp.read().decode("utf-8"))
                print(f"[Voice] 提交响应: {result}")
                task_id = result.get("taskId")
                if not task_id:
                    print(f"[Voice] 提交失败: {result.get('errorMessage', 'Unknown')}")
                    return None, None

                results = result.get("results", [])
                audio_url = results[0].get("url") if results else None
                return task_id, audio_url
        except Exception as e:
            print(f"[Voice] 提交异常: {e}")
            return None, None

    def _wait_for_result(self, task_id: str) -> str | None:
        status_url = "https://www.runninghub.cn/openapi/v2/query"
        elapsed = 0

        print(f"[Voice] 轮询状态: {status_url}")
        print(f"[Voice] 等待最长 {self.MAX_POLL_TIME} 秒...")

        while elapsed < self.MAX_POLL_TIME:
            try:
                req = self._urllib.Request(
                    status_url,
                    data=self._json.dumps({"taskId": task_id}).encode("utf-8"),
                    headers={
                        "Authorization": f"Bearer {self._api_key}",
                        "Content-Type": "application/json"
                    },
                    method="POST"
                )
                with self._urllib.urlopen(req, timeout=10) as resp:
                    result = self._json.loads(resp.read().decode("utf-8"))
                    print(f"[Voice] 状态响应: {result}")
                    status = result.get("status")

                    if status == "SUCCESS":
                        results = result.get("results", [])
                        if results:
                            return results[0].get("url")
                        print("[Voice] 成功但无结果")
                        return None
                    elif status == "FAILED":
                        print(f"[Voice] 任务失败: {result.get('errorMessage')}")
                        return None

                self._time.sleep(self.POLL_INTERVAL)
                elapsed += self.POLL_INTERVAL
            except Exception as e:
                print(f"[Voice] 查询异常: {e}")
                return None

        print(f"[Voice] 等待超时")
        return None

    def _download(self, url: str, task_id: str) -> str | None:
        local_path = self._audio_dir / f"{task_id}.mp3"
        try:
            from urllib.parse import quote
            safe_url = quote(url.strip(), safe=":/%")
            req = self._urllib.Request(safe_url)
            with self._urllib.urlopen(req, timeout=30) as resp:
                local_path.write_bytes(resp.read())
            return str(local_path)
        except Exception as e:
            print(f"[Voice] 下载失败: {e}")
            return None

    def _download_bytes(self, url: str) -> bytes | None:
        try:
            from urllib.parse import quote
            safe_url = quote(url.strip(), safe=":/%")
            req = self._urllib.Request(safe_url)
            with self._urllib.urlopen(req, timeout=30) as resp:
                return resp.read()
        except Exception as e:
            print(f"[Voice] 下载失败: {e}")
            return None

    def synthesize_bytes(self, text: str) -> bytes | None:
        task_id, audio_url = self._submit_task(text)
        if not task_id:
            return None

        if not audio_url:
            audio_url = self._wait_for_result(task_id)
        if not audio_url:
            return None

        return self._download_bytes(audio_url)

    def _play_bytes(self, audio_bytes: bytes | None) -> None:
        if not audio_bytes:
            return
        import io
        import soundfile as sf
        import sounddevice as sd
        import time

        try:
            with io.BytesIO(audio_bytes) as f:
                data, sr = sf.read(f)
                sd.play(data, sr)
                sd.wait()
        except Exception as e:
            print(f"[Voice] 播放失败: {e}")

        if self._save_audio:
            audio_path = self._audio_dir / f"stream_{int(time.time() * 1000)}.mp3"
            audio_path.write_bytes(audio_bytes)
            print(f"[Voice] 已保存: {audio_path}")

    def _play(self, audio_path: str | None) -> None:
        if not audio_path or not Path(audio_path).exists():
            return
        import subprocess
        import sys

        if sys.platform == "win32":
            import os
            os.startfile(audio_path)
        elif sys.platform == "darwin":
            subprocess.run(["afplay", Path(audio_path).as_posix()],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            subprocess.run(["mpg123", audio_path],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class VoiceManager:
    """语音管理器 - 支持多种语音通道，按配置启用"""

    def __init__(self, mode: Literal["disabled", "tts", "voice_message", "voice_call"] = "disabled"):
        self._mode = mode
        self._channels: dict[str, VoiceChannel] = {}
        self._active: VoiceChannel | None = None
        self._init_channels()

    def _init_channels(self) -> None:
        self._channels["disabled"] = DisabledVoiceChannel()
        self._channels["tts"] = RunningHubTTSChannel()

    def set_mode(self, mode: str) -> None:
        """切换语音模式"""
        self._mode = mode
        channel = self._channels.get(mode)
        if channel and channel.enabled:
            self._active = channel
            print(f"[Voice] 模式切换: {channel.name}")
        else:
            self._active = self._channels["disabled"]
            if mode != "disabled":
                print(f"[Voice] 模式 {mode} 不可用或未启用")

    @property
    def active(self) -> VoiceChannel:
        """当前激活的语音通道"""
        if self._active is None:
            self._active = self._channels.get(self._mode) or self._channels["disabled"]
        return self._active

    @property
    def mode(self) -> str:
        return self._mode

    def output_text(self, text: str) -> bool:
        """文字转语音输出"""
        return self.active.output_text(text)

    def send_voice_message(self, text: str) -> bool:
        """发送语音消息"""
        return self.active.send_voice_message(text)

    def start_voice_call(self, user_input: str = "") -> None:
        """开始语音通话"""
        self.active.start_voice_call(user_input)

    def end_voice_call(self) -> None:
        """结束语音通话"""
        self.active.end_voice_call()


def clean_text_for_tts(t: str) -> str:
    """清理文本，移除多余空格"""
    import re
    t = re.sub(r'\s+', ' ', t)
    return t.strip()


def convert_to_chinese_for_tts(t: str) -> str:
    """将数字、符号转换成中文，适合TTS朗读"""
    import re

    replacements = {
        '°': '度', '℃': '摄氏度', '%': '百分之', '&': '和',
        '@': '在', '#': '号', '$': '元', '·': '点',
        '…': '等等', '—': '到', '–': '到',
        '"': '"', '"': '"', ''': "'", ''': "'",
        '<': '小于', '>': '大于', '<=': '小于等于', '>=': '大于等于',
        '!=': '不等于', '==': '等于', '+': '加', '-': '减',
        '*': '乘', '/': '除以', '=': '等于',
    }
    for old, new in replacements.items():
        t = t.replace(old, new)

    def num_to_chinese(num):
        if num < 10:
            num_map = {'0': '零', '1': '一', '2': '二', '3': '三', '4': '四',
                       '5': '五', '6': '六', '7': '七', '8': '八', '9': '九'}
            return num_map.get(str(num), str(num))

        result = ''
        digits = ['', '一', '二', '三', '四', '五', '六', '七', '八', '九']

        if num < 20:
            if num == 10:
                return '十'
            return '十' + digits[num % 10]
        elif num < 100:
            shi = num // 10
            ge = num % 10
            result = digits[shi] + '十'
            if ge > 0:
                result += digits[ge]
        elif num < 1000:
            bai = num // 100
            rest = num % 100
            result = digits[bai] + '百'
            if rest > 0:
                if rest < 10:
                    result += '零'
                result += num_to_chinese(rest)
        elif num < 10000:
            qian = num // 1000
            rest = num % 1000
            result = digits[qian] + '千'
            if rest > 0:
                if rest < 100:
                    result += '零'
                result += num_to_chinese(rest)
        else:
            num_map = {'0': '零', '1': '一', '2': '二', '3': '三', '4': '四',
                       '5': '五', '6': '六', '7': '七', '8': '八', '9': '九'}
            result = ''.join(num_map.get(c, c) for c in str(num))

        return result

    def replace_number(match):
        num_str = match.group()
        num = int(num_str)
        return num_to_chinese(num)

    t = re.sub(r'\d+', replace_number, t)

    def keep_number_with_unit(m):
        num = m.group(1)
        unit = m.group(2)
        return num + unit

    t = re.sub(r'(\d+)(年|月|日|号|次|个|分钟|秒|℃|°)', keep_number_with_unit, t)

    return t


def split_text_for_tts(text: str) -> list[str]:
    """清理文本并转换数字符号，返回单句列表"""
    import re
    text = clean_text_for_tts(text)
    text = convert_to_chinese_for_tts(text)
    return [text] if text else []
