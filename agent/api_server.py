"""
API Server for Claude Agent - Flask路由层
"""
import os
import sys
import json
import base64
import hashlib
import random
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from flask import Flask, request, jsonify, send_file, Response
from flask_cors import CORS

# 设置标准输出为UTF-8编码，解决Windows终端乱码问题
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')

from agent.config import (
    BASE_DIR, EMOJI_DIR, QINCHE_STICKER_DIR, AUDIO_DIR, AVATARS_DIR,
    CONTACTS_FILE, USER_PROFILE_FILE, DIARY_DIR, MOMENTS_DIR, MOMENTS_FILE,
    EVENT_DIR,
)

MOMENTS_IMAGE_DIR = MOMENTS_DIR / "images"
MOMENTS_IMAGE_DIR.mkdir(exist_ok=True)

ENV_FILE = BASE_DIR / ".env"

from agent.session import get_or_create_session, sessions_lock, sessions
from agent.vision import analyze_image
from agent.diary import generate_diary
from agent.moment import generate_moment
from agent.event import generate_event, get_event
from agent import config as agent_config

app = Flask(__name__)
CORS(app)


@app.route('/api/chat', methods=['POST'])
def chat():
    data = request.get_json()
    message = data.get('message', '')
    session_id = data.get('session_id', 'default')
    generate_audio = data.get('generate_audio', False)
    gif_url = data.get('gif_url', '')

    if not message and not gif_url:
        return jsonify({'error': 'Message or GIF is required'}), 400

    try:
        display_message = message
        image_description = None
        if gif_url:
            image_description = analyze_image(gif_url)
            if image_description:
                if message:
                    display_message = f"{message}\n\n图片内容为：{image_description}"
                else:
                    display_message = f"图片内容为：{image_description}"

        session = get_or_create_session(session_id)
        reply, _, sticker = session.chat(display_message, image_url=gif_url if gif_url else None, image_description=image_description, original_message=message)

        audio_url = None
        if generate_audio and reply:
            audio_path = session.synthesize_speech(reply)
            if audio_path:
                from agent.session import get_audio_url
                audio_url = get_audio_url(audio_path)
                session.update_last_assistant_audio(audio_url)

        response_data = {
            'response': reply,
            'session_id': session_id,
            'audio_url': audio_url
        }
        if sticker:
            response_data['sticker'] = sticker

        return jsonify(response_data)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/audio/<filename>')
def get_audio(filename: str):
    audio_path = AUDIO_DIR / filename
    if not audio_path.exists():
        return jsonify({'error': 'Audio not found'}), 404

    def generate():
        with open(audio_path, 'rb') as f:
            while chunk := f.read(8192):
                yield chunk

    return Response(generate(), mimetype='audio/mpeg',
                    headers={'Content-Disposition': f'attachment; filename={filename}'})


@app.route('/api/audio/stream/<filename>')
def stream_audio(filename: str):
    audio_path = AUDIO_DIR / filename
    if not audio_path.exists():
        return jsonify({'error': 'Audio not found'}), 404
    return send_file(audio_path, mimetype='audio/mpeg')


@app.route('/api/reset', methods=['POST'])
def reset():
    data = request.get_json() or {}
    session_id = data.get('session_id', 'default')

    with sessions_lock:
        if session_id in sessions:
            sessions[session_id].loop.history = []
        return jsonify({'status': 'reset', 'session_id': session_id})


