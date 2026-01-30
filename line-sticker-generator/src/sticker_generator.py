from diffusers import StableDiffusionPipeline, DPMSolverMultistepScheduler
import torch
from typing import Dict, List, Any
import os
from tqdm import tqdm
import time

class StickerGenerator:
    def __init__(self, model_path: str = "runwayml/stable-diffusion-v1-5", device: str = "cuda"):
        self.device = device
        self.model_path = model_path
        self.pipe = None
        self._initialize_pipeline()

    def _initialize_pipeline(self):
        print(f"Loading Stable Diffusion model from {self.model_path}...")
        try:
            self.pipe = StableDiffusionPipeline.from_pretrained(
                self.model_path,
                torch_dtype=torch.float16 if self.device == "cuda" else torch.float32,
                use_safetensors=True
            )
            
            # Scheduler: DPM++ 2M Karras
            self.pipe.scheduler = DPMSolverMultistepScheduler.from_config(
                self.pipe.scheduler.config,
                algorithm_type="dpmsolver++",
                solver_order=2,
                use_karras_sigmas=True
            )
            
            self.pipe.to(self.device)
            
            # xformersの有効化（インストールされている場合）
            try:
                self.pipe.enable_xformers_memory_efficient_attention()
                print("xformers enabled.")
            except Exception as e:
                print(f"xformers not available, using standard attention: {e}")

            # 安全フィルターの無効化（スタンプ生成のため誤検知を防ぐ）
            self.pipe.safety_checker = None
            self.pipe.requires_safety_checker = False
            
            # IP-Adapterの読み込み
            try:
                print("Loading IP-Adapter...")
                self.pipe.load_ip_adapter("h94/IP-Adapter", subfolder="models", weight_name="ip-adapter_sd15.bin")
                # デフォルトのスケール設定 (0.6くらいが程よい)
                self.pipe.set_ip_adapter_scale(0.6)
            except Exception as e:
                print(f"Warning: IP-Adapter load failed (Feature disabled): {e}")

        except Exception as e:
            print(f"Error initializing pipeline: {e}")
            raise

    def generate_sticker(self, prompt: Dict[str, Any], output_path: str, reference_image_path: str = None) -> bool:
        """
        単一のスタンプ画像を生成する。エラー時3回リトライ。
        reference_image_pathが指定された場合、IP-Adapterを使用する。
        """
        max_retries = 3
        
        # リファレンス画像の読み込み
        ip_adapter_image = None
        if reference_image_path and os.path.exists(reference_image_path):
            try:
                from PIL import Image
                ip_adapter_image = Image.open(reference_image_path)
            except Exception as e:
                print(f"Failed to load reference image: {e}")

        for attempt in range(max_retries):
            try:
                generator = torch.Generator(self.device).manual_seed(prompt["seed"])
                
                # IP-Adapter用の引数準備
                kwargs = {}
                if ip_adapter_image:
                    kwargs["ip_adapter_image"] = ip_adapter_image
                
                image = self.pipe(
                    prompt=prompt["positive"],
                    negative_prompt=prompt["negative"],
                    width=512,
                    height=512,
                    num_inference_steps=30,
                    guidance_scale=7.5,
                    generator=generator,
                    **kwargs
                ).images[0]
                
                image.save(output_path)
                return True
            except Exception as e:
                print(f"Generation failed (attempt {attempt+1}/{max_retries}): {e}")
                time.sleep(1)
        
        return False

    def generate_sticker_set(self, prompts: List[Dict[str, Any]], output_dir: str, reference_image_path: str = None) -> int:
        """
        40個のスタンプ画像をバッチ生成する。
        """
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
            
        success_count = 0
        for prompt in tqdm(prompts, desc="Generating Stickers"):
            # IDを0埋めファイル名にする (01.png, 02.png...)
            file_name = f"{int(prompt['id']):02d}.png"
            output_path = os.path.join(output_dir, file_name)
            
            if self.generate_sticker(prompt, output_path, reference_image_path):
                success_count += 1
            else:
                print(f"Failed to generate sticker {prompt['id']}")
                
        return success_count

    def cleanup(self):
        if self.pipe:
            del self.pipe
            torch.cuda.empty_cache()
