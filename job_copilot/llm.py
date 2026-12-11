"""Single place to choose the LLM provider for all scripts.

LLM_PROVIDER=groq   -> Groq openai/gpt-oss-120b (needs GROQ_API_KEY)
LLM_PROVIDER=ollama -> local Ollama (OLLAMA_MODEL, default gpt-oss:20b)
Unset: Groq if GROQ_API_KEY is set, otherwise local Ollama.
"""
import os
import time

import httpx
from deepagents import HarnessProfile, register_harness_profile

from job_copilot import config  # noqa: F401  (.env yahin load hota hai)

# Groq free tier mein 8K tokens/minute ki limit hai. Deep agent ke built-in
# tools ke schemas har request ke saath jaate hain, isliye jo tools hamare
# project mein kaam ke nahi, unhe model se chhupa dete hain.
GROQ_EXCLUDED_TOOLS = frozenset({
    "grep", "glob", "delete",      # pehle se
    "ls", "read_file", "edit_file",  # is script mein sirf write_file chahiye
    "task",                          # subagents Topic 5 mein aayenge
})


class _Retry403Transport(httpx.HTTPTransport):
    """Requesty kabhi-kabhi upstream provider ka random 403 {"origin":"provider"}
    forward kar deta hai (same request dobara bhejne par chal jaata hai).
    OpenAI client 403 retry nahi karta, isliye yahan retry karte hain.
    Concurrent-requests 429 ko bhi yahin lambe backoff ke saath retry karte hain."""

    def handle_request(self, request):
        # 403 provider: chhota wait. 429 "concurrent requests": parallel subagents
        # ki wajah se aata hai, dusre requests khatam hone tak lamba wait.
        for attempt in range(20):
            response = super().handle_request(request)
            if response.status_code not in (403, 429):
                return response
            response.read()
            body = response.content
            is_403 = response.status_code == 403 and b'"origin":"provider"' in body
            is_429 = response.status_code == 429 and b"concurrent requests" in body
            if not (is_403 or is_429) or attempt == 19:
                return response
            response.close()
            time.sleep(min(2 + attempt * 2, 15) if is_429 else 1 + min(attempt, 4))
        return response


def get_model(temperature: float = 0.3, timeout: int = 300):
    provider = os.getenv("LLM_PROVIDER") or (
        "requesty" if os.getenv("REQUESTY_API_KEY")
        else "groq" if os.getenv("GROQ_API_KEY")
        else "ollama"
    )
    print(f"[llm] provider = {provider}")

    if provider == "requesty":
        from langchain_openai import ChatOpenAI

        # Requesty ek gateway hai jo OpenAI jaisi API deta hai, isliye
        # ChatOpenAI use karte hain, bas base_url badalna padta hai.
        return ChatOpenAI(
            model=os.getenv("REQUESTY_MODEL", "nvidia/nemotron-3.5-lightning-30b-a3b"),
            base_url="https://router.requesty.ai/v1",
            api_key=os.getenv("REQUESTY_API_KEY"),
            temperature=temperature,
            timeout=timeout,
            max_retries=8,
            http_client=httpx.Client(transport=_Retry403Transport(), timeout=timeout),
        )

    if provider == "groq":
        from langchain_groq import ChatGroq

        register_harness_profile("groq", HarnessProfile(excluded_tools=GROQ_EXCLUDED_TOOLS))
        return ChatGroq(
            model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
            temperature=temperature,
            timeout=timeout,
            max_retries=3,
        )

    from langchain_ollama import ChatOllama
    return ChatOllama(
        model=os.getenv("OLLAMA_MODEL", "gpt-oss:20b"),
        temperature=temperature,
        timeout=timeout,
    )