@app.route('/api/history', methods=['GET'])
def get_history():
    session_id = request.args.get('session_id', 'default')
    offset = int(request.args.get('offset', 0))
    limit = int(request.args.get('limit', 20))

    session = get_or_create_session(session_id)
    history_file = session.loop.memory.history_file

    if not history_file.exists():
        return jsonify({'messages': [], 'total': 0, 'has_more': False, 'offset': offset, 'limit': limit})

    all_messages = []
    with open(history_file, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
                if row.get('role') in ('user', 'assistant'):
                    msg = {
                        'role': row['role'],
                        'content': row['content'],
                        'timestamp': row.get('ts', '')
                    }
                    if row.get('audio_url'):
                        msg['audio_url'] = row['audio_url']
                    if row.get('image_url'):
                        msg['image_url'] = row['image_url']
                    if row.get('image_description'):
                        msg['image_description'] = row['image_description']
                    if row.get('sticker'):
                        msg['sticker'] = row['sticker']
                    all_messages.append(msg)
            except json.JSONDecodeError:
                continue

    total = len(all_messages)
    all_messages.reverse()
    messages = all_messages[offset:offset + limit]
    has_more = offset + limit < total

    return jsonify({
        'messages': messages,
        'total': total,
        'has_more': has_more,
        'offset': offset,
        'limit': limit
    })


@app.route('/api/search-gifs', methods=['GET'])
def search_gifs():
    query = request.args.get('q', '')
    limit = request.args.get('limit', 20, type=int)

    if not query:
        return jsonify({'results': []})

    try:
        import urllib.parse
        import urllib.request

        api_id = os.environ.get('APIHZ_ID', '88888888')
        api_key = os.environ.get('APIHZ_KEY', '88888888')
        encoded_query = urllib.parse.quote(query)
        url = f'https://cn.apihz.cn/api/img/apihzbqb.php?id={api_id}&key={api_key}&type=2&words={encoded_query}&limit={limit}'

        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read().decode())

        if data.get('code') != 200:
            return jsonify({'results': [], 'error': data.get('msg', 'API error')})

        results = []
        for idx, img_url in enumerate(data.get('res', [])):
            clean_url = img_url.replace('\\/', '/')
            results.append({
                'id': f'apihz_{idx}_{hash(query)}',
                'title': query,
                'preview': clean_url,
                'url': clean_url,
            })

        return jsonify({'results': results})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/save-gif', methods=['POST'])
def save_gif():
    data = request.get_json()
    gif_url = data.get('url', '')
    title = data.get('title', '')

    if not gif_url:
        return jsonify({'error': 'GIF URL is required'}), 400

    try:
        import urllib.request

        gif_hash = hashlib.md5(gif_url.encode()).hexdigest()[:12]
        filename = f"{gif_hash}.gif"
        filepath = EMOJI_DIR / filename

        if not filepath.exists():
            req = urllib.request.Request(gif_url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=15) as response:
                gif_data = response.read()
                with open(filepath, 'wb') as f:
                    f.write(gif_data)

        saved_url = f"/api/emoji/{filename}"

        metadata_file = EMOJI_DIR / "metadata.json"
        metadata = {}
        if metadata_file.exists():
            with open(metadata_file, 'r', encoding='utf-8') as f:
                metadata = json.load(f)

        metadata[filename] = {
            'title': title,
            'url': saved_url,
            'original_url': gif_url,
        }

        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)

        return jsonify({'success': True, 'filename': filename, 'url': saved_url})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/upload-local-emoji', methods=['POST'])
def upload_local_emoji():
    data = request.get_json()
    image_data = data.get('image', '')
    filename = data.get('filename', 'emoji')

    if not image_data:
        return jsonify({'error': 'Image data is required'}), 400

    try:
        if image_data.startswith('data:image'):
            header, encoded = image_data.split(',', 1)
            ext = 'png'
            if 'jpeg' in header or 'jpg' in header:
                ext = 'jpg'
            elif 'gif' in header:
                ext = 'gif'
            elif 'webp' in header:
                ext = 'webp'
            image_bytes = base64.b64decode(encoded)
        else:
            return jsonify({'error': 'Invalid image format'}), 400

        name_without_ext = os.path.splitext(filename)[0]
        safe_name = hashlib.md5(name_without_ext.encode()).hexdigest()[:8]
        new_filename = f"{safe_name}.{ext}"
        filepath = EMOJI_DIR / new_filename

        with open(filepath, 'wb') as f:
            f.write(image_bytes)

        saved_url = f"/api/emoji/{new_filename}"

        metadata_file = EMOJI_DIR / "metadata.json"
        metadata = {}
        if metadata_file.exists():
            with open(metadata_file, 'r', encoding='utf-8') as f:
                metadata = json.load(f)

        metadata[new_filename] = {
            'title': name_without_ext,
            'url': saved_url,
            'original_url': f'local://{filename}',
        }

        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)

        return jsonify({'success': True, 'filename': new_filename, 'url': saved_url})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/saved-gifs', methods=['GET'])
