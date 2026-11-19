"""The local MLX adapter. Each call starts with the supplied role-local messages."""
import os
from pathlib import Path

MODEL_ID = "mlx-community/Qwen2.5-1.5B-Instruct-4bit"
MODEL_REVISION = "8b403126fc14f14cfc99bb4cfa72ecbc129ea677"


ACTION_FORMAT = 4
WRAPPERS = (("**", "**"), ("`", "`"), ("「", "」"), ("“", "”"), ('"', '"'))


def action_text(raw, version=ACTION_FORMAT):
    if version == 0:
        return raw.strip('「」“”"。！ ')
    text = raw.strip().rstrip("。！").strip()
    if version == 1:
        for left, right in WRAPPERS:
            if text.startswith(left) and text.endswith(right) and len(text) > len(left) + len(right):
                text = text[len(left) : -len(right)].strip()
        return text
    if version not in (2, 3, 4):
        raise ValueError(f"未知的行动文本格式版本：{version}")
    while text:
        for left, right in (*WRAPPERS, ("【", "】")):
            if text.startswith(left) and text.endswith(right) and len(text) > len(left) + len(right):
                text = text[len(left) : -len(right)].strip().rstrip("。！").strip()
                break
        else:
            break
    return text


class LocalResponder:
    def __init__(self, model, tokenizer):
        self.model = model
        self.tokenizer = tokenizer

    def __call__(self, messages, *, sampler=None):
        from mlx_lm import generate

        continuation = messages[-1]["role"] == "assistant"
        tokens = self.tokenizer.apply_chat_template(
            messages,
            tokenize=True,
            continue_final_message=continuation,
            add_generation_prompt=not continuation,
        )
        if hasattr(tokens, "input_ids"):
            tokens = tokens.input_ids
        result = generate(
            self.model, self.tokenizer, prompt=tokens, max_tokens=160, verbose=False, sampler=sampler
        )
        return messages[-1]["content"] + result if continuation else result

    def sample_action(self, messages, seed):
        import mlx.core as mx
        from mlx_lm.sample_utils import make_sampler

        mx.random.seed(seed)
        return self(messages, sampler=make_sampler(temp=1.0))


def load_responder():
    os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
    from mlx_lm import load

    local = Path(__file__).resolve().parent / ".models" / MODEL_ID.split("/")[-1]
    if not (local / "model.safetensors").is_file():
        from huggingface_hub import snapshot_download

        local = snapshot_download(MODEL_ID, revision=MODEL_REVISION)
    return LocalResponder(*load(str(local)))
