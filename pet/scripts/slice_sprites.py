"""
将长条帧图切割成单独的帧文件

用法：
python slice_sprites.py --input long_image.png --output_dir frames --frames 6
"""
import argparse
import os

try:
    from PIL import Image
except ImportError:
    print("需要 Pillow：pip install pillow")
    exit(1)


def slice_sprites(input_path: str, output_dir: str, frame_count: int, state: str = "idle") -> None:
    """切割长条图为单独帧"""
    os.makedirs(output_dir, exist_ok=True)
    
    img = Image.open(input_path).convert("RGBA")
    width, height = img.size
    
    # 计算每帧宽度
    frame_width = width // frame_count
    
    for i in range(frame_count):
        # 切割每帧
        left = i * frame_width
        right = (i + 1) * frame_width
        frame = img.crop((left, 0, right, height))
        
        # 保存帧（使用传入的 state 名称）
        frame_path = os.path.join(output_dir, f"{state}_{i}.png")
        frame.save(frame_path)
        print(f"已保存: {frame_path}")
    
    print(f"\n共切割 {frame_count} 帧，保存在 {output_dir}/")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="切割长条帧图")
    parser.add_argument("--input", required=True, help="输入长条图")
    parser.add_argument("--output_dir", default="frames", help="输出目录")
    parser.add_argument("--frames", type=int, default=6, help="帧数")
    args = parser.parse_args()
    
    slice_sprites(args.input, args.output_dir, args.frames)