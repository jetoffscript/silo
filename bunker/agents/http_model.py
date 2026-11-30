"""Stateless chat-completions client. The game supplies a fresh role-local view for each call."""
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class ChatEndpoint:
    def __init__(self, base, model, key=None, timeout=45):
        parts = urlsplit(base)
        if (
            parts.scheme not in ("http", "https")
            or not parts.hostname
            or parts.username
            or parts.password
            or parts.query
            or parts.fragment
            or not model.strip()
        ):
            raise ValueError("请指定服务的 http(s) API 基址和模型名，例如 http://127.0.0.1:8080/v1。")
        self.endpoint = base.rstrip("/") + "/chat/completions"
        self.model = model
        self.key = key
        self.timeout = timeout
        self.client = build_opener(NoRedirect())

    @staticmethod
    def prepare_messages(messages):
        if messages and messages[-1]["role"] == "assistant":
            opening = messages[-1]["content"]
            return [*messages[:-1], {"role": "user", "content": f"请以「{opening}」开头起草一封完整的简短回信。只输出回信正文。"}]
        return messages

    def __call__(self, messages):
        return self.complete(messages, temperature=0)

    def sample_action(self, messages, seed):
        return self.complete(messages, temperature=1.0, seed=seed)

    def complete(self, messages, temperature, seed=None):
        payload = dict(
            model=self.model,
            messages=self.prepare_messages(messages),
            temperature=temperature,
            max_tokens=160,
            stream=False,
        )
        if seed is not None:
            payload["seed"] = seed
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.key:
            headers["Authorization"] = "Bearer " + self.key
        request = Request(
            self.endpoint, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"), headers=headers
        )
        try:
            with self.client.open(request, timeout=self.timeout) as response:
                result = json.load(response)
        except HTTPError as error:
            error.close()
            raise RuntimeError(f"模型服务返回 HTTP {error.code}。") from None
        except (OSError, URLError, ValueError):
            raise RuntimeError("模型服务未连通、响应超时或未返回 JSON。") from None
        try:
            text = result["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise RuntimeError("模型服务的响应缺少 choices[0].message.content。") from None
        if not isinstance(text, str) or not text.strip():
            raise RuntimeError("模型服务返回了空文本。")
        return text
