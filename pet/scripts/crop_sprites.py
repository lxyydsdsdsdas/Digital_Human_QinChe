"""
自动裁剪长条图的上下空白区域，支持白色背景和透明背景

用法：
python crop_sprites.py --input sprite_sources/待机_strip.png --output sprite_sources/待机_strip.png
"""
import argparse
import os

try:
    from PIL import Image
except ImportError:
    print("需要 Pillow：pip install pillow")
    exit(1)


def is_background_pixel(pixel, threshold=240):
    """判断是否为背景像素（白色或透明）"""
    if len(pixel) == 4:
        r, g, b, a = pixel
        # 透明像素
        if a < 10:
            return True
        # 接近白色的像素
        if r > threshold and g > threshold and b > threshold:
            return True
    else:
        r, g, b = pixel
        if r > threshold and g > threshold and b > threshold:
            return True
    return False


def auto_crop(image_path: str, output_path: str) -> None:
    """自动裁剪图片，去掉上下空白区域"""
    img = Image.open(image_path)
    width, height = img.size
    
    # 转换为 RGBA 以便处理
    if img.mode != 'RGBA':
        img = img.convert('RGBA')
    
    pixels = img.load()
    
    # 找到上下边界（扫描每一行）
    top = height
    bottom = 0
    
    for y in range(height):
        has_content = False
        for x in range(width):
            if not is_background_pixel(pixels[x, y]):
                has_content = True
                break
        
        if has_content:
            if y < top:
                top = y
            if y > bottom:
                bottom = y
    
    # 如果没有找到内容，保持原图
    if top > bottom:
        print("警告: 未找到有效内容，保持原图")
        img.save(output_path)
        return
    
    # 添加一些边距
    padding = 5
    top = max(0, top - padding)
    bottom = min(height - 1, bottom + padding)
    
    # 裁剪
    cropped = img.crop((0, top, width, bottom + 1))
    
    # 保存
    cropped.save(output_path)
    print(f"裁剪完成: {width}×{height} -> {cropped.size[0]}×{cropped.size[1]}")


def batch_crop(input_dir: str = "sprite_sources") -> None:
    """批量裁剪目录下所有长条图"""
    for f in os.listdir(input_dir):
        if f.endswith("_strip.png"):
            input_path = os.path.join(input_dir, f)
            print(f"处理: {f}")
            auto_crop(input_path, input_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="自动裁剪长条图上下空白")
    parser.add_argument("--input", help="输入文件")
    parser.add_argument("--output", help="输出文件")
    parser.add_argument("--batch", action="store_true", help="批量处理目录")
    args = parser.parse_args()
    
    if args.batch:
        batch_crop()
    elif args.input:
        output = args.output if args.output else args.input
        auto_crop(args.input, output)
    else:
        print("用法:")
        print("  单文件: python crop_sprites.py --input input.png")
        print("  批量处理: python crop_sprites.py --batch")