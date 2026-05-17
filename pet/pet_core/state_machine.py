import threading
from enum import Enum
from typing import Callable

from .events import EventBus, EVENT_STATE_CHANGED


class PetState(Enum):
    IDLE          = "idle"
    RUNNING       = "running"
    RUNNING_RIGHT = "running-right"
    RUNNING_LEFT  = "running-left"
    WAITING       = "waving"
    REVIEW        = "review"
    JUMPING       = "jumping"
    DONE          = "jumping"
    ERROR         = "failed"
    CUSTOM        = "custom"
    QA            = "qa"
    VOICE         = "voice"
    SIT           = "sit"
    SLEEP         = "sleep"
    WAKEUP        = "wakeup"
    TURN          = "turn"
    FALL          = "fall"
    LANDING       = "landing"


# JUMPING (done) and ERROR (failed) auto-return to IDLE after this many seconds
_TRANSIENT_STATES = {PetState.JUMPING, PetState.ERROR}
_TRANSIENT_DURATION = 1.5


class StateMachine:
    def __init__(self):
        self._state = PetState.IDLE
        self._message = ""
        self._bus = EventBus()
        self._return_timer: threading.Timer | None = None
        self._lock = threading.Lock()

    def transition(self, new_state: PetState, message: str = "") -> bool:
        with self._lock:
            if self._return_timer is not None:
                self._return_timer.cancel()
                self._return_timer = None
            old_state = self._state
            self._state = new_state
            self._message = message

        self._bus.emit(EVENT_STATE_CHANGED, {
            "from": old_state.value,
            "to": new_state.value,
            "message": message,
        })

        if new_state in _TRANSIENT_STATES:
            t = threading.Timer(_TRANSIENT_DURATION, lambda: self.transition(PetState.IDLE))
            t.daemon = True
            t.start()
            with self._lock:
                self._return_timer = t

        return True

    def current_state(self) -> PetState:
        return self._state

    def current_message(self) -> str:
        return self._message

    def subscribe(self, event: str, callback: Callable) -> None:
        self._bus.subscribe(event, callback)

    def unsubscribe(self, event: str, callback: Callable) -> None:
        self._bus.unsubscribe(event, callback)
