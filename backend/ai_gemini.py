"""
The only file that talks to Google. To use another company's AI, write a class with the
same three methods and add it to PROVIDERS in agent.py.
"""
import json
import logging

from config import AI_API_KEY, AI_MODEL

log = logging.getLogger("uvicorn.error")


class AIError(Exception):
    """The AI didn't answer. busy means Google's own limit was reached."""
    def __init__(self, busy: bool = False):
        self.busy = busy


def _text(kind: str, text: str) -> dict:
    return {"type": kind, "content": [{"type": "text", "text": text}]}


class GeminiChat:
    """One message and the AI's work on it."""

    def __init__(self, system: str, tools: list, lines: list):
        """lines: (who, text) pairs, oldest first, where who is "user" or "ai"."""
        # Loaded only when needed: it is slow to load, and the app must wake up quickly
        from google import genai

        self.client = genai.Client(api_key=AI_API_KEY, http_options={"retry_options": {
            # The library sends a failed request again even with attempts=0, which would use up
            # the free limit. It retries only these statuses, and Google never sends 418.
            "attempts": 0, "http_status_codes": [418]}})
        self.system = system
        self.tools  = [{"type": "function", **tool} for tool in tools]
        self.steps  = [_text("user_input" if who == "user" else "model_output", text) for who, text in lines]
        self.tokens = (0, 0)  # sent and written, for checking the cost

    def reply(self, timeout: float) -> tuple:
        """Asks the AI. Returns its text and the tools it wants to use, as (id, name, arguments)."""
        try:
            answer = self.client.interactions.create(
                model=AI_MODEL, store=False, input=self.steps, tools=self.tools,
                system_instruction=self.system, timeout=timeout,
                generation_config={"max_output_tokens": 1024, "thinking_level": "low"},
            )
            steps = answer.steps or []
            # Google needs its own steps back unchanged, or it refuses the next request
            self.steps += [step.model_dump(mode="json", exclude_none=True) for step in steps]
            if answer.usage:
                self.tokens = (self.tokens[0] + (answer.usage.total_input_tokens or 0),
                               self.tokens[1] + (answer.usage.total_output_tokens or 0))
            return answer.output_text or "", [(s.id, s.name, s.arguments) for s in steps if s.type == "function_call"]
        except Exception as e:
            status = getattr(e, "status_code", None)
            # Only the kind of error: the full text could contain the message or the key
            log.warning("AI request failed: %s %s", type(e).__name__, status)
            raise AIError(busy=status == 429) from None

    def add_result(self, call_id: str, name: str, result: dict):
        self.steps.append({"type": "function_result", "call_id": call_id, "name": name,
                           "result": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}]})
