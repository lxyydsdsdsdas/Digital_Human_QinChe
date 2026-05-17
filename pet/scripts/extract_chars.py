"""
从长条图中扣出每个小人，保存为独立的透明背景图片（修复版）

用法：
python extract_chars.py --input sprite_sources/待机_strip.png --output_dir chars --frames 6
"""
import argparse
import os

try:
    from PIL import Image
except ImportError:
    print("需要 Pillow：pip install pillow")
    exit(1)


def remove_background(img, threshold=250):
    """去除白色/浅色背景，转为透明（使用更高阈值保护人物）"""
    img = img.convert("RGBA")
    width, height = img.size
    pixels = img.load()
    
    for y in range(height):
        for x in range(width):
            r, g, b, a = pixels[x, y]
            # 检测纯白色或接近纯白色的背景（提高阈值保护人物）
            # 只去除真正的白色背景，保护人物的浅色部分（如白发）
            if r >= threshold and g >= threshold and b >= threshold:
                pixels[x, y] = (255, 255, 255, 0)
    
    return img


def crop_to_character(frame):
    """裁剪到角色边界（去除左右空白）"""
    width, height = frame.size
    pixels = frame.load()
    
    # 找到左右边界
    left = width
    right = 0
    
    for x in range(width):
        has_content = False
        for y in range(height):
            r, g, b, a = pixels[x, y]
            if a > 10:
                has_content = True
                break
        
        if has_content:
            if x < left:
                left = x
            if x > right:
                right = x
    
    if left > right:
        return frame
    
    # 添加边距
    padding = 10
    left = max(0, left - padding)
    right = min(width - 1, right + padding)
    
    return frame.crop((left, 0, right + 1, height))


def extract_characters(input_path, output_dir, frame_count):
    """从长条图中扣出每个小人"""
    os.makedirs(output_dir, exist_ok=True)
    
    # 1. 打开图片
    img = Image.open(input_path)
    print(f"原始图片: {img.size}")
    
    # 2. 去除背景（使用更高阈值保护人物）
    img = remove_background(img, threshold=250)
    print("已去除背景（使用高阈值保护人物）")
    
    # 3. 计算每帧宽度
    width, height = img.size
    frame_width = width // frame_count
    
    # 4. 切割并扣出每个小人
    for i in range(frame_count):
        left = i * frame_width
        right = (i + 1) * frame_width
        
        # 切割单帧
        frame = img.crop((left, 0, right, height))
        
        # 裁剪到角色边界
        frame = crop_to_character(frame)
        
        # 保存
        output_path = os.path.join(output_dir, f"char_{i}.png")
        frame.save(output_path)
        print(f"已保存: {output_path} ({frame.size})")
    
    print(f"\n共扣出 {frame_count} 个小人！")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="从长条图中扣出每个小人")
    parser.add_argument("--input", required=True, help="输入长条图")
    parser.add_argument("--output_dir", default="chars", help="输出目录")
    parser.add_argument("--frames", type=int, required=True, help="帧数/小人数量")
    parser.add_argument("--threshold", type=int, default=250, help="背景检测阈值（默认250，越高越严格）")
    args = parser.parse_args()
    
    extract_characters(args.input, args.output_dir, args.frames)