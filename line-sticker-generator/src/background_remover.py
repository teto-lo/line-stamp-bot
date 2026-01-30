from rembg import remove, new_session
from PIL import Image
import os
from tqdm import tqdm
import io

class BackgroundRemover:
    def __init__(self, use_gpu: bool = True):
        # rembgはonnxruntimeを使用。GPU対応版が入っていれば自動で使うが、
        # session作成時にprovidersを指定することも可能。
        self.session = new_session("u2net")
        
    def remove_background(self, input_path: str, output_path: str) -> bool:
        try:
            with open(input_path, 'rb') as i:
                input_image = i.read()
                
            # alpha_matting=Trueで境界線の精度を向上
            output_image = remove(
                input_image,
                session=self.session,
                alpha_matting=True,
                alpha_matting_foreground_threshold=240,
                alpha_matting_background_threshold=10,
                alpha_matting_erode_size=10
            )
            
            with open(output_path, 'wb') as o:
                o.write(output_image)
                
            return True
        except Exception as e:
            print(f"Background removal failed for {input_path}: {e}")
            return False

    def remove_background_batch(self, input_dir: str, output_dir: str) -> int:
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
            
        files = [f for f in os.listdir(input_dir) if f.endswith(('.png', '.jpg', '.jpeg'))]
        success_count = 0
        
        for file in tqdm(files, desc="Removing Backgrounds"):
            input_path = os.path.join(input_dir, file)
            output_path = os.path.join(output_dir, file)
            # PNGとして保存（透過情報保持のため）
            if not output_path.endswith('.png'):
                 output_path = os.path.splitext(output_path)[0] + '.png'
                 
            if self.remove_background(input_path, output_path):
                success_count += 1
                
        return success_count
