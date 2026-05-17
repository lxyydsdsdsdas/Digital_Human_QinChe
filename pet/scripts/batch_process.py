"""
批量处理多个动作的长条图，生成完整精灵图（优化版：先扣背景再切割）

流程：长条图 → 扣背景 → 裁剪空白 → 切割成帧 → 合成精灵图

用法：
1. 将各动作长条图放入 sprite_sources/ 目录，命名格式：{动作名}_strip.png
2. 在脚本中配置每个动作的帧数（FRAMES_MAP）
3. 运行：python batch_process.py
"""
import os
import shutil
import sys

try:
    from PIL import Image
except ImportError:
    print("需要 Pillow：pip install pillow")
    exit(1)

# 设置输出编码
sys.stdout.reconfigure(encoding='utf-8')

# 支持的动作列表（中文映射）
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

SUPPORTED_STATES = [
    "idle", "running", "running-right", "running-left",
    "waving", "jumping", "failed", "waiting", "review", "custom"
]

# ⭐ 手动配置每个动作的帧数 ⭐
FRAMES_MAP = {
    "idle": 6,           # 待机
    "running-right": 7,  # 走路
    "running": 8,        # 跑步
    "jumping": 8,        # 跳跃
    "failed": 8,         # 摔倒爬起
    "waiting": 6,        # 睡觉
    "review": 6,         # 点击反应
    "custom": 4,         # 拖拽
}

SPRITE_SOURCES_DIR = "sprite_sources"
FRAMES_DIR = "frames"


def remove_background(img):
    """去除白色/浅色背景，转为透明"""
    img = img.convert("RGBA")
    width, height = img.size
    pixels = img.load()
    
    for y in range(height):
        for x in range(width):
            r, g, b, a = pixels[x, y]
            # 检测白色或浅色背景
            if r > 240 and g > 240 and b > 240:
                pixels[x, y] = (255, 255, 255, 0)
    
    return img


def auto_crop(img):
    """自动裁剪上下空白区域"""
    width, height = img.size
    pixels = img.load()
    
    # 找到上下边界
    top = height
    bottom = 0
    
    for y in range(height):
        has_content = False
        for x in range(width):
            r, g, b, a = pixels[x, y]
            if a > 10:  # 非透明像素
                has_content = True
                break
        
        if has_content:
            if y < top:
                top = y
            if y > bottom:
                bottom = y
    
    if top > bottom:
        return img
    
    # 添加边距
    padding = 5
    top = max(0, top - padding)
    bottom = min(height - 1, bottom + padding)
    
    return img.crop((0, top, width, bottom + 1))


def slice_sprites(img, output_dir, frame_count, state):
    """切割长条图为单独帧"""
    os.makedirs(output_dir, exist_ok=True)
    width, height = img.size
    frame_width = width // frame_count
    
    for i in range(frame_count):
        left = i * frame_width
        right = (i + 1) * frame_width
        frame = img.crop((left, 0, right, height))
        
        frame_path = os.path.join(output_dir, f"{state}_{i}.png")
        frame.save(frame_path)
        print(f"已保存: {frame_path}")
    
    print(f"\n共切割 {frame_count} 帧，保存在 {output_dir}/")


def main():
    # 清空旧的帧目录
    if os.path.exists(FRAMES_DIR):
        shutil.rmtree(FRAMES_DIR)
    
    # 检查源目录
    if not os.path.exists(SPRITE_SOURCES_DIR):
        os.makedirs(SPRITE_SOURCES_DIR)
        print(f"请将长条图放入 {SPRITE_SOURCES_DIR}/ 目录")
        return
    
    # 查找所有长条图
    strip_files = {}
    for f in os.listdir(SPRITE_SOURCES_DIR):
        if f.endswith("_strip.png"):
            state_cn = f.replace("_strip.png", "")
            state = CHINESE_MAP.get(state_cn, state_cn)
            if state in SUPPORTED_STATES:
                strip_files[state] = f
    
    if not strip_files:
        print("未找到长条图！请放入 {动作名}_strip.png 文件")
        return
    
    # 处理所有长条图（先扣背景再切割）
    print("正在处理长条图...")
    for state, filename in strip_files.items():
        input_path = os.path.join(SPRITE_SOURCES_DIR, filename)
        
        # 获取帧数配置
        frame_count = FRAMES_MAP.get(state, 6)
        print(f"\n处理 {state}: {filename} (帧数: {frame_count})")
        
        # 1. 打开图片
        img = Image.open(input_path)
        print(f"  原始尺寸: {img.size}")
        
        # 2. 去除背景（先扣背景！）
        img = remove_background(img)
        print(f"  已去除背景")
        
        # 3. 裁剪空白
        img = auto_crop(img)
        print(f"  已裁剪空白，尺寸: {img.size}")
        
        # 4. 切割成帧
        slice_sprites(img, FRAMES_DIR, frame_count, state)
    
    # 生成精灵图
    print("\n正在生成精灵图...")
    os.system(f'.venv\\Scripts\\python.exe scripts\\make_spritesheet.py --input_dir {FRAMES_DIR} --output spritesheet.webp')
    
    # 复制到资源目录
    if os.path.exists("spritesheet.webp"):
        dest = "pet_window/assets/default/spritesheet.webp"
        shutil.copy("spritesheet.webp", dest)
        print(f"\n精灵图已生成并复制到 {dest}")
    
    print("\n完成！")


if __name__ == "__main__":
    main()