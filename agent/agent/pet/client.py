import json
import urllib.error
import urllib.request


class PetClient:
    def __init__(self, host: str = "127.0.0.1", port: int = 7700):
        self._base = f"http://{host}:{port}"

    def update(self, status: str, message: str = "", progress: float = 0.0) -> bool:
        payload = json.dumps({
            "status": status,
            "message": message,
            "progress": progress,
        }).encode()
        try:
            req = urllib.request.Request(
                f"{self._base}/status",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=2) as resp:
                return resp.status == 200
        except Exception:
            return False

    def idle(self, message: str = "") -> bool:
        return self.update("idle", message)

    def walk(self, message: str = "") -> bool:
        return self.update("walking", message)

    def running(self, message: str = "") -> bool:
        return self.update("running", message)

    def voice(self, message: str = "") -> bool:
        return self.update("voice", message)

    def waiting(self, message: str = "") -> bool:
        return self.update("waiting", message)

    def review(self, message: str = "") -> bool:
        return self.update("review", message)

    def done(self, message: str = "完成") -> bool:
        return self.update("done", message)

    def error(self, message: str = "出错了") -> bool:
        return self.update("error", message)

    def is_alive(self) -> bool:
        try:
            with urllib.request.urlopen(f"{self._base}/health", timeout=1):
                return True
        except Exception:
            return False