def get_saved_gifs():
    try:
        metadata_file = EMOJI_DIR / "metadata.json"
        if not metadata_file.exists():
            return jsonify({'gifs': []})

        with open(metadata_file, 'r', encoding='utf-8') as f:
            metadata = json.load(f)

        gifs = []
        for filename, info in metadata.items():
            filepath = EMOJI_DIR / filename
            if filepath.exists():
                gifs.append({
                    'id': filename,
                    'title': info.get('title', ''),
                    'url': info.get('url', ''),
                })

        return jsonify({'gifs': gifs})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/emoji/<filename>', methods=['GET'])
def serve_emoji(filename):
    filepath = EMOJI_DIR / filename
    if not filepath.exists():
        return jsonify({'error': 'File not found'}), 404

    ext = filename.split('.')[-1].lower()
    mimetype = 'image/gif'
    if ext in ('jpg', 'jpeg'):
        mimetype = 'image/jpeg'
    elif ext == 'png':
        mimetype = 'image/png'
    elif ext == 'webp':
        mimetype = 'image/webp'

    return send_file(filepath, mimetype=mimetype)


@app.route('/api/sticker/qinche/<filename>', methods=['GET'])
def serve_qinche_sticker(filename):
    filepath = QINCHE_STICKER_DIR / filename
    if not filepath.exists():
        return jsonify({'error': 'Sticker not found'}), 404

    ext = filename.split('.')[-1].lower()
    mimetype = 'image/gif'
    if ext in ('jpg', 'jpeg'):
        mimetype = 'image/jpeg'
    elif ext == 'png':
        mimetype = 'image/png'
    elif ext == 'webp':
        mimetype = 'image/webp'

    return send_file(filepath, mimetype=mimetype)


@app.route('/api/contacts', methods=['GET'])
def get_contacts():
    try:
        if not CONTACTS_FILE.exists():
            return jsonify({'contacts': []})
        with open(CONTACTS_FILE, 'r', encoding='utf-8') as f:
            contacts = json.load(f)
        return jsonify({'contacts': contacts})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/contacts', methods=['POST'])
def save_contacts():
    try:
        data = request.get_json()
        contacts = data.get('contacts', [])
        with open(CONTACTS_FILE, 'w', encoding='utf-8') as f:
            json.dump(contacts, f, ensure_ascii=False, indent=2)
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/upload-avatar', methods=['POST'])
def upload_avatar():
    try:
        data = request.get_json()
        image_data = data.get('image')
        contact_id = data.get('contactId', 'unknown')

        if not image_data:
            return jsonify({'error': 'No image data'}), 400

        if image_data.startswith('data:image'):
            header, encoded = image_data.split(',', 1)
            ext = 'png'
            if 'jpeg' in header or 'jpg' in header:
                ext = 'jpg'
            elif 'gif' in header:
                ext = 'gif'
            image_bytes = base64.b64decode(encoded)
        else:
            return jsonify({'error': 'Invalid image format'}), 400

        filename = f"{contact_id}.{ext}"
        filepath = AVATARS_DIR / filename
        with open(filepath, 'wb') as f:
            f.write(image_bytes)

        avatar_url = f"/api/avatar/{filename}"
        return jsonify({'success': True, 'url': avatar_url})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/avatar/<filename>', methods=['GET'])
def serve_avatar(filename):
    filepath = AVATARS_DIR / filename
    if not filepath.exists():
        return jsonify({'error': 'Avatar not found'}), 404
    response = send_file(filepath, mimetype='image/png')
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    return response


@app.route('/api/user-profile', methods=['GET'])
def get_user_profile():
    try:
        if not USER_PROFILE_FILE.exists():
            return jsonify({'profile': {'name': '我', 'avatarUrl': None}})
        with open(USER_PROFILE_FILE, 'r', encoding='utf-8') as f:
            profile = json.load(f)
        return jsonify({'profile': profile})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/user-profile', methods=['POST'])
def save_user_profile():
    try:
        data = request.get_json()
        profile = data.get('profile', {})

        avatar_url = profile.get('avatarUrl')
        if avatar_url and avatar_url.startswith('data:'):
            header, encoded = avatar_url.split(',', 1)
            ext = 'png'
            if 'jpeg' in header or 'jpg' in header:
                ext = 'jpg'
            elif 'gif' in header:
                ext = 'gif'
            image_bytes = base64.b64decode(encoded)

            filename = f"user_profile.{ext}"
            filepath = AVATARS_DIR / filename
            with open(filepath, 'wb') as f:
                f.write(image_bytes)
            profile['avatarUrl'] = f"/api/avatar/{filename}"

        with open(USER_PROFILE_FILE, 'w', encoding='utf-8') as f:
            json.dump(profile, f, ensure_ascii=False, indent=2)

        return jsonify({'success': True, 'profile': profile})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/stickers', methods=['GET'])
