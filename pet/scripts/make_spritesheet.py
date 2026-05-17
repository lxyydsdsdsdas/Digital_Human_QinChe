"""
将动作帧图合并成精灵图 spritesheet.webp（修复背景和缩放问题）

用法：
1. 创建一个目录，放入各动作的帧图
2. 帧图命名格式：{动作名}_{帧序号}.png，例如：idle_0.png, idle_1.png...
3. 运行：python make_spritesheet.py --input_dir /path/to/frames --output output.webp

支持的动作：idle, running, running-right, running-left, waving, jumping, failed, waiting, review, custom
"""
import argparse
import os
import sys

try:
    from PIL import Image
except ImportError:
    print("需要 Pillow：pip install pillow")
    sys.exit(1)

CELL_W = 192
CELL_H = 208
COLS = 8
ROWS = 9

STATE_ORDER = [
    "idle",
    "running-right",
    "running-left", 
    "waving",
    "jumping",
    "failed",
    "waiting",
    "running",
    "review",
]


def resize_and_center(frame: Image.Image, target_w: int, target_h: int) -> Image.Image:
    """
    保持宽高比缩放并居中裁剪/填充
    先按比例缩放，然后居中裁剪或添加透明边距
    """
    frame = frame.convert("RGBA")
    
    # 获取原始尺寸
    orig_w, orig_h = frame.size
    
    # 计算缩放比例（保持宽高比）
    scale_w = target_w / orig_w
    scale_h = target_h / orig_h
    scale = min(scale_w, scale_h)
    
    # 缩放后的尺寸
    new_w = int(orig_w * scale)
    new_h = int(orig_h * scale)
    
    # 缩放（使用高质量算法）
    frame = frame.resize((new_w, new_h), Image.LANCZOS)
    
    # 创建目标尺寸的透明画布
    result = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
    
    # 计算居中位置
    offset_x = (target_w - new_w) // 2
    offset_y = (target_h - new_h) // 2
    
    # 粘贴到画布中央
    result.paste(frame, (offset_x, offset_y), frame)
    
    return result


def make_spritesheet(input_dir: str, output_path: str) -> None:
    # 创建空白精灵图（透明背景）
    sheet = Image.new("RGBA", (CELL_W * COLS, CELL_H * ROWS), (0, 0, 0, 0))
    
    for row_idx, state in enumerate(STATE_ORDER):
        frames = []
        for f in os.listdir(input_dir):
            # 精确匹配：文件名必须是 {state}_{数字}.png
            parts = f.split("_")
            if len(parts) >= 2 and parts[0] == state and f.endswith(".png"):
                try:
                    idx = int(f.replace(state + "_", "").replace(".png", ""))
                    frames.append((idx, f))
                except ValueError:
                    pass
        
        frames.sort(key=lambda x: x[0])
        
        for col_idx, (_, filename) in enumerate(frames[:COLS]):
            frame_path = os.path.join(input_dir, filename)
            try:
                frame = Image.open(frame_path)
                
                # 如果是 RGB 模式，转换为 RGBA（添加透明度）
                if frame.mode == "RGB":
                    # 创建透明背景
                    frame = frame.convert("RGBA")
                    # 将白色背景（假设）变为透明
                    data = frame.getdata()
                    new_data = []
                    for item in data:
                        # 如果接近白色，设为透明
                        if item[0] > 240 and item[1] > 240 and item[2] > 240:
                            new_data.append((255, 255, 255, 0))
                        else:
                            new_data.append(item)
                    frame.putdata(new_data)
                
                # 保持宽高比缩放并居中
                frame = resize_and_center(frame, CELL_W, CELL_H)
                
                sheet.paste(frame, (col_idx * CELL_W, row_idx * CELL_H), frame)
            except Exception as e:
                print(f"警告: 无法加载 {filename}: {e}")
        
        print(f"状态 {state}: {len(frames)} 帧")
    
    sheet.save(output_path, "WEBP", quality=90)
    print(f"\n精灵图已生成: {output_path}")
    print(f"尺寸: {sheet.size[0]} × {sheet.size[1]}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="将动作帧图合并成精灵图")
    parser.add_argument("--input_dir", required=True, help="帧图目录")
    parser.add_argument("--output", default="spritesheet.webp", help="输出文件")
    args = parser.parse_args()
    
    make_spritesheet(args.input_dir, args.output)