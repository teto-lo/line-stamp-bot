from typing import Dict, List, Any
import random

class PromptGenerator:
    def __init__(self):
        pass

    def generate_prompts(self, concept: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        コンセプトから40個のStable Diffusion用プロンプトを生成する。
        """
        prompts = []
        character = concept["character"]
        base_prompt = self._create_base_prompt(character)
        
        # 全スタンプで一貫性を保つためのシード値
        seed = random.randint(0, 2**32 - 1)
        
        negative_prompt = "realistic, photo, complex, detailed background, human, 3d, text, watermark, bad anatomy, deformed, ugly, cropped"

        for expr in concept["expressions"]:
            expression_desc = expr["expression"]
            
            # 英語に変換するための簡易ロジック（実際はLLMを使うか、英語記述を推奨するが、ここではプロンプト構築ロジックを示す）
            # 注意: 実際の精度を上げるには、コンセプト生成段階で英語のプロンプト要素を出力させるのがベスト。
            # 今回は簡易的に構成要素を結合する。
            
            # プロンプトの組み立て
            # 1. Base (キャラ+スタイル)
            # 2. Action/Expression (表情)
            # 3. Quality tags
            
            full_prompt = f"{base_prompt}, {expression_desc}, white background, sticker art, solo, vector illustration"
            
            prompts.append({
                "id": expr["id"],
                "text": expr["text"],
                "positive": full_prompt,
                "negative": negative_prompt,
                "seed": seed
            })
            
        return prompts

    def _create_base_prompt(self, character: Dict[str, Any]) -> str:
        """
        キャラクター設定からベースプロンプトを作成する。
        """
        # 日本語が含まれる場合が多いため、本来は翻訳が必要だが、
        # ここではプロンプトの構造を示す。
        # 実際の実装ではコンセプト生成時に英語のキーワードも生成させると良い。
        
        appearance = character["appearance"]
        style = character["style"]
        type_ = character["type"]
        
        # 簡易的な英訳辞書やロジック（またはそのまま渡してSDが理解できる範囲で）
        # 理想: コンセプトJSONに英語フィールドを含める
        
        return f"{type_}, {appearance}, {style}, chibi, kawaii"

if __name__ == "__main__":
    # Test
    pg = PromptGenerator()
    concept = {
        "character": {
            "type": "cat",
            "appearance": "white, round eyes",
            "style": "simple, pastel"
        },
        "expressions": [
            {"id": 1, "text": "Hello", "expression": "waving hand"}
        ]
    }
    prompts = pg.generate_prompts(concept)
    print(prompts)
