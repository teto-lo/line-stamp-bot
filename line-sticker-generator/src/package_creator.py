import os
import json
import zipfile
import google.generativeai as genai
from typing import Dict, Any

class PackageCreator:
    def __init__(self, api_key: str):
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel('gemini-2.0-flash-exp')

    def generate_metadata(self, concept: Dict[str, Any]) -> Dict[str, Any]:
        """
        コンセプトからLINEスタンプ用のメタデータを生成する。
        - タイトル: 40文字以内
        - 説明文: 160文字以内
        """
        prompt = f"""
        以下のLINEスタンプコンセプトに基づいて、販売用のタイトルと説明文を作成してください。
        
        コンセプト:
        タイトル: {concept['title']}
        キャラクター: {concept['character']['type']} - {concept['character']['appearance']}
        
        制約:
        - タイトル: 40文字以内 (日本語)
        - 説明文: 160文字以内 (日本語)
        - 検索用タグ: 3個
        
        出力形式 (JSONのみ):
        {{
          "title": "...",
          "description": "...",
          "tags": ["...", "...", "..."]
        }}
        """
        
        try:
            response = self.model.generate_content(prompt)
            text = response.text.strip()
            # Markdown code block strip
            if text.startswith("```json"):
                text = text[7:]
            if text.endswith("```"):
                text = text[:-3]
            return json.loads(text)
        except Exception as e:
            print(f"Metadata generation failed: {e}")
            # Fallback
            return {
                "title": concept['title'],
                "description": f"{concept['title']}のスタンプです。",
                "tags": []
            }

    def create_package(self, sticker_dir: str, output_path: str, metadata: Dict[str, Any] = None) -> str:
        """
        スタンプ画像とメタデータをZIPファイルにパッケージングする。
        """
        # メタデータをJSONファイルとして保存
        if metadata:
            meta_path = os.path.join(sticker_dir, "metadata.json")
            with open(meta_path, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, indent=2, ensure_ascii=False)

        # ZIP作成
        try:
            with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                # スタンプ画像 (01.png ~ 40.png)
                for file in os.listdir(sticker_dir):
                    if file.endswith('.png') or file == "metadata.json":
                         file_path = os.path.join(sticker_dir, file)
                         zipf.write(file_path, arcname=file)
            
            print(f"Package created at: {output_path}")
            return output_path
        except Exception as e:
            print(f"Package packages failed: {e}")
            return ""