def get_stickers():
    try:
        from agent.sticker_selector import StickerSelector
        selector = StickerSelector()

        result = []
        categories = selector.get_all_categories()
        if categories:
            for cat_name, cat_data in categories.items():
                cat_stickers = []
                for sticker in cat_data.get("stickers", []):
                    cat_stickers.append({
                        "id": sticker["id"],
                        "title": sticker["title"],
                        "url": f"/api/sticker/qinche/{sticker['filename']}",
                        "filename": sticker["filename"]
                    })
                result.append({
                    "category": cat_name,
                    "description": cat_data.get("description", ""),
                    "stickers": cat_stickers
                })

        available_stickers = selector.get_available_stickers()
        if available_stickers:
            result.append({
                "category": "自动扫描",
                "description": "自动从 qinche 目录扫描到的表情包",
                "stickers": available_stickers
            })

        return jsonify({"categories": result})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/stickers/category/<category>', methods=['GET'])
def get_stickers_by_category(category):
    try:
        from agent.sticker_selector import StickerSelector
        selector = StickerSelector()
        stickers = selector.get_category_stickers(category)

        result = []
        for sticker in stickers:
            result.append({
                "id": sticker["id"],
                "title": sticker["title"],
                "url": f"/api/sticker/qinche/{sticker['filename']}",
                "filename": sticker["filename"]
            })

        return jsonify({"category": category, "stickers": result})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/stickers/select', methods=['POST'])
def select_sticker():
    try:
        from agent.sticker_selector import StickerSelector
        data = request.get_json() or {}
        message = data.get('message', '')

        selector = StickerSelector()

        if message:
            sticker = selector.get_sticker_for_message(message)
        else:
            sticker = selector.select_sticker()

        if sticker:
            return jsonify({"sticker": sticker})
        return jsonify({"sticker": None})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok'})


# ─── 配置路由 ──────────────────────────────────────────────────────────────────

