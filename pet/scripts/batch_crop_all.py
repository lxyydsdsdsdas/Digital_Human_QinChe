"""
批量处理所有透明背景的长条图，切割并裁剪到只保留小人

用法：
python batch_crop_all.py
"""
import os
import sys

try:
    from PIL import Image
except ImportError:
    print("需要 Pillow：pip install pillow")
    exit(1)

# 设置编码
sys.stdout.reconfigure(encoding='utf-8')

# 动作配置
CHINESE_MAP = {
    "待机": "idle",
    "走路": "running-right",
    "跑步": "running",
    "点击反应": "review",
    "拖拽": "custom",
    "睡觉": "waiting",
    "跳跃": "jumping",
    "摔倒爬起": "failed"
}

# 手动配置每个动作的帧数
FRAMES_MAP = {
    "待机": 6,
    "走路": 7,
    "跑步": 8,
    "点击反应": 6,
    "拖拽": 4,
    "睡觉": 6,
    "跳跃": 8,
    "摔倒爬起": 8
}

SPRITE_SOURCES_DIR = "sprite_sources"
OUTPUT_BASE_DIR = "chars"


def crop_to_content(frame, padding=5):
    """裁剪到实际内容（只保留小人）"""
    w, h = frame.size
    pixels = frame.load()
    
    left, right = w, 0
    top, bottom = h, 0
    
    for y in range(h):
        for x in range(w):
            r, g, b, a = pixels[x, y]
            if a > 10:  # 非透明像素
                if x < left:
                    left = x
                if x > right:
                    right = x
                if y < top:
                    top = y
                if y > bottom:
                    bottom = y
    
    if left > right or top > bottom:
        return frame
    
    left = max(0, left - padding)
    right = min(w - 1, right + padding)
    top = max(0, top - padding)
    bottom = min(h - 1, bottom + padding)
    
    return frame.crop((left, top, right + 1, bottom + 1))


def process_strip_file(file_path, action_name_cn):
    """处理单个长条图"""
    # 获取帧数配置
    frame_count = FRAMES_MAP.get(action_name_cn, 6)
    action_name_en = CHINESE_MAP.get(action_name_cn, action_name_cn)
    
    # 创建输出目录
    output_dir = os.path.join(OUTPUT_BASE_DIR, action_name_en)
    os.makedirs(output_dir, exist_ok=True)
    
    # 打开图片
    img = Image.open(file_path)
    print(f"\\n处理: {action_name_cn}")
    print(f"  图片尺寸: {img.size}")
    print(f"  图片模式: {img.mode}")
    print(f"  帧数: {frame_count}")
    
    # 计算每帧宽度
    width, height = img.size
    frame_width = width // frame_count
    
    # 切割并裁剪
    for i in range(frame_count):
        left = i * frame_width
        right = (i + 1) * frame_width
        
        # 切割单帧
        frame = img.crop((left, 0, right, height))
        
        # 裁剪到人物边界
        cropped = crop_to_content(frame)
        
        # 保存
        output_path = os.path.join(output_dir, f"{action_name_en}_{i}.png")
        cropped.save(output_path)
        print(f"  已保存: {output_path} ({cropped.size})")
    
    return frame_count


def main():
    # 检查源目录
    if not os.path.exists(SPRITE_SOURCES_DIR):
        print(f"未找到 {SPRITE_SOURCES_DIR} 目录")
        return
    
    # 查找所有长条图
    strip_files = []
    for f in os.listdir(SPRITE_SOURCES_DIR):
        if f.endswith("_strip.png"):
            action_name_cn = f.replace("_strip.png", "")
            if action_name_cn in CHINESE_MAP:
                strip_files.append((action_name_cn, f))
    
    if not strip_files:
        print("未找到长条图文件")
        return
    
    # 处理所有文件
    total_frames = 0
    print(f"找到 {len(strip_files)} 个长条图，开始处理...")
    
    for action_name_cn, filename in strip_files:
        file_path = os.path.join(SPRITE_SOURCES_DIR, filename)
        frames = process_strip_file(file_path, action_name_cn)
        total_frames += frames
    
    print(f"\\n✅ 处理完成！共切割 {total_frames} 帧")


if __name__ == "__main__":
    main()