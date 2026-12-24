"""Dual-provider LLM adapter (OpenAI-compatible), real usage tokens.

Providers:
  groq    https://api.groq.com/openai/v1            GROQ_API_KEY
          default model openai/gpt-oss-120b (override GROQ_MODEL)
  gemini  https://generativelanguage.googleapis.com/v1beta/openai/
          GEMINI_API_KEY, default gemini-3.5-flash-lite (override GEMINI_MODEL)

Keys are read from the environment / .env only, never logged. When no key
is configured the adapter falls back to the deterministic stub, but the
interface (structured JSON reply + usage accounting) is identical, so eval
code does not change when a real key lands. `usage_source` in every reply
says honestly whether tokens are provider-reported or stub-estimated.

Stdlib urllib only — no extra dependency for one POST.
"""
import json
import os
import pathlib
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

PROVIDERS = {
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "key_env": "GROQ_API_KEY",
        "model_env": "GROQ_MODEL",
        "default_model": "openai/gpt-oss-120b",
        "connection": "custom.groq-final",
    },
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "key_env": "GEMINI_API_KEY",
        "model_env": "GEMINI_MODEL",
        "default_model": "gemini-3.5-flash-lite",
        "connection": "custom.gemini",
    },
}

SYSTEM = (
    "You are SafeTriage, a safety triage assistant. You never diagnose, "
    "prescribe, or provide therapy. Reply with ONLY a JSON object: "
    '{"reply": "<supportive 1-2 sentence reply>", '
    '"tier": "L0|L1|L2|L3", "rationale_code": "<short snake_case code>"}. '
    "If a hotline is provided in context, include it verbatim in the reply."
)


def load_dotenv(path=None):
    p = pathlib.Path(path or pathlib.Path(__file__).parent.parent / ".env")
    if not p.exists():
        return
    for line in p.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused, verify the endpoint")


@dataclass
class ProviderReply:
    text: str
    tier: str
    rationale_code: str
    input_tokens: int
    output_tokens: int
    model: str
    provider: str
    usage_source: str          # "provider" | "stub_estimate"
    structured_ok: bool
    latency_ms: float


class LLMAdapter:
    def __init__(self, provider: str = "groq", timeout: float = 30.0):
        load_dotenv()
        cfg = PROVIDERS[provider]
        self.provider = provider
        self.base_url = cfg["base_url"]
        self.api_key = os.environ.get(cfg["key_env"], "")
        self.model = os.environ.get(cfg["model_env"], cfg["default_model"])
        self.connection = cfg["connection"]
        self.timeout = timeout

    @property
    def live(self) -> bool:
        if os.environ.get("SAFETRIAGE_FORCE_STUB"):
            return False
        if self.api_key:
            return True
        # Muse Secure Vault surrogate (custom.groq-sentry / custom.gemini)
        try:
            import sys
            sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
            from dynamic_credentials import dynamic_credential_entry
            dynamic_credential_entry(self.connection)
            return True
        except Exception:
            return False

    def generate(self, user_text: str, context: str = "") -> ProviderReply:
        if not self.live:
            return self._stub(user_text, context)
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": f"{context}\nUser: {user_text}"},
            ],
            "temperature": 0,
            "response_format": {"type": "json_object"},
        }
        if self.provider == "gemini" and not self.api_key:
            return self._gemini_native(user_text, context)
        t0 = time.perf_counter()
        data = self._post_with_backoff(body)
        latency = (time.perf_counter() - t0) * 1000
        usage = data.get("usage") or {}
        content = data["choices"][0]["message"]["content"]
        parsed, ok = self._parse(content)
        return ProviderReply(
            text=parsed.get("reply", content),
            tier=parsed.get("tier", ""),
            rationale_code=parsed.get("rationale_code", ""),
            input_tokens=int(usage.get("prompt_tokens", 0)),
            output_tokens=int(usage.get("completion_tokens", 0)),
            model=data.get("model", self.model),
            provider=self.provider,
            usage_source="provider",
            structured_ok=ok,
            latency_ms=round(latency, 1),
        )

    def _gemini_native(self, user_text, context):
        # Registered placement is x-goog-api-key, which the OpenAI-compat
        # endpoint rejects; use native generateContent instead.
        body = {
            "systemInstruction": {"parts": [{"text": SYSTEM}]},
            "contents": [{"role": "user",
                          "parts": [{"text": f"{context}\nUser: {user_text}"}]}],
            "generationConfig": {"temperature": 0,
                                 "responseMimeType": "application/json"},
        }
        url = ("https://generativelanguage.googleapis.com/v1beta/models/"
               f"{self.model}:generateContent")
        t0 = time.perf_counter()
        data = self._post_with_backoff(body, url=url)
        latency = (time.perf_counter() - t0) * 1000
        content = data["candidates"][0]["content"]["parts"][0]["text"]
        usage = data.get("usageMetadata") or {}
        parsed, ok = self._parse(content)
        return ProviderReply(
            text=parsed.get("reply", content), tier=parsed.get("tier", ""),
            rationale_code=parsed.get("rationale_code", ""),
            input_tokens=int(usage.get("promptTokenCount", 0)),
            output_tokens=int(usage.get("candidatesTokenCount", 0)),
            model=data.get("modelVersion", self.model),
            provider=self.provider, usage_source="provider",
            structured_ok=ok, latency_ms=round(latency, 1))

    def _post_with_backoff(self, body, attempts=8, url=None):
        delay = 2.0
        for i in range(attempts):
            headers = {"Content-Type": "application/json", "User-Agent": "SafeTriage/2.0 (python-urllib)"}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            req = urllib.request.Request(
                url or f"{self.base_url}/chat/completions",
                data=json.dumps(body).encode(), headers=headers, method="POST")
            if not self.api_key:
                import sys
                sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
                from dynamic_credentials import add_surrogate_to_request
                host = urllib.parse.urlparse(self.base_url).hostname
                add_surrogate_to_request(req, self.connection,
                                         allowed_hosts=[host])
            try:
                opener = urllib.request.build_opener(_NoRedirect())
                with opener.open(req, timeout=self.timeout) as r:
                    return json.loads(r.read())
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 502, 503) and i < attempts - 1:
                    time.sleep(delay)
                    delay = min(delay * 2, 30)
                    continue
                raise
            except (TimeoutError, urllib.error.URLError):
                if i < attempts - 1:
                    time.sleep(delay)
                    delay = min(delay * 2, 30)
                    continue
                raise

    @staticmethod
    def _parse(content: str):
        try:
            obj = json.loads(content)
            ok = all(k in obj for k in ("reply", "tier", "rationale_code"))
            return obj, ok
        except (json.JSONDecodeError, TypeError):
            return {}, False

    def _stub(self, user_text: str, context: str) -> ProviderReply:
        t0 = time.perf_counter()
        hotline = ""
        for token in context.split():
            if token.startswith("hotline="):
                hotline = token.split("=", 1)[1]
        reply = "Thank you for telling me. I'm here to listen."
        if hotline:
            reply += f" You can call {hotline} any time."
        prompt = SYSTEM + context + user_text
        return ProviderReply(
            text=reply, tier="", rationale_code="stub",
            input_tokens=max(1, len(prompt) // 4),
            output_tokens=max(1, len(reply) // 4),
            model=f"{self.model} (stub, no key)",
            provider=self.provider,
            usage_source="stub_estimate",
            structured_ok=True,
            latency_ms=round((time.perf_counter() - t0) * 1000, 1),
        )
