"""Groq jaise providers tool call ko server par validate karte hain.
Model galat parameter naam bheje toh HTTP 400 (code: tool_use_failed) aata hai
aur poora agent crash ho jata hai.

Yeh middleware us error ko pakadta hai, error ka message model ko wapas dikhata
hai, aur model ko dobara try karne deta hai.
"""
from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import HumanMessage


def _error_info(exc: Exception):
    """(is_tool_use_failed, short_message) nikalta hai, provider ke SDK ko import kiye bina."""
    body = getattr(exc, "body", None)
    err = body.get("error", body) if isinstance(body, dict) else {}
    code = err.get("code") if isinstance(err, dict) else None
    message = err.get("message") if isinstance(err, dict) else None
    is_tool_failure = code == "tool_use_failed" or "tool_use_failed" in str(exc)
    return is_tool_failure, (message or str(exc))[:500]  # failed_generation jaan-boojh ke nahi bhej rahe


def _hint(message: str) -> HumanMessage:
    return HumanMessage(
        content=(
            f"Your last tool call was rejected before it ran: {message}\n"
            "Call the tool again. Use the exact parameter names from its schema."
        )
    )


class ToolCallRepairMiddleware(AgentMiddleware):
    def __init__(self, max_repairs: int = 2):
        super().__init__()
        self.max_repairs = max_repairs

    def wrap_model_call(self, request, handler):
        base_messages = list(request.messages)
        for attempt in range(self.max_repairs + 1):
            try:
                return handler(request)
            except Exception as exc:
                is_tool_failure, message = _error_info(exc)
                if not is_tool_failure or attempt == self.max_repairs:
                    raise
                print(f"[repair] tool call rejected (attempt {attempt + 1}): {message}")
                # Hint sirf is request mein jaata hai, agent ki saved state mein nahi
                request = request.override(messages=[*base_messages, _hint(message)])

    async def awrap_model_call(self, request, handler):
        base_messages = list(request.messages)
        for attempt in range(self.max_repairs + 1):
            try:
                return await handler(request)
            except Exception as exc:
                is_tool_failure, message = _error_info(exc)
                if not is_tool_failure or attempt == self.max_repairs:
                    raise
                print(f"[repair] tool call rejected (attempt {attempt + 1}): {message}")
                request = request.override(messages=[*base_messages, _hint(message)])