"""Single place to choose the LLM provider for all scripts.

LLM_PROVIDER=groq   -> Groq openai/gpt-oss-120b (needs GROQ_API_KEY)
LLM_PROVIDER=ollama -> local Ollama (OLLAMA_MODEL, default gpt-oss:20b)
Unset: Groq if GROQ_API_KEY is set, otherwise local Ollama.
"""
import os

from deepagents import HarnessProfile, register_harness_profile

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Groq free tier mein 8K tokens/minute ki limit hai. Deep agent ke built-in
# tools ke schemas har request ke saath jaate hain, isliye jo tools hamare
# project mein kaam ke nahi, unhe model se chhupa dete hain.
GROQ_EXCLUDED_TOOLS = frozenset({
    "grep", "glob", "delete",      # pehle se
    "ls", "read_file", "edit_file",  # is script mein sirf write_file chahiye
    "task",                          # subagents Topic 5 mein aayenge
})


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
    provider = os.getenv("LLM_PROVIDER") or ("groq" if os.getenv("GROQ_API_KEY") else "ollama")
    print(f"[llm] provider = {provider}")

    if provider == "groq":
        from langchain_groq import ChatGroq

        # create_deep_agent se PEHLE register hona chahiye (get_model pehle call hota hai)
        register_harness_profile("groq", HarnessProfile(excluded_tools=GROQ_EXCLUDED_TOOLS))

        return ChatGroq(
            model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
            temperature=temperature,
            timeout=timeout,
            max_retries=3,  # retries on 429 rate limits
        )

    from langchain_ollama import ChatOllama
    return ChatOllama(
        model=os.getenv("OLLAMA_MODEL", "gpt-oss:20b"),
        temperature=temperature,
        timeout=timeout,
    )