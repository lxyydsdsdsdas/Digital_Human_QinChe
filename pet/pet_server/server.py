import asyncio
import json
import threading
import time
from typing import Callable, List, Optional, Set

import aiohttp
from aiohttp import web

from pet_core.state_machine import StateMachine
from .protocol import StatusMessage


class PetServer:
    def __init__(self, sm: StateMachine, port: int = 7700):
        self._sm = sm
        self._port = port
        self._start_time = time.time()
        self._ws_clients: Set[web.WebSocketResponse] = set()
        self._thread: Optional[threading.Thread] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._stop_event: Optional[asyncio.Event] = None
        self._ready = threading.Event()

        # External callbacks — set after construction if needed
        self.switch_pet_cb:   Optional[Callable[[str], bool]] = None
        self.list_pets_cb:    Optional[Callable[[], List[dict]]] = None
        self.shutdown_cb:     Optional[Callable[[], None]] = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True, name="pet-server")
        self._thread.start()
        self._ready.wait(timeout=5.0)

    def stop(self) -> None:
        if self._loop and self._stop_event:
            self._loop.call_soon_threadsafe(self._stop_event.set)
        if self._thread:
            self._thread.join(timeout=3)

    def _run(self) -> None:
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        self._loop.run_until_complete(self._serve())

    async def _serve(self) -> None:
        app = web.Application()
        app.router.add_get("/health",      self._handle_health)
        app.router.add_get("/status",      self._handle_get_status)
        app.router.add_post("/status",     self._handle_post_status)
        app.router.add_get("/pets",        self._handle_list_pets)
        app.router.add_post("/pet/switch", self._handle_switch_pet)
        app.router.add_post("/shutdown",   self._handle_shutdown)
        app.router.add_get("/ws",          self._handle_ws)

        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", self._port)
        await site.start()
        self._ready.set()
        self._stop_event = asyncio.Event()
        await self._stop_event.wait()

    # ── HTTP handlers ──────────────────────────────────────────────────────

    async def _handle_health(self, request: web.Request) -> web.Response:
        return web.json_response({"ok": True})

    async def _handle_get_status(self, request: web.Request) -> web.Response:
        state = self._sm.current_state()
        return web.json_response({
            "state":   state.value,
            "message": self._sm.current_message(),
            "uptime":  round(time.time() - self._start_time, 1),
        })

    async def _handle_post_status(self, request: web.Request) -> web.Response:
        try:
            data = await request.json()
        except Exception:
            return web.json_response({"ok": False, "error": "invalid json"}, status=400)

        msg = StatusMessage.from_dict(data)
        new_state = msg.to_pet_state()
        self._sm.transition(new_state, msg.message)
        asyncio.ensure_future(self._broadcast({"type": "ack", "state": new_state.value}))
        return web.json_response({"ok": True, "state": new_state.value})

    async def _handle_shutdown(self, request: web.Request) -> web.Response:
        if self.shutdown_cb:
            self.shutdown_cb()
        return web.json_response({"ok": True})

    async def _handle_list_pets(self, request: web.Request) -> web.Response:
        pets = self.list_pets_cb() if self.list_pets_cb else []
        return web.json_response(pets)

    async def _handle_switch_pet(self, request: web.Request) -> web.Response:
        try:
            data = await request.json()
        except Exception:
            return web.json_response({"ok": False, "error": "invalid json"}, status=400)

        name = str(data.get("name", "")).strip()
        if not name:
            return web.json_response({"ok": False, "error": "missing name"}, status=400)

        if self.switch_pet_cb is None:
            return web.json_response({"ok": False, "error": "not supported"}, status=501)

        try:
            ok = self.switch_pet_cb(name)
            return web.json_response({"ok": ok})
        except FileNotFoundError:
            return web.json_response({"ok": False, "error": f"pet '{name}' not found"}, status=404)
        except Exception as e:
            return web.json_response({"ok": False, "error": str(e)}, status=500)

    # ── WebSocket handler ──────────────────────────────────────────────────

    async def _handle_ws(self, request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        self._ws_clients.add(ws)
        try:
            async for ws_msg in ws:
                if ws_msg.type == aiohttp.WSMsgType.TEXT:
                    try:
                        data = json.loads(ws_msg.data)
                        if data.get("type") == "status":
                            msg = StatusMessage.from_dict(data)
                            new_state = msg.to_pet_state()
                            self._sm.transition(new_state, msg.message)
                            await ws.send_json({"type": "ack", "state": new_state.value})
                    except Exception:
                        pass
                elif ws_msg.type in (aiohttp.WSMsgType.ERROR, aiohttp.WSMsgType.CLOSE):
                    break
        finally:
            self._ws_clients.discard(ws)
        return ws

    async def _broadcast(self, data: dict) -> None:
        dead = set()
        for ws in list(self._ws_clients):
            try:
                await ws.send_json(data)
            except Exception:
                dead.add(ws)
        self._ws_clients -= dead
