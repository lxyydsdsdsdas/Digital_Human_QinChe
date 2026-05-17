from dataclasses import dataclass

from pet_core.state_machine import PetState


@dataclass
class StatusMessage:
    status: str
    message: str = ""
    agent_id: str = ""
    progress: float = 0.0

    _MAPPING = {
        "idle":          PetState.IDLE,
        "running":       PetState.RUNNING,
        "running-right": PetState.RUNNING_RIGHT,
        "running-left":  PetState.RUNNING_LEFT,
        "waiting":       PetState.WAITING,
        "review":        PetState.REVIEW,
        "done":          PetState.DONE,
        "jumping":       PetState.JUMPING,
        "error":         PetState.ERROR,
        "failed":        PetState.ERROR,
        "custom":        PetState.CUSTOM,
        "qa":            PetState.QA,
        "voice":         PetState.VOICE,
        "sit":           PetState.SIT,
        "sleep":         PetState.SLEEP,
        "wakeup":        PetState.WAKEUP,
        "turn":          PetState.TURN,
        "fall":          PetState.FALL,
        "landing":       PetState.LANDING,
    }

    def to_pet_state(self) -> PetState:
        return self._MAPPING.get(self.status, PetState.IDLE)

    @classmethod
    def from_dict(cls, data: dict) -> "StatusMessage":
        return cls(
            status=str(data.get("status", "idle")),
            message=str(data.get("message", "")),
            agent_id=str(data.get("agent_id", "")),
            progress=float(data.get("progress", 0.0)),
        )
