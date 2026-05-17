#!/usr/bin/env python3
"""
Digital Human QinChe - 一键启动脚本
====================================

此脚本将同时启动：
1. 后端 API 服务器 (agent/api_server.py)
2. 前端客户端 (npm start)
3. 桌宠服务 (自动由 API 服务器启动)

使用方法：
    python start_all.py
"""

import os
import sys
import time
import subprocess
import platform


def main():
    print("=" * 50)
    print("Digital Human QinChe - 一键启动脚本")
    print("=" * 50)
    print()

    venv_python = os.path.join(".venv", "Scripts", "python.exe")
    if platform.system() == "Linux":
        venv_python = os.path.join(".venv", "bin", "python")
    
    if not os.path.exists(venv_python):
        print("[错误] 虚拟环境不存在，请先运行 setup.ps1")
        input("按任意键退出...")
        sys.exit(1)

    print("[启动] 后端 API 服务器...")
    api_process = subprocess.Popen(
        [venv_python, "agent/api_server.py"],
        creationflags=subprocess.CREATE_NEW_CONSOLE if platform.system() == "Windows" else 0
    )

    time.sleep(3)

    print("[启动] 前端客户端...")
    frontend_process = subprocess.Popen(
        ["npm.cmd", "start"],
        cwd="frontend",
        creationflags=subprocess.CREATE_NEW_CONSOLE if platform.system() == "Windows" else 0
    )

    print()
    print("=" * 50)
    print("服务已启动！")
    print("后端 API: http://localhost:5000")
    print("前端页面: http://localhost:5173")
    print("桌宠服务: http://localhost:7700")
    print("=" * 50)
    print()
    print("按 Ctrl+C 停止所有服务...")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print()
        print("[停止] 正在停止服务...")

        if frontend_process.poll() is None:
            frontend_process.terminate()
            frontend_process.wait()
            print("[停止] 前端客户端已停止")

        if api_process.poll() is None:
            api_process.terminate()
            api_process.wait()
            print("[停止] 后端 API 已停止")

        print("[完成] 所有服务已停止")


if __name__ == "__main__":
    main()
