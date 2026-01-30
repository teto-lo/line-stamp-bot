from moviepy.editor import *
from PIL import Image, ImageDraw, ImageFont
import os
import numpy as np

class VideoCreator:
    def __init__(self, assets_dir="assets"):
        self.assets_dir = assets_dir
        if not os.path.exists(assets_dir):
            os.makedirs(assets_dir)
            
        # 画面サイズ (9:16 vertical)
        self.W, self.H = 1080, 1920
        self.bg_color = (114, 148, 194) # LINE Default Blue-ish

    def create_promo_video(self, sticker_dir: str, output_path: str, concept_title: str) -> str:
        """
        スタンプを使用したプロモーション動画を作成する。
        LINE風のトーク画面をシミュレート。
        """
        stickers = sorted([os.path.join(sticker_dir, f) for f in os.listdir(sticker_dir) if f.endswith('.png')])
        if len(stickers) < 3:
            print("Not enough stickers for video.")
            return None

        # シナリオ: 3つのスタンプを紹介
        # 1. 相手「おーい」 -> 自分「[Sticker 1]」
        # 2. 相手「かわいいね」 -> 自分「[Sticker 2]」
        # 3. 自分「[Sticker 3]」
        
        # クリップのリスト
        clips = []
        
        # 背景
        bg_clip = ColorClip(size=(self.W, self.H), color=self.bg_color, duration=10)
        
        # タイトルテキスト (上部)
        title_clip = TextClip(concept_title, fontsize=70, color='white', font='Arial-Bold', bg_color=None)
        title_clip = title_clip.set_position(('center', 100)).set_duration(10)
        
        conversations = [
            {"type": "text_left", "content": "新作スタンプ出たよ！", "start": 1, "duration": 3},
            {"type": "sticker_right", "content": stickers[0], "start": 2, "duration": 8},
            {"type": "text_left", "content": "いいじゃん！", "start": 4, "duration": 3},
            {"type": "sticker_right", "content": stickers[1], "start": 5, "duration": 5},
            {"type": "sticker_right", "content": stickers[2], "start": 7, "duration": 3},
        ]
        
        # チャット要素の生成
        chat_clips = []
        current_y = 300
        
        for item in conversations:
            if item['type'] == 'text_left':
                # 左側のテキスト吹き出し
                clip = self._create_text_bubble_clip(item['content'], is_left=True)
                clip = clip.set_start(item['start']).set_duration(10 - item['start']).set_position((50, current_y))
                chat_clips.append(clip)
                current_y += 150
                
            elif item['type'] == 'sticker_right':
                # 右側のスタンプ
                clip = ImageClip(item['content']).resize(width=300)
                clip = clip.set_start(item['start']).set_duration(10 - item['start']).set_position((self.W - 350, current_y))
                # 軽くアニメーション (ポップアップ)
                clip = clip.resize(lambda t: 1 + 0.1 * np.sin(10*t) if t < 0.3 else 1) 
                
                chat_clips.append(clip)
                current_y += 320
        
        # 合成
        final_clip = CompositeVideoClip([bg_clip, title_clip] + chat_clips, size=(self.W, self.H))
        final_clip = final_clip.set_duration(10)
        
        # BGM (あれば)
        bgm_path = os.path.join(self.assets_dir, "bgm.mp3")
        if os.path.exists(bgm_path):
            try:
                audio = AudioFileClip(bgm_path).subclip(0, 10)
                final_clip = final_clip.set_audio(audio)
            except Exception as e:
                print(f"Failed to load BGM: {e}")

        # 出力
        final_clip.write_videofile(output_path, fps=24, codec='libx264', audio_codec='aac', threads=4)
        return output_path

    def _create_text_bubble_clip(self, text, is_left=True):
        """
        Pillowで吹き出し画像を生成し、ImageClipにする
        """
        w, h = 600, 120
        img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        
        color = (255, 255, 255) if is_left else (110, 220, 100) # White or Green
        
        # 楕円描画 (簡易吹き出し)
        draw.ellipse([0, 0, w, h], fill=color)
        
        # テキスト描画 (フォントがない場合はデフォルト)
        try:
            # Windows標準フォントなどを指定推奨、ここでは簡易的にデフォルト
            # font = ImageFont.truetype("arial.ttf", 40)
            font = None 
        except:
            font = None
            
        # テキスト位置（適当な中央寄せ）
        # Pillowのデフォルトフォントはサイズ変更できないため、ImageMagick依存のTextClipの方が綺麗だが、
        # 日本語対応が面倒なので今回はPillowで画像化する手法をとるか、TextClipを使うか。
        # TextClipは日本語フォント指定が環境依存で難しい。
        
        # 今回はTextClip (MoviePy) を使う方がアニメーションさせやすいが、日本語フォントパス問題がある。
        # 確実性を取って、MoviePyのTextClipではなく、Pillow画像化を選ぶ。
        
        # フォントサイズのエミュレーション (小さいけどデフォルトで)
        draw.text((w/2 - len(text)*3, h/2 - 5), text, fill=(0,0,0)) 
        
        return ImageClip(np.array(img))

if __name__ == "__main__":
    # Test
    vc = VideoCreator()
    # vc.create_promo_video("output/processed/...", "test.mp4", "Test Title")
