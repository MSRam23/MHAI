from llama_cpp import Llama
import os

MODEL_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "models", "SmallThinker-3B-Preview-Q4_K_M.gguf")
)

llm = Llama(
    model_path=MODEL_PATH,
    n_gpu_layers=16,
    n_threads=4,
    low_vram=True,
    backend="cuda"
)

print("Model loaded successfully!")