def _write_env_file(env_path, updates: dict):
    """Update key-value pairs in a .env file, preserving existing lines and comments."""
    if env_path.exists():
        with open(env_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
    else:
        lines = []

    updated_keys = set()
    new_lines = []

    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith('#'):
            new_lines.append(line)
            continue
        if '=' in stripped:
            key = stripped.split('=', 1)[0].strip()
            if key in updates:
                new_lines.append(f'{key}={updates[key]}\n')
                updated_keys.add(key)
            else:
                new_lines.append(line)
        else:
            new_lines.append(line)

    for key, value in updates.items():
        if key not in updated_keys:
            new_lines.append(f'{key}={value}\n')

    with open(env_path, 'w', encoding='utf-8') as f:
        f.writelines(new_lines)


@app.route('/api/config', methods=['GET'])
def get_config():
    """Return current API configuration (keys masked)."""
    def _mask(key: str) -> str:
        if not key:
            return ''
        if len(key) <= 4:
            return '*' * len(key)
        return '*' * (len(key) - 4) + key[-4:]

    return jsonify({
        'anthropic_api_key': _mask(agent_config.ANTHROPIC_API_KEY),
        'runninghub_api_key': _mask(agent_config.RUNNINGHUB_API_KEY),
        'qianwen_api_key': _mask(agent_config.QIANWEN_API_KEY),
    })


@app.route('/api/config', methods=['POST'])
def save_config():
    """Save API configuration to .env, os.environ, and agent.config module."""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400

        updates = {}

        if 'anthropic_api_key' in data and data['anthropic_api_key']:
            val = data['anthropic_api_key'].strip()
            if val and not val.startswith('***'):
                updates['ANTHROPIC_API_KEY'] = val

        if 'runninghub_api_key' in data and data['runninghub_api_key']:
            val = data['runninghub_api_key'].strip()
            if val and not val.startswith('***'):
                updates['RUNNINGHUB_API_KEY'] = val

        if 'qianwen_api_key' in data and data['qianwen_api_key']:
            val = data['qianwen_api_key'].strip()
            if val and not val.startswith('***'):
                updates['QIANWEN_API_KEY'] = val

        if not updates:
            return jsonify({'success': True, 'message': 'No changes to save'})

        for key, value in updates.items():
            os.environ[key] = value
        for key, value in updates.items():
            setattr(agent_config, key, value)
        _write_env_file(ENV_FILE, updates)

        if 'RUNNINGHUB_API_KEY' in updates:
            with sessions_lock:
                for session in sessions.values():
                    tts = getattr(session.loop.voice, '_channels', {}).get('tts')
                    if tts and hasattr(tts, '_api_key'):
                        tts._api_key = updates['RUNNINGHUB_API_KEY']
                        print(f"[config] 已更新 voice 实例的 RUNNINGHUB_API_KEY")

        return jsonify({'success': True, 'updated': list(updates.keys())})
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


# ─── 日记路由 ──────────────────────────────────────────────────────────────────

@app.route('/api/diary', methods=['GET'])
def get_diary_list():
    try:
        entries = []
        for fp in sorted(DIARY_DIR.glob('*.json'), reverse=True):
            with open(fp, 'r', encoding='utf-8') as f:
                e = json.load(f)
            entries.append({
                'date': e['date'],
                'stage': e.get('stage', ''),
                'emotion_snapshot': e.get('emotion_snapshot', {}),
            })
        return jsonify({'entries': entries})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/diary/generate', methods=['POST'])
def api_generate_diary():
    data = request.get_json() or {}
    date_str = data.get('date', datetime.now().strftime('%Y-%m-%d'))
    try:
        entry = generate_diary(date_str)
        return jsonify({'entry': entry})
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/diary/<date_str>', methods=['GET'])
def get_diary_entry(date_str):
    try:
        fp = DIARY_DIR / f"{date_str}.json"
        if not fp.exists():
            return jsonify({'entry': None})
        with open(fp, 'r', encoding='utf-8') as f:
            entry = json.load(f)
        return jsonify({'entry': entry})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ─── 朋友圈路由 ────────────────────────────────────────────────────────────────

@app.route('/api/moments', methods=['GET'])
def get_moments():
    offset = int(request.args.get('offset', 0))
    limit = int(request.args.get('limit', 20))
    try:
        moments = []
        if MOMENTS_FILE.exists():
            with open(MOMENTS_FILE, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            moments.append(json.loads(line))
                        except json.JSONDecodeError:
                            continue
        moments.reverse()
        total = len(moments)
        page = moments[offset:offset + limit]
        return jsonify({'moments': page, 'total': total, 'has_more': offset + limit < total})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/moments/generate', methods=['POST'])
def api_generate_moment():
    try:
        moment = generate_moment()
        return jsonify({'moment': moment})
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/moments/image/<filename>', methods=['GET'])
def serve_moment_image(filename):
    img_path = MOMENTS_IMAGE_DIR / filename
    if not img_path.exists():
        return jsonify({'error': 'Image not found'}), 404
    return send_file(img_path, mimetype='image/png')


# ─── 事件路由 ──────────────────────────────────────────────────────────────────

@app.route('/api/event', methods=['GET'])
def get_today_event():
    today = datetime.now().strftime('%Y-%m-%d')
    event = get_event(today)
    return jsonify({'event': event})


@app.route('/api/event/<date_str>', methods=['GET'])
def get_event_by_date(date_str):
    event = get_event(date_str)
    return jsonify({'event': event})


@app.route('/api/event/generate', methods=['POST'])
def api_generate_event():
    data = request.get_json() or {}
    date_str = data.get('date', datetime.now().strftime('%Y-%m-%d'))
    try:
        entry = generate_event(date_str)
        return jsonify({'event': entry})
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


# ─── 启动时补生成 ──────────────────────────────────────────────────────────────

def _startup_backfill():
    today = datetime.now().strftime('%Y-%m-%d')
    yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')

    diary_file = DIARY_DIR / f"{yesterday}.json"
    if not diary_file.exists():
        try:
            print(f"[startup] 补生成昨日日记 {yesterday}")
            generate_diary(yesterday)
        except Exception as e:
            print(f"[startup] 昨日日记生成失败: {e}")

    yesterday_moment_exists = False
    if MOMENTS_FILE.exists():
        with open(MOMENTS_FILE, 'r', encoding='utf-8') as f:
            for line in f:
                try:
                    m = json.loads(line.strip())
                    if m.get('date') == yesterday:
                        yesterday_moment_exists = True
                        break
                except Exception:
                    continue
    if not yesterday_moment_exists:
        try:
            print(f"[startup] 补生成昨日朋友圈 {yesterday}")
            generate_moment(yesterday)
        except Exception as e:
            print(f"[startup] 昨日朋友圈生成失败: {e}")

    # 检查今日事件，未生成则立即生成
    today_event_file = EVENT_DIR / f"{today}.json"
    if not today_event_file.exists():
        try:
            print(f"[startup] 今日事件未生成，立即生成 {today}")
            generate_event(today)
        except Exception as e:
            print(f"[startup] 今日事件生成失败: {e}")

    yesterday_event_file = EVENT_DIR / f"{yesterday}.json"
    if not yesterday_event_file.exists():
        try:
            print(f"[startup] 补生成昨日事件 {yesterday}")
            generate_event(yesterday)
        except Exception as e:
            print(f"[startup] 昨日事件生成失败: {e}")


def _scheduled_diary():
    today = datetime.now().strftime('%Y-%m-%d')
    try:
        print(f"[scheduler] 自动生成今日日记 {today}")
        generate_diary(today)
    except Exception as e:
        print(f"[scheduler] 日记自动生成失败: {e}")


def _scheduled_event():
    today = datetime.now().strftime('%Y-%m-%d')
    try:
        print(f"[scheduler] 自动生成今日事件 {today}")
        generate_event(today)
    except Exception as e:
        print(f"[scheduler] 事件自动生成失败: {e}")


def _start_pet():
    """启动桌宠服务"""
    pet_enabled = os.environ.get("PET_ENABLED", "false").lower() == "true"
    if not pet_enabled:
        return

    try:
        import subprocess
        import time
        from agent.pet.client import PetClient

        pet_port = int(os.environ.get("PET_PORT", 7700))
        pet_dir = os.environ.get("PET_DIR", "")
        auto_start = os.environ.get("PET_AUTO_START", "true").lower() == "true"

        pet_client = PetClient(port=pet_port)

        if pet_client.is_alive():
            print(f"[Pet] Connected to existing pet server on port {pet_port}")
            pet_client.idle("待机中")
        elif auto_start and pet_dir:
            venv_python = os.path.join(BASE_DIR, ".venv", "Scripts", "python.exe")
            if not os.path.exists(venv_python):
                venv_python = os.path.join(BASE_DIR, ".venv", "bin", "python")
            if not os.path.exists(venv_python):
                venv_python = sys.executable

            print(f"[Pet] Auto-starting pet from {pet_dir} using {venv_python}...")
            subprocess.Popen(
                [venv_python, "main.py", "--port", str(pet_port)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                cwd=os.path.join(BASE_DIR.parent, pet_dir),
            )

            for _ in range(50):
                if pet_client.is_alive():
                    break
                time.sleep(0.2)

            if pet_client.is_alive():
                print(f"[Pet] Pet started successfully on port {pet_port}")
                pet_client.idle("待机中")
            else:
                print(f"[Pet] Warning: Failed to start pet within timeout")
        else:
            print(f"[Pet] Warning: Pet server not available on port {pet_port}")
            print(f"[Pet] Set PET_AUTO_START=true and PET_DIR=/path/to/desk-pet to auto-start")
    except Exception as e:
        print(f"[Pet] Error starting pet: {e}")


if __name__ == '__main__':
    _startup_backfill()
    _start_pet()

    try:
        from apscheduler.schedulers.background import BackgroundScheduler
        scheduler = BackgroundScheduler()
        scheduler.add_job(_scheduled_diary, 'cron', hour=23, minute=0)
        scheduler.add_job(_scheduled_event, 'cron', hour=8, minute=0)
        scheduler.start()
        print("[scheduler] 定时任务已启动，每天 08:00 自动生成事件，23:00 自动生成日记")
    except ImportError:
        print("[scheduler] 未找到 apscheduler，跳过定时任务。请运行: pip install apscheduler")

    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
