import json
import os
import shutil
import hashlib
import tempfile
import threading
from pathlib import Path
from agent.config import AGENT_MODEL


sessions = {}
sessions_lock = threading.Lock()


class AgentSession:
    def __init__(self, root: Path | None = None, model: str | None = None):
        from agent.loop import AgentLoop
        if model is None:
            model = AGENT_MODEL
        self.loop = AgentLoop(root=root, model=model)
        self.history = []

    def chat(self, message: str, image_url: str | None = None, image_description: str | None = None, original_message: str | None = None) -> tuple[str, str | None, dict | None]:
        self.loop.history.append({"role": "user", "content": message})
        if image_url:
            self.loop.history[-1]["image_url"] = image_url
        if image_description:
            self.loop.history[-1]["image_description"] = image_description
        self.loop.memory.append_history("user", original_message if original_message else message, image_url=image_url, image_description=image_description)

        if self.loop.pet_client:
            self.loop.pet_client.walk("思考中...")

        reply = self.loop.runner.step(self.loop.history)

        return reply, None, None

    def update_last_assistant_audio(self, audio_url: str) -> None:
        if not audio_url:
            return
        history_file = self.loop.memory.history_file
        if not history_file.exists():
            return

        rows = []
        with open(history_file, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        rows.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue

        for i in range(len(rows) - 1, -1, -1):
            row = rows[i]
            if row.get('role') == 'assistant' and not row.get('audio_url'):
                rows[i]['audio_url'] = audio_url
                break

        with open(history_file, 'w', encoding='utf-8') as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + '\n')

    def synthesize_speech(self, text: str) -> str | None:
        if not self.loop.voice.active.enabled:
            return None
        try:
            if self.loop.pet_client:
                self.loop.pet_client.voice("语音播放中...")
            from agent.voice import split_text_for_tts

            sentences = split_text_for_tts(text)

            if len(sentences) == 1:
                result = self.loop.voice.active.synthesize(sentences[0])
                if self.loop.pet_client:
                    self.loop.pet_client.idle("待机中")
                return result

            temp_dir = tempfile.mkdtemp()
            audio_paths = []

            for i, sentence in enumerate(sentences):
                audio_path = self.loop.voice.active.synthesize(sentence)
                if audio_path:
                    dest_path = os.path.join(temp_dir, f"segment_{i}.mp3")
                    shutil.copy(audio_path, dest_path)
                    audio_paths.append(dest_path)

            if not audio_paths:
                shutil.rmtree(temp_dir, ignore_errors=True)
                if self.loop.pet_client:
                    self.loop.pet_client.idle("待机中")
                return None

            combined_path = os.path.join(self.loop.voice.active._audio_dir, f"combined_{hash(text)}.mp3")
            with open(combined_path, 'wb') as output:
                for path in audio_paths:
                    with open(path, 'rb') as f:
                        output.write(f.read())

            shutil.rmtree(temp_dir, ignore_errors=True)
            if self.loop.pet_client:
                self.loop.pet_client.idle("待机中")
            return combined_path
        except Exception as e:
            import traceback
            traceback.print_exc()
            print(f"[TTS] Error: {e}")
            if self.loop.pet_client:
                self.loop.pet_client.idle("待机中")
            return None


def get_or_create_session(session_id: str) -> AgentSession:
    with sessions_lock:
        if session_id not in sessions:
            sessions[session_id] = AgentSession()
        return sessions[session_id]


def get_audio_url(audio_path: str) -> str:
    filename = os.path.basename(audio_path)
    return f"/api/audio/{filename}"