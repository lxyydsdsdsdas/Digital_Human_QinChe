from __future__ import annotations
import os
import subprocess
import sys
import time
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from .compactor import Compactor
from .context import ContextBuilder
from .memory import MemoryStore
from .pet import PetClient
from .runner import AgentRunner
from .skills import SkillsLoader
from .telemetry import TokenTracker
from .voice import VoiceManager
from .tools import (
    LoadSkill, RunCommand, ToolRegistry, WebFetch, WebSearch,
    ReadFileTool, WriteFileTool, EditFileTool, GlobTool, GrepTool,
)


class AgentLoop:
    def __init__(self, root: Path | None = None,
                 model: str = "claude-haiku-4-5-20251001"):
        load_dotenv()
        self.root = root or Path(__file__).parent.parent

        client = anthropic.Anthropic(
            api_key=os.environ["ANTHROPIC_API_KEY"],
            base_url=os.environ.get("ANTHROPIC_BASE_URL"),
        )

        self.memory = MemoryStore(
            memory_dir=self.root / "memory",
            user_file=self.root / "templates" / "USER.md",
        )
        token_tracker = TokenTracker(self.root / "memory" / "tokens.jsonl")
        compactor = Compactor(client, model, self.memory)

        skills = SkillsLoader(self.root / "skills")
        ctx = ContextBuilder(
            self.root / "templates",
            skills,
            memory=self.memory,
        )

        workspace = self.root
        registry = ToolRegistry()
        registry.register(RunCommand())
        registry.register(WebFetch())
        registry.register(WebSearch())
        registry.register(LoadSkill(skills))
        registry.register(ReadFileTool(workspace))
        registry.register(WriteFileTool(workspace))
        registry.register(EditFileTool(workspace))
        registry.register(GlobTool(workspace))
        registry.register(GrepTool(workspace))

        voice_mode = os.environ.get("VOICE_MODE", "disabled")
        self.voice = VoiceManager(mode=voice_mode)

        pet_enabled = os.environ.get("PET_ENABLED", "false").lower() == "true"
        self.pet_client = None
        self._pet_process = None
        if pet_enabled:
            pet_port = int(os.environ.get("PET_PORT", 7700))
            pet_dir = os.environ.get("PET_DIR", "")
            auto_start = os.environ.get("PET_AUTO_START", "true").lower() == "true"

            self.pet_client = PetClient(port=pet_port)

            if self.pet_client.is_alive():
                print(f"[Pet] Connected to existing pet server on port {pet_port}")
                self.pet_client.idle("待机中")
            elif auto_start and pet_dir:
                pet_python = self._find_pet_python(pet_dir)
                print(f"[Pet] Auto-starting pet from {pet_dir} using {pet_python}...")
                self._pet_process = subprocess.Popen(
                    [pet_python, os.path.join(pet_dir, "main.py"), "--port", str(pet_port)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                for _ in range(50):
                    if self.pet_client.is_alive():
                        break
                    time.sleep(0.2)
                if self.pet_client.is_alive():
                    print(f"[Pet] Pet started successfully on port {pet_port}")
                    self.pet_client.idle("待机中")
                else:
                    print(f"[Pet] Warning: Failed to start pet within timeout")
                    self._pet_process = None
            else:
                print(f"[Pet] Warning: Pet server not available on port {pet_port}")
                print(f"[Pet] Set PET_AUTO_START=true and PET_DIR=/path/to/desk-pet to auto-start")

        unarchived = self.memory.load_unarchived_history()
        if len(unarchived) >= 2:
            print(f"[Startup: found {len(unarchived)} unarchived turns, compacting...]")
            try:
                compactor.compact_startup(unarchived)
            except Exception as exc:
                print(f"[warning] startup compaction failed: {exc}", file=sys.stderr)

        system_prompt = ctx.build_system_prompt()
        try:
            print(f"[System Prompt]\n{system_prompt}\n{'='*60}\n")
        except UnicodeEncodeError:
            print("[System Prompt] (encoding skipped due to terminal limitations)")
            sys.stdout.buffer.write(f"[System Prompt]\n{system_prompt}\n{'='*60}\n".encode('utf-8'))
            print()

        self.runner = AgentRunner(
            client=client,
            model=model,
            registry=registry,
            system_prompt=system_prompt,
            memory_store=self.memory,
            token_tracker=token_tracker,
            compactor=compactor,
            context_builder=ctx,
        )
        self.history: list = self.memory.load_recent_history(5)

    def _find_pet_python(self, pet_dir: str) -> str:
        if not pet_dir:
            return sys.executable
        venv_python = os.path.join(self.root, ".venv", "Scripts", "python.exe")
        if os.path.exists(venv_python):
            return venv_python
        venv_python = os.path.join(self.root, ".venv", "bin", "python")
        if os.path.exists(venv_python):
            return venv_python
        venv_python = os.path.join(pet_dir, ".venv", "Scripts", "python.exe")
        if os.path.exists(venv_python):
            return venv_python
        venv_python = os.path.join(pet_dir, ".venv", "bin", "python")
        if os.path.exists(venv_python):
            return venv_python
        return sys.executable

    def run(self) -> None:
        while True:
            user_input = input("You : ")
            self.history.append({"role": "user", "content": user_input})
            self.memory.append_history("user", user_input)

            if self.pet_client:
                self.pet_client.running("思考中...")

            reply = self.runner.step(self.history)

            if self.pet_client:
                self.pet_client.done("回复完成")

            print(f"秦彻: {reply}\n")

            if self.voice.active.enabled:
                self.voice.output_text(reply)
