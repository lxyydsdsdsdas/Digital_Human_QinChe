# Agent 项目指南

这份文档面向接手本仓库的开发 Agent。目标是让后续修改更稳，不误删运行期记忆，也不把前后端、桌宠三套系统搅在一起。

## 项目定位

本项目是一个本地数字人应用：

- `agent/` 是 Python 后端与 Agent 核心。
- `frontend/` 是 React + Electron 客户端。
- `pet/` 是 PySide6 桌面宠物与宠物素材工具链。

优先保持现有架构，不要为小改动引入新的框架或重写模块边界。

## 工作前检查

1. 使用 UTF-8 读取文件，尤其是中文源码、模板和 Markdown。
2. 先读根目录 `README.md`，再读与任务相关的入口文件。
3. 不要清空或重建 `agent/memory/`，这里包含用户记忆、头像、表情、日记、事件和历史对话。
4. 不要提交或泄露 `agent/.env` 中的 API Key。
5. 本目录当前不一定是 Git 仓库，不能依赖 `git status` 判断变更来源。

## 关键入口

| 目标 | 文件 |
| --- | --- |
| 一键启动 | `start_all.py` |
| Flask API | `agent/api_server.py` |
| 命令行 Agent | `agent/agent.py` |
| Agent 主循环 | `agent/agent/loop.py` |
| 单轮模型调用与 tool use | `agent/agent/runner.py` |
| 记忆读写 | `agent/agent/memory.py` |
| System prompt 组装 | `agent/agent/context.py` |
| 技能加载 | `agent/agent/skills.py` |
| 前端 API 封装 | `frontend/src/api.ts` |
| 前端主界面 | `frontend/src/App.tsx` |
| Electron 主进程 | `frontend/electron/main.js` |
| 桌宠入口 | `pet/main.py` |
| 桌宠服务 | `pet/pet_server/server.py` |
| 桌宠状态机 | `pet/pet_core/state_machine.py` |

## 后端约定

- Flask 路由集中在 `agent/api_server.py`，新增 API 时同步更新 `frontend/src/api.ts`。
- 环境变量由 `python-dotenv` 加载，示例在 `agent/.env.example`。
- `AGENT_MODEL` 默认来自 `agent/agent/config.py`，不要在多个位置硬编码模型。
- 运行期文件使用 UTF-8 和 JSON/JSONL，写入时保留 `ensure_ascii=False`。
- `AgentSession` 负责把 HTTP 请求转为 `AgentLoop` 对话，不要绕过它直接改历史。
- 自动任务在 API 服务启动时注册：08:00 生成事件，23:00 生成日记。

## 前端约定

- 前端 API 基址在 `frontend/src/api.ts` 的 `API_BASE_URL`。
- UI 状态主要在 `frontend/src/App.tsx`，已有组件较集中，改动要小心避免牵连聊天、日记、朋友圈和设置页。
- 前端本地会用 `localStorage` 保存部分会话壳数据，真实 Agent 历史来自后端 `/api/history`。
- 新增后端字段时，同时更新 TypeScript interface。

## 桌宠约定

- 桌宠默认端口是 `7700`，仅监听 `127.0.0.1`。
- Agent 通过 `agent/agent/pet/client.py` 控制桌宠状态。
- 内置宠物放在 `pet/pet_window/assets/<name>/`，至少需要 `pet.json` 和 `spritesheet.webp`。
- 用户宠物目录是 `~/.agent-pet/pets/<name>/`。
- 不要随意改动 `pet/hatch-pet/` 工具链，除非任务明确要求生成或修复宠物素材。

## 记忆与隐私

以下路径视作用户数据：

- `agent/memory/history.jsonl`
- `agent/memory/MEMORY.md`
- `agent/memory/diary/`
- `agent/memory/events/`
- `agent/memory/moments/`
- `agent/memory/avatars/`
- `agent/memory/emojis/`
- `agent/memory/audio/`

修改功能时可以读这些文件理解数据格式，但不要删除、清空、格式化或批量迁移，除非用户明确要求。

## 推荐验证

按改动范围选择验证：

```powershell
# Python 语法检查
.\.venv\Scripts\python.exe -m compileall agent pet

# 后端健康检查，需先启动 agent/api_server.py
Invoke-RestMethod http://127.0.0.1:5000/api/health

# 前端构建
cd frontend
npm run build

# 桌宠健康检查，需先启动 pet/main.py
Invoke-RestMethod http://127.0.0.1:7700/health
```

涉及网络模型、语音或图片生成的功能，可能需要有效 API Key 和外网访问。

## 常见任务路线

- **改聊天行为**：先看 `templates/`，再看 `runner.py` 和 `session.py`。
- **改记忆逻辑**：先看 `memory.py`、`compactor.py`、`context.py`。
- **新增 API**：改 `api_server.py`，再改 `frontend/src/api.ts`，最后接 UI。
- **改日记/朋友圈/事件**：分别看 `diary.py`、`moment.py`、`event.py`，注意启动补生成逻辑。
- **改语音**：看 `voice.py` 和 `session.py` 的 `synthesize_speech`。
- **改桌宠互动**：看 `agent/agent/pet/client.py`、`pet_server/server.py` 和 `state_machine.py`。

## 风格要求

- 代码改动保持局部、可解释、兼容现有数据格式。
- 中文文档使用简洁中文，命令优先给 PowerShell 示例。
- 不要把 `node_modules/`、`.venv/`、`frontend/dist/`、运行期记忆或日志写入文档里的“应提交内容”。
- 新增配置必须同步补充 `.env.example` 和 README。
- 涉及用户数据或密钥的改动，默认采取保守策略。
