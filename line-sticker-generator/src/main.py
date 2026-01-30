import argparse
import os
import sys
import yaml
import json
import time
from dotenv import load_dotenv

# モジュール検索パスの追加（srcディレクトリをパスに追加）
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from concept_generator import ConceptGenerator
from prompt_generator import PromptGenerator
from sticker_generator import StickerGenerator
from background_remover import BackgroundRemover
from image_processor import ImageProcessor
from package_creator import PackageCreator

def load_config(config_path="config/config.yaml"):
    # ルートディレクトリからの相対パスを想定
    base_dir = os.getcwd()
    abs_config_path = os.path.join(base_dir, config_path)
    if not os.path.exists(abs_config_path):
        # srcから実行された場合のフォールバック（親ディレクトリを参照）
        abs_config_path = os.path.join(os.path.dirname(os.getcwd()), config_path)
        
    with open(abs_config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)

def load_template(config, template_id):
    path = "config/concepts_template.json"
    if not os.path.exists(path):
        # src実行時のフォールバック
        path = "../config/concepts_template.json"
    
    if not os.path.exists(path):
        print("Template file not found.")
        return None
        
    with open(path, 'r', encoding='utf-8') as f:
        templates = json.load(f)
        for t in templates:
            if t['id'] == template_id:
                return t
    return None

def main():
    parser = argparse.ArgumentParser(description="LINE Sticker Generator System")
    parser.add_argument('--new', action='store_true', help='Generate new concept using Gemini')
    parser.add_argument('--template', type=int, help='Use existing template ID')
    parser.add_argument('--batch', type=int, default=1, help='Batch size (number of sticker sets)')
    parser.add_argument('--test', action='store_true', help='Test mode (generate only 5 stickers)')
    parser.add_argument('--genre', type=str, help='Genre for new concept generation')
    args = parser.parse_args()

    # Load Env
    load_dotenv("config/.env")
    if not os.getenv("GEMINI_API_KEY"):
        load_dotenv("../config/.env") # Try parent dir
        
    api_key = os.getenv("GEMINI_API_KEY")
    config = load_config()

    if not api_key:
        print("Error: GEMINI_API_KEY not found in .env")
        return

    # Initialize Modules
    print("Initializing modules...")
    concept_gen = ConceptGenerator(api_key)
    prompt_gen = PromptGenerator()
    sticker_gen = StickerGenerator(
        model_path=config['stable_diffusion']['model_path'],
        device=config['stable_diffusion'].get('device', 'cuda')
    )
    bg_remover = BackgroundRemover()
    img_processor = ImageProcessor()
    pkg_creator = PackageCreator(api_key)

    # Directories
    raw_dir = config['output']['raw_dir']
    processed_dir = config['output']['processed_dir']
    packages_dir = config['output']['packages_dir']

    for i in range(args.batch):
        print(f"\n=== Batch {i+1}/{args.batch} ===")
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        batch_raw_dir = os.path.join(raw_dir, timestamp)
        batch_processed_dir = os.path.join(processed_dir, timestamp)
        
        # 1. Concept Phase
        concept = None
        if args.new:
            print("Generating new concept...")
            concept = concept_gen.generate_concept(genre=args.genre)
        elif args.template:
            print(f"Loading template ID {args.template}...")
            concept = load_template(config, args.template)
        else:
            # Default to Template 1 if nothing specified
            print("Using default Template ID 1...")
            concept = load_template(config, 1)

        if not concept:
            print("Failed to get concept. Aborting batch.")
            continue

        print(f"Concept Title: {concept['title']}")
        
        # 2. Prompt Generation
        print("Generating prompts...")
        prompts = prompt_gen.generate_prompts(concept)
        if args.test:
            prompts = prompts[:5]
            print("Test mode: Generating only 5 stickers.")

        # 3. Image Generation (Stable Diffusion)
        print("Starting Image Generation (Stable Diffusion)...")
        generated_count = sticker_gen.generate_sticker_set(prompts, batch_raw_dir)
        sticker_gen.cleanup() # Free VRAM
        
        if generated_count == 0:
            print("No images generated. Skipping processing.")
            continue

        # 4. Background Removal
        print("Starting Background Removal (rembg)...")
        # Create temp dir for bg removed images
        bg_removed_dir = os.path.join(batch_processed_dir, "bg_removed")
        bg_remover.remove_background_batch(batch_raw_dir, bg_removed_dir)

        # 5. Image Processing (Resize & Create Main/Tab)
        print("Starting Image Processing (Pillow)...")
        final_dir = os.path.join(batch_processed_dir, "final")
        results = img_processor.process_sticker_set(bg_removed_dir, final_dir)
        print(f"Processed: {results}")

        # 6. Package Creation
        print("Creating Package (ZIP & Metadata)...")
        metadata = pkg_creator.generate_metadata(concept)
        pkg_name = f"sticker_package_{timestamp}.zip"
        if not os.path.exists(packages_dir):
            os.makedirs(packages_dir)
        pkg_path = os.path.join(packages_dir, pkg_name)
        
        saved_path = pkg_creator.create_package(final_dir, pkg_path, metadata)
        
        if saved_path:
            print(f"Done! Package saved to: {saved_path}")
        else:
            print("Failed to create package.")

if __name__ == "__main__":
    main()
