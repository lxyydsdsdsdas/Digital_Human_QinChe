import argparse
import os
import subprocess
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from pet_core.state_machine import StateMachine
from pet_server.server import PetServer
from pet_window.window import PetWindow

_HERE = os.path.dirname(os.path.abspath(__file__))
BUILTIN_PETS_DIR = os.path.join(_HERE, "pet_window", "assets")
DEFAULT_PET_DIR = os.path.join(BUILTIN_PETS_DIR, "default")
USER_PETS_DIR = os.path.join(os.path.expanduser("~"), ".agent-pet", "pets")


def find_pet_dir(pet_name: str) -> str:
    # 1. built-in assets/<name>
    builtin = os.path.join(BUILTIN_PETS_DIR, pet_name)
    if os.path.isdir(builtin):
        return builtin
    # 2. user ~/.agent-pet/pets/<name>
    user_dir = os.path.join(USER_PETS_DIR, pet_name)
    if os.path.isdir(user_dir):
        return user_dir
    raise FileNotFoundError(
        f"找不到宠物 '{pet_name}'，请检查 pet_window/assets/{pet_name}/ 或 ~/.agent-pet/pets/{pet_name}/"
    )


def list_pets() -> list:
    pets = []
    if os.path.isdir(BUILTIN_PETS_DIR):
        for name in sorted(os.listdir(BUILTIN_PETS_DIR)):
            d = os.path.join(BUILTIN_PETS_DIR, name)
            if os.path.isdir(d) and os.path.exists(os.path.join(d, "pet.json")):
                pets.append({"name": name, "path": d})
    if not any(p["name"] == "default" for p in pets):
        pets.insert(0, {"name": "default", "path": DEFAULT_PET_DIR})
    if os.path.isdir(USER_PETS_DIR):
        for name in sorted(os.listdir(USER_PETS_DIR)):
            d = os.path.join(USER_PETS_DIR, name)
            if os.path.isdir(d):
                pets.append({"name": name, "path": d})
    return pets


def ensure_sprite(pet_dir: str) -> None:
    if not os.path.exists(os.path.join(pet_dir, "spritesheet.webp")):
        print("未找到精灵图，正在生成占位图像...")
        subprocess.run(
            [sys.executable, os.path.join(_HERE, "scripts", "make_placeholder_sprite.py")],
            check=True,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="agent-pet 桌宠")
    parser.add_argument("--pet",  default="default", help="宠物名称（默认 default）")
    parser.add_argument("--port", type=int, default=7700, help="HTTP/WebSocket 端口（默认 7700）")
    args = parser.parse_args()

    port = int(os.environ.get("AGENT_PET_PORT", args.port))
    pet_dir = find_pet_dir(args.pet)
    ensure_sprite(pet_dir)

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    sm = StateMachine()

    server = PetServer(sm, port=port)
    server.list_pets_cb = list_pets
    server.start()

    window = PetWindow(sm, pet_dir)

    # Wire pet-switch callback after window is created
    def _switch_pet(name: str) -> bool:
        new_dir = find_pet_dir(name)   # raises FileNotFoundError if missing
        window.switch_pet(new_dir)
        return True

    server.switch_pet_cb = _switch_pet
    server.shutdown_cb   = app.quit

    print(f"agent-pet  ->  http://127.0.0.1:{port}")
    print("  POST /status        {\"status\": \"running\", \"message\": \"...\"}")
    print("  POST /pet/switch    {\"name\": \"my-cat\"}")
    print("  GET  /pets")
    print("  Right-click the pet to exit")

    screen = app.primaryScreen().availableGeometry()
    window.move(
        screen.right()  - window.width()  - 20,
        screen.bottom() - window.height() - 20,
    )
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
