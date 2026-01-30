from PIL import Image
import os
from tqdm import tqdm

class ImageProcessor:
    def __init__(self):
        # LINEスタンプ規定サイズ
        self.STICKER_SIZE = (370, 320)
        self.MAIN_SIZE = (240, 240)
        self.TAB_SIZE = (96, 74)
        self.MAX_FILE_SIZE = 1 * 1024 * 1024  # 1MB

    def resize_for_sticker(self, input_path: str, output_path: str) -> bool:
        """
        スタンプ画像用にリサイズ (Max 370x320)
        """
        try:
            img = Image.open(input_path)
            # アスペクト比を保持してリサイズ
            img.thumbnail(self.STICKER_SIZE, Image.Resampling.LANCZOS)
            
            # 最適化して保存
            img.save(output_path, "PNG", optimize=True)
            
            # ファイルサイズチェック
            if os.path.getsize(output_path) > self.MAX_FILE_SIZE:
                print(f"Warning: File size exceeds 1MB: {output_path}")
                # 必要なら画質を落とす処理などを追加
                
            return True
        except Exception as e:
            print(f"Resize failed for {input_path}: {e}")
            return False

    def create_main_image(self, sticker_path: str, output_path: str) -> bool:
        """
        メイン画像を作成 (240x240)
        """
        try:
            img = Image.open(sticker_path)
            img.thumbnail(self.MAIN_SIZE, Image.Resampling.LANCZOS)
            img.save(output_path, "PNG", optimize=True)
            return True
        except Exception as e:
            print(f"Main image creation failed: {e}")
            return False

    def create_tab_image(self, sticker_path: str, output_path: str) -> bool:
        """
        タブ画像を作成 (96x74)
        """
        try:
            img = Image.open(sticker_path)
            img.thumbnail(self.TAB_SIZE, Image.Resampling.LANCZOS)
            img.save(output_path, "PNG", optimize=True)
            return True
        except Exception as e:
            print(f"Tab image creation failed: {e}")
            return False


    def create_contact_sheet(self, input_dir: str, output_path: str) -> bool:
        """
        全スタンプ画像を1枚の大きな画像（コンタクトシート）にまとめる。
        5列 x 8行 = 40枚
        """
        try:
            files = sorted([f for f in os.listdir(input_dir) if f.endswith('.png')])
            # 01.png ~ 40.png を対象にする
            sticker_files = [f for f in files if f[:2].isdigit() and 1 <= int(f[:2]) <= 40]
            
            if not sticker_files:
                print("No sticker files found for contact sheet.")
                return False

            # 各サムネイルのサイズ
            thumb_w, thumb_h = 185, 160  # 370x320の半分
            cols = 5
            rows = 8
            
            # シート全体のサイズ
            sheet_w = thumb_w * cols
            sheet_h = thumb_h * rows
            
            contact_sheet = Image.new('RGBA', (sheet_w, sheet_h), (255, 255, 255, 0))
            
            for i, file in enumerate(sticker_files):
                if i >= 40: break
                
                img_path = os.path.join(input_dir, file)
                try:
                    img = Image.open(img_path)
                    img.thumbnail((thumb_w, thumb_h), Image.Resampling.LANCZOS)
                    
                    x = (i % cols) * thumb_w
                    y = (i // cols) * thumb_h
                    
                    # 中央寄せで貼り付け
                    paste_x = x + (thumb_w - img.width) // 2
                    paste_y = y + (thumb_h - img.height) // 2
                    
                    contact_sheet.paste(img, (paste_x, paste_y))
                except Exception as e:
                    print(f"Error processing {file} for contact sheet: {e}")
            
            contact_sheet.save(output_path, "PNG", optimize=True)
            return True
            
        except Exception as e:
            print(f"Contact sheet creation failed: {e}")
            return False

    def process_sticker_set(self, input_dir: str, output_dir: str) -> dict:
        """
        全画像をリサイズし、メイン画像とタブ画像を生成する。
        """
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
            
        files = sorted([f for f in os.listdir(input_dir) if f.endswith('.png')])
        results = {"stickers": 0, "main": False, "tab": False}
        
        # スタンプ画像処理
        for file in tqdm(files, desc="Processing Images"):
            input_path = os.path.join(input_dir, file)
            output_path = os.path.join(output_dir, file)
            if self.resize_for_sticker(input_path, output_path):
                results["stickers"] += 1
                
        # メイン・タブ画像（01.pngを使用）
        if "01.png" in files:
            first_sticker = os.path.join(output_dir, "01.png") # 処理済みから生成
            
            main_path = os.path.join(output_dir, "main.png")
            if self.create_main_image(first_sticker, main_path):
                results["main"] = True
                
            tab_path = os.path.join(output_dir, "tab.png")
            if self.create_tab_image(first_sticker, tab_path):
                results["tab"] = True
                
        return results
