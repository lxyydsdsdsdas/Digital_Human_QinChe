#!/usr/bin/env python3
"""批量将 strip 图转换为 Codex 桌宠 sprite sheet"""

import os
import shutil
from pathlib import Path
import subprocess

# 配置
SPRITE_SOURCES = r"Digital_Human_QinChe\pet\sprite_sources"
HATCH_PET_SCRIPTS = r"Digital_Human_QinChe\pet\hatch-pet\scripts"
OUTPUT_DIR = r"Digital_Human_QinChe\pet\pet_output"

# 状态映射：文件名 -> 状态名 -> 帧数
STATE_MAP = {
    "待机": ("idle", 6),
    "点击反应": ("waving", 4),
    "摔倒爬起": ("failed", 8),
    "拖拽": ("waiting", 6),
    "睡觉": ("idle", 6),
    "走路": ("running-right", 8),
    "跑步": ("running", 6),
    "跳跃": ("jumping", 5),
}

def run_command(cmd):
    print("执行: " + " ".join(cmd))
    result = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='ignore')
    if result.returncode != 0:
        print("错误: " + result.stderr[:500])
    return result

def mirror_frames(src_dir, dest_dir):
    """镜像整个目录的帧"""
    from PIL import Image, ImageOps
    
    dest_dir.mkdir(exist_ok=True)
    for frame_file in sorted(src_dir.glob("*.png")):
        with Image.open(frame_file) as img:
            mirrored = ImageOps.mirror(img.convert("RGBA"))
            mirrored.save(dest_dir / frame_file.name)
    print("镜像帧: " + str(src_dir) + " -> " + str(dest_dir))

def main():
    # 创建目录
    decoded_dir = Path(OUTPUT_DIR) / "decoded"
    frames_dir = Path(OUTPUT_DIR) / "frames"
    final_dir = Path(OUTPUT_DIR) / "final"
    
    for d in [decoded_dir, frames_dir, final_dir]:
        d.mkdir(parents=True, exist_ok=True)
    
    # 复制 strip 图到 decoded 目录（重命名为状态名）
    for strip_file in Path(SPRITE_SOURCES).glob("*_strip.png"):
        base_name = strip_file.stem.replace("_strip", "")
        
        if base_name in STATE_MAP:
            state_name, frame_count = STATE_MAP[base_name]
            dest = decoded_dir / f"{state_name}.png"
            shutil.copy(strip_file, dest)
            print("复制 " + strip_file.name + " -> " + dest.name + " (状态: " + state_name + ", 帧数: " + str(frame_count) + ")")
    
    # 提取帧（只处理我们有的状态）
    states_str = ",".join([s[0] for s in STATE_MAP.values() if (decoded_dir / f"{s[0]}.png").exists()])
    extract_cmd = [
        "python", str(Path(HATCH_PET_SCRIPTS) / "extract_strip_frames.py"),
        "--decoded-dir", str(decoded_dir),
        "--output-dir", str(frames_dir),
        "--states", states_str,
        "--method", "slots",
        "--chroma-key", "#FFFFFF"
    ]
    run_command(extract_cmd)
    
    # 从 running-right 镜像生成 running-left 帧
    right_dir = frames_dir / "running-right"
    left_dir = frames_dir / "running-left"
    if right_dir.exists() and not left_dir.exists():
        mirror_frames(right_dir, left_dir)
    
    # 为缺失的状态创建透明帧（review 状态）
    review_dir = frames_dir / "review"
    review_dir.mkdir(exist_ok=True)
    if not any(review_dir.glob("*.png")):
        from PIL import Image
        for i in range(6):
            img = Image.new("RGBA", (192, 208), (0, 0, 0, 0))
            img.save(review_dir / f"{i:02d}.png")
        print("创建 review 状态的透明帧")
    
    # 合成 atlas
    compose_cmd = [
        "python", str(Path(HATCH_PET_SCRIPTS) / "compose_atlas.py"),
        "--frames-root", str(frames_dir),
        "--output", str(final_dir / "spritesheet.png"),
        "--webp-output", str(final_dir / "spritesheet.webp")
    ]
    run_command(compose_cmd)
    
    print("\n处理完成！输出文件：")
    print("  - " + str(final_dir / "spritesheet.png"))
    print("  - " + str(final_dir / "spritesheet.webp"))

if __name__ == "__main__":
    main()