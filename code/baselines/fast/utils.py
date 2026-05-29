from typing import Dict, List, Any
import numpy as np
import gc
import torch
import random
import json

def clear_gpu_memory():
    gc.collect()
    torch.cuda.empty_cache()

def save_results(args, results: Dict, method: str):
    """Save results to JSON file"""
    output_file = os.path.join(args.output_dir, f"{method}.json")
    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    with open(output_file, 'w') as fout:
        json.dump(results, fout, indent=4)
    print(f"Results saved to {output_file}")

def setup_seed(seed):
    """Set random seeds for reproducibility"""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
