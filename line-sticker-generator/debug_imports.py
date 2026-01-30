import sys
print(f"Python: {sys.version}")

try:
    import torch
    print(f"Torch: {torch.__version__}")
    print(f"CUDA Available: {torch.cuda.is_available()}")
except Exception as e:
    print(f"Torch Import Error: {e}")

try:
    from diffusers import StableDiffusionPipeline
    print("Diffusers Imported Successfully")
except Exception as e:
    print(f"Diffusers Import Error: {e}")

try:
    import xformers
    print(f"xformers: {xformers.__version__}")
except Exception as e:
    print(f"xformers Import Error: {e}")
