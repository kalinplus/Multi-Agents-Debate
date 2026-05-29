from transformers import AutoModelForCausalLM, AutoTokenizer
import torch
import time
import os

def from_pretrained(cls, model_name, kwargs, cache_dir):
    # use local model if it exists
    local_path = os.path.join(cache_dir, 'local.' + model_name.replace("/", "_"))
    if os.path.exists(local_path):
        return cls.from_pretrained(local_path, **kwargs)
    return cls.from_pretrained(model_name, **kwargs, cache_dir=cache_dir)

# predefined models
model_fullnames = {  'gpt2': 'gpt2',
                     'gpt2-xl': 'gpt2-xl',
                     'opt-2.7b': 'facebook/opt-2.7b',
                     'gpt-neo-2.7b': 'EleutherAI/gpt-neo-2.7B',
                     'gpt-j-6b': 'local.gpt-j-6b',  # local
                     'gpt-j-6b-instruct': 'local.gpt-j-6b-instruct',  # local
                     'gpt-neox-20b': 'EleutherAI/gpt-neox-20b',
                     'mgpt': 'sberbank-ai/mGPT',
                     'pubmedgpt': 'stanford-crfm/pubmedgpt',
                     'mt5-xl': 'google/mt5-xl',
                     'llama-13b': 'huggyllama/llama-13b',
                     'llama2-13b': 'TheBloke/Llama-2-13B-fp16',
                     'llama2-7b': 'local.llama-2-7b',  # local
                     'llama2-7b-chat': 'local.llama-2-7b-chat-hf',  # local
                     'llama2-7b-chat-uncensored': 'local.llama2_7b_chat_uncensored',  # local
                     'llama2-7b-instruct': 'local.Llama-2-7b-instruct',  # local
                     'llama2-7b-32k-instruct': 'local.Llama-2-7B-32K-Instruct',  # local
                     'llama3.1-8b': 'local.Meta-Llama-3.1-8B',  # local
                     'llama3.1-8b-instruct': 'local.Meta-Llama-3.1-8B-Instruct',  # local
                     'bloom-7b1': 'bigscience/bloom-7b1',
                     'opt-13b': 'facebook/opt-13b',
                     'falcon-7b': 'tiiuae/falcon-7b',
                     'falcon-7b-instruct': 'tiiuae/falcon-7b-instruct',
                     'qwen2.5-7b': 'local.Qwen2.5-7B',  # local
                     'qwen2.5-7b-instruct': 'local.Qwen2.5-7B-Instruct',  # local
                     'mistral-nemo': 'local.Mistral-Nemo-Base-2407',  # local
                     'mistral-nemo-instruct': 'local.Mistral-Nemo-Instruct-2407',  # local
                     }
float16_models = ['gpt-neo-2.7B', 'gpt-j-6B', 'gpt-neox-20b', 'llama-13b', 'llama2-13b', 'bloom-7b1', 'opt-13b',
                  'falcon-7b', 'falcon-7b-instruct']

def get_model_fullname(model_name):
    return model_fullnames[model_name] if model_name in model_fullnames else model_name

def load_model(model_name, device, cache_dir):
    model_fullname = get_model_fullname(model_name)
    print(f'Loading model {model_fullname}...')

    is_local = model_fullname.startswith('local.')
    if is_local:
        model_path = os.path.join(cache_dir, model_fullname.replace("local.", ""))

        if not os.path.exists(model_path):
            raise ValueError(f"Local model path {model_path} does not exist.")

        print(f"Loading local model from {model_path}")

        model_kwargs = {
            'device_map': device,
            'torch_dtype': torch.float16,
            'local_files_only': True,
        }

        model = AutoModelForCausalLM.from_pretrained(model_path, **model_kwargs)

    else:
        model_kwargs = {}
        if model_name in float16_models:
            model_kwargs.update(dict(dtype=torch.float16))
        if 'gpt-j' in model_name:
            model_kwargs.update(dict(revision='float16'))
        if 'falcon' in model_name:
            model_kwargs.update(dict(trust_remote_code=True))
        if os.environ.get("HF_HUB_OFFLINE", "0") == "1":
            model_kwargs.update(dict(local_files_only=True))

        if 'falcon' in model_name.lower():
            model_kwargs = {
                'device_map': device,
                'torch_dtype': torch.float16,
                'trust_remote_code': True
            }
        else:
            model_kwargs = {
                'device_map': device,
                'torch_dtype': torch.float16,
            }
        model = from_pretrained(AutoModelForCausalLM, model_fullname, model_kwargs, cache_dir)
    start = time.time()
    has_device_map = model_kwargs.get("device_map") is not None
    if not has_device_map:
        try:
            model.to(device)
        except Exception:
            pass
    print(f'DONE ({time.time() - start:.2f}s)')
    return model

def load_tokenizer(model_name, cache_dir):
    model_fullname = get_model_fullname(model_name)

    is_local = model_fullname.startswith('local.')

    if is_local:
        local_name = model_fullname.replace('local.', '')
        model_path = os.path.join(cache_dir, local_name)

        if not os.path.exists(model_path):
            raise FileNotFoundError(f"Local model not found at: {model_path}")

        print(f"Loading tokenizer from local path: {model_path}")

        optional_tok_kwargs = {
            'padding_side': 'right',
            'local_files_only': True,
        }

        base_tokenizer = AutoTokenizer.from_pretrained(model_path, **optional_tok_kwargs)

    else:
        optional_tok_kwargs = {}
        if "facebook/opt-" in model_fullname:
            print("Using non-fast tokenizer for OPT")
            optional_tok_kwargs['fast'] = False
        optional_tok_kwargs['padding_side'] = 'right'
        base_tokenizer = from_pretrained(AutoTokenizer, model_fullname, optional_tok_kwargs, cache_dir=cache_dir)

    if base_tokenizer.pad_token_id is None:
        base_tokenizer.pad_token_id = base_tokenizer.eos_token_id
        if '13b' in model_fullname:
            base_tokenizer.pad_token_id = 0
    return base_tokenizer
