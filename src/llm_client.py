"""Pluggable LLM adapter. Default: deterministic local stub.
Token counts are estimated from the actual prompt text (~4 chars/token),
so stuffing raw tool JSON into the prompt really costs more — that is the
token-bloat mechanism under test. Swap in a real provider by implementing
generate() and returning provider-reported usage."""
from dataclasses import dataclass
@dataclass
class LLMReply:
    text: str; input_tokens: int; output_tokens: int; model: str = "safetriage-stub-1"
class StubLLM:
    model = "safetriage-stub-1"; provider = "local-stub"
    def generate(self, prompt: str, reply: str) -> LLMReply:
        return LLMReply(reply, max(1, len(prompt) // 4), max(1, len(reply) // 4), self.model)
