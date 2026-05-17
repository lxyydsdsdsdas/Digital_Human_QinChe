from PIL import Image
import os

def split_sprite_sheet(input_path, output_dir, num_frames):
    img = Image.open(input_path)
    width, height = img.size
    
    frame_width = width // num_frames
    
    os.makedirs(output_dir, exist_ok=True)
    
    base_name = os.path.splitext(os.path.basename(input_path))[0]
    
    for i in range(num_frames):
        left = i * frame_width
        right = left + frame_width
        box = (left, 0, right, height)
        
        frame = img.crop(box)
        
        output_path = os.path.join(output_dir, f"{base_name}_frame_{i+1}.png")
        frame.save(output_path)
        print(f"Saved {output_path}")

if __name__ == "__main__":
    input_file = r"Digital_Human_QinChe\pet\sprite_sources\摔倒爬起_strip.png"
    output_directory = r"Digital_Human_QinChe\pet\sprite_sources\摔倒爬起_frames"
    
    split_sprite_sheet(input_file, output_directory, 8)