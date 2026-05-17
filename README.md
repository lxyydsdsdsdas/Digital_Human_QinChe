# QinChe数字人
QinChe数字人是一个本地运行的数字人陪伴项目，包含 AI 对话、长期记忆、日记、朋友圈动态、表情包、语音合成和桌面宠物。项目由 Python Agent 后端、React + Electron 前端、PySide6 桌宠三部分组成。

## 项目能力

- **AI 对话**：基于 Anthropic SDK 调用 Claude/兼容 Anthropic 协议的模型，支持多轮上下文与工具调用。
- **记忆系统**：保存原始对话、情景记忆、长期记忆，并在上下文过长时自动压缩。
- **日记与事件**：启动时补生成昨日内容，定时生成每日事件和日记。
- **朋友圈动态**：根据事件和记忆生成动态，可调用通义万相生成配图。
- **图像理解与表情包**：支持 GIF/图片发送、图片内容识别、本地/网络表情包管理。
- **语音输出**：通过 RunningHub TTS 生成语音消息。
- **桌宠陪伴**：PySide6 桌面宠物，提供 HTTP/WebSocket 控制接口，可随 Agent 状态变化切换动作。

## 技术栈

| 模块 | 技术 |
| --- | --- |
| Agent 后端 | Python 3.12, Flask, Anthropic SDK, APScheduler |
| 前端客户端 | React 18, TypeScript, Vite, Tailwind CSS, Electron |
| 桌宠 | PySide6, aiohttp, WebSocket |
| 图像/语音 | DashScope/通义千问视觉、通义万相、RunningHub TTS |

## 目录结构

```text
Digital_Human_QinChe/
├── agent/
│   ├── agent/                 # Agent 核心：循环、上下文、记忆、工具、语音、技能
│   ├── skills/                # 可插拔技能，入口为各技能的 SKILL.md
│   ├── templates/             # System prompt、角色、人设、用户偏好模板
│   ├── memory/                # 运行期记忆、头像、表情包、日记、事件、朋友圈数据
│   ├── api_server.py          # Flask API 服务
│   ├── agent.py               # 命令行 Agent 入口
│   └── .env.example           # 环境变量示例
├── frontend/
│   ├── src/                   # React 前端
│   ├── electron/              # Electron 主进程与预加载脚本
│   └── package.json
├── pet/
│   ├── main.py                # 桌宠入口
│   ├── pet_core/              # 状态机
│   ├── pet_server/            # 桌宠 HTTP/WebSocket 服务
│   ├── pet_window/            # 桌宠窗口与素材
│   └── hatch-pet/             # 桌宠素材生成/打包流程
├── requirements.txt
├── start_all.py               # 一键启动脚本
└── Agent.md                   # 给后续开发 Agent 的项目指南
```

## 快速开始

### 1. 准备环境

- Windows 10/11
- Python 3.12+
- Node.js 18+
- 可用的 Anthropic API Key，或兼容 Anthropic 协议的代理/模型服务

### 2. 安装 Python 依赖

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. 安装前端依赖

```powershell
cd frontend
npm install
cd ..
```

### 4. 配置环境变量

```powershell
copy agent\.env.example agent\.env
```

按需编辑 `agent\.env`：

```env
ANTHROPIC_API_KEY=your_api_key_here
ANTHROPIC_BASE_URL=https://api.deepseek.com/anthropic
AGENT_MODEL=deepseek-v4-flash

QIANWEN_API_KEY=your_qianwen_key_here
QIANWEN_VISION_MODEL=qwen3-vl-flash
WANX_MODEL=wanx2.1-t2i-turbo

RUNNINGHUB_API_KEY=your_runninghub_key_here
RUNNINGHUB_APP_ID=2050940764141699074
RUNNINGHUB_NODE_ID=9
VOICE_MODE=tts

PET_ENABLED=true
PET_PORT=7700
PET_DIR=pet
PET_AUTO_START=true
```

最小可运行配置只需要 `ANTHROPIC_API_KEY`。图像理解、朋友圈配图和语音能力没有对应 Key 时会降级或不可用。

### 5. 启动

推荐使用一键启动：

```powershell
.\.venv\Scripts\python.exe start_all.py
```

它会启动：

- 后端 API：`http://127.0.0.1:5000`
- 前端开发服务/Electron：`http://localhost:5173`
- 桌宠服务：`http://127.0.0.1:7700`

也可以手动分开启动：

```powershell
# 终端 1：后端
.\.venv\Scripts\python.exe agent\api_server.py

# 终端 2：前端 + Electron
cd frontend
npm start

# 终端 3：桌宠，可选
.\.venv\Scripts\python.exe pet\main.py --port 7700
```

