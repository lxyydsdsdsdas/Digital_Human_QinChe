from __future__ import annotations

from pathlib import Path
from .tools.registry import ToolRegistry


class AgentRunner:
    def __init__(
        self,
        client,
        model: str,
        registry: ToolRegistry,
        system_prompt: str,
        max_tokens: int = 1000,
        memory_store=None,
        token_tracker=None,
        compactor=None,
        context_builder=None,
        max_context: int = 200_000,
        compact_threshold: float = 0.7,
    ):
        self.client = client
        self.model = model
        self.registry = registry
        self.system_prompt = system_prompt
        self.max_tokens = max_tokens
        self.memory_store = memory_store
        self.token_tracker = token_tracker
        self.compactor = compactor
        self.context_builder = context_builder
        self.max_context = max_context
        self.compact_threshold = compact_threshold
        self._msg_count = 0
        self._last_inject_count = 0
        self._last_inject_type: str | None = None

    def step(self, history: list) -> str:
        """Run one full turn (user→...→final-text). Mutates `history` in place."""
        while True:
            user_msg = history[-1].get("content", "") if history else ""

            if self.context_builder:
                system_prompt, self._last_inject_count, self._last_inject_type = \
                    self.context_builder.build_dynamic_system_prompt(
                        self.system_prompt,
                        user_msg,
                        self._msg_count,
                        self._last_inject_count,
                        self._last_inject_type,
                    )
                self._msg_count += 1
            else:
                system_prompt = self.system_prompt

            # print(f"[System Prompt]\n{system_prompt}\n{'='*60}\n")
            # print(f"[Messages]\n{history}\n{'='*60}\n")
            message = self.client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                system=system_prompt,
                tools=self.registry.get_definitions(),
                messages=history,
            )
            if self.token_tracker:
                self.token_tracker.record(self.model, message.usage)
            history.append({"role": "assistant", "content": message.content})

            if message.stop_reason != "tool_use":
                reply = next(b.text for b in message.content if b.type == "text")
                if self.memory_store:
                    self.memory_store.append_history("assistant", reply)
                self._maybe_compact(history)
                return reply

            tool_results = []
            for block in message.content:
                if block.type != "tool_use":
                    continue
                content = self.registry.execute(block.name, block.input)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": content,
                })

            history.append({"role": "user", "content": tool_results})

    def _maybe_compact(self, history: list) -> None:
        if not (self.compactor and self.token_tracker):
            return
        if not self.token_tracker.should_compact(self.max_context, self.compact_threshold):
            return
        history[:] = self.compactor.compact(history)
