import google.generativeai as genai
import json
import os
import random
from typing import Dict, Any

class ConceptGenerator:
    def __init__(self, api_key: str):
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel('gemini-2.0-flash-exp')
        
    def generate_concept(self, genre: str = None) -> Dict[str, Any]:
        """
        Gemini APIを使用して新しいスタンプコンセプトを生成する。
        """
        prompt = """
        あなたはLINEスタンプのクリエイティブディレクターです。
        売れ筋のLINEスタンプのコンセプトを新しく1つ考案してください。
        
        以下のJSON形式で出力してください。JSON以外のテキストは含めないでください。
        
        {
          "title": "スタンプのタイトル（40文字以内）",
          "genre": "ジャンル（動物、ビジネス、感情表現、ニッチ、など）",
          "character": {
            "type": "キャラクターの種類",
            "appearance": "外見の詳細",
            "style": "アートスタイル（手書き風、3D、ドット絵、など）"
          },
          "expressions": [
            {"id": 1, "text": "おはよう", "expression": "具体的な表情やポーズの描写"},
            ... (40個の表情。textは以下のリストを使用してください)
          ]
        }
        
        必須テキストリスト:
        おはよう、おやすみ、ありがとう、ごめんね、了解、OK、お疲れ様、がんばって、うれしい、悲しい、怒ってる、びっくり、困った、考え中、やった、無理、眠い、お腹すいた、おいしい、いってきます、おかえり、いってらっしゃい、ただいま、よろしく、どうも、すみません、わかりました、お願い、いいね、ダメ、どうした、やばい、最高、暑い、寒い、風邪ひいた、元気、落ち込む、照れる、愛してる
        """
        
        if genre:
            prompt += f"\n\n指定ジャンル: {genre}"
            
        try:
            response = self.model.generate_content(prompt)
            return self._extract_json(response.text)
        except Exception as e:
            print(f"コンセプト生成エラー: {e}")
            raise

    def _extract_json(self, text: str) -> Dict[str, Any]:
        """
        レスポンスからJSON部分を抽出してパースする。
        """
        text = text.strip()
        if text.startswith("```json"):
            text = text[7:]
        if text.endswith("```"):
            text = text[:-3]
        return json.loads(text)

if __name__ == "__main__":
    # Test
    from dotenv import load_dotenv
    load_dotenv("config/.env")
    api_key = os.getenv("GEMINI_API_KEY")
    if api_key:
        generator = ConceptGenerator(api_key)
        concept = generator.generate_concept("猫")
        print(json.dumps(concept, indent=2, ensure_ascii=False))