## 常用脚本

```powershell
# 前端开发
cd frontend
npm run dev

# 前端构建
cd frontend
npm run build

# Electron 开发模式
cd frontend
npm run electron:dev

# 命令行 Agent
.\.venv\Scripts\python.exe agent\agent.py
```

## API 概览

### Agent 与会话

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `POST` | `/api/chat` | 发送消息，返回 Agent 回复，可选语音 |
| `GET` | `/api/history?session_id=default&offset=0&limit=20` | 分页读取历史 |
| `POST` | `/api/reset` | 清空指定会话内存 |
| `GET` | `/api/health` | 后端健康检查 |

`POST /api/chat` 示例：

```json
{
  "message": "你好",
  "session_id": "ai-assistant",
  "generate_audio": false,
  "gif_url": ""
}
```

### 配置、联系人与素材

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET/POST` | `/api/config` | 读取/保存 API Key，返回时会脱敏 |
| `GET/POST` | `/api/contacts` | 读取/保存联系人 |
| `GET/POST` | `/api/user-profile` | 读取/保存用户资料 |
| `POST` | `/api/upload-avatar` | 上传联系人头像 |
| `GET` | `/api/stickers` | 获取表情包分类 |
| `GET` | `/api/search-gifs` | 搜索网络 GIF |
| `POST` | `/api/save-gif` | 保存网络 GIF |
| `POST` | `/api/upload-local-emoji` | 上传本地表情 |

### 日记、事件与朋友圈

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/api/event` | 获取今日事件 |
| `GET` | `/api/event/<date>` | 获取指定日期事件 |
| `POST` | `/api/event/generate` | 生成指定日期事件 |
| `GET` | `/api/diary` | 获取日记列表 |
| `GET` | `/api/diary/<date>` | 获取指定日期日记 |
| `POST` | `/api/diary/generate` | 生成指定日期日记 |
| `GET` | `/api/moments` | 分页获取朋友圈动态 |
| `POST` | `/api/moments/generate` | 生成朋友圈动态 |

### 桌宠服务

桌宠服务默认监听 `127.0.0.1:7700`：

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/health` | 健康检查 |
| `GET/POST` | `/status` | 获取/设置桌宠状态 |
| `GET` | `/pets` | 列出可用宠物 |
| `POST` | `/pet/switch` | 切换宠物 |
| `GET` | `/ws` | WebSocket 状态通道 |

## 记忆与数据

运行期数据集中在 `agent/memory/`：

- `history.jsonl`：原始对话历史。
- `MEMORY.md`：长期记忆，会注入 system prompt。
- `YYYY-MM-DD.md`：按日生成的情景记忆。
- `diary/*.json`：日记。
- `events/*.json`：每日事件。
- `moments/moments.jsonl`：朋友圈动态。
- `avatars/`、`emojis/`、`audio/`：头像、表情与语音文件。

这些文件通常包含私人数据，不建议提交到版本库。

## 开发注意事项

- 读取中文文件时请显式使用 UTF-8，例如 PowerShell：`Get-Content -Encoding UTF8 README.md`。
- 后端默认从 `agent/.env` 加载配置，前端 API 地址硬编码在 `frontend/src/api.ts` 的 `API_BASE_URL`。
- `agent/api_server.py` 会在启动时补生成昨日的日记、朋友圈和事件，也会启动定时任务。
- 修改 Agent 角色时优先改 `agent/templates/SOUL.md`、`agent/templates/USER.md` 和 `agent/templates/agent/*.md`。
- 新增技能放在 `agent/skills/<skill-name>/SKILL.md`，由 `SkillsLoader` 按需加载。
- 桌宠内置素材位于 `pet/pet_window/assets/default` 和 `pet/pet_window/assets/miku`。

## 故障排查

- **PowerShell 显示中文乱码**：命令中加 `-Encoding UTF8`，或设置终端为 UTF-8。
- **后端提示缺少 API Key**：检查 `agent/.env` 是否存在，变量名是否与 `.env.example` 一致。
- **前端无法对话**：确认 Flask 后端在 `127.0.0.1:5000`，并检查浏览器/Electron 控制台网络请求。
- **桌宠没有出现**：确认 `PET_ENABLED=true`、`PET_DIR=pet`，或单独运行 `pet\main.py --port 7700`。
- **语音不可用**：确认 `VOICE_MODE=tts` 且 `RUNNINGHUB_API_KEY` 有效。

## 许可证

MIT License
