"""The local MLX adapter. Each call starts with the supplied role-local messages."""
import os
import re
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


PRIORITY_FORMAT = ("请用两行回答。第一行写“行动：”和一个可选行动的原文。"
                   "第二行写“看重：”，用一句自己的话说此刻最看重什么。")


def split_priority(raw):
    """只读取模型明确给出的字段。缺少理由仍允许执行单独的合法选项。"""
    lines = raw.strip().splitlines()
    if not lines:
        return "", None
    action_field = r"^(?:\*\*)?行动\s*[：:]\s*(?:\*\*)?\s*"
    priority_field = r"^(?:\*\*)?看重\s*[：:]\s*(?:\*\*)?\s*"
    action = re.sub(action_field, "", lines[0].strip())
    rest = [line.strip() for line in lines[1:] if line.strip()]
    if not rest:
        return action, None
    if re.match(priority_field, rest[0]) and not any(re.match(action_field, line) for line in rest):
        explicit = re.sub(priority_field, "", rest[0]).strip()
        if any(re.match(priority_field, line) for line in rest[1:]):
            explicit = None
        return action, explicit or None
    return raw, None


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
