from datetime import date
from pathlib import Path

from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend

import job_copilot.tools.research as rt
from job_copilot.llm import get_model
from job_copilot.config import OUTPUT_DIR
from job_copilot.tools.research import web_search, fetch_page, reset_state, fetched_urls, seen_urls

model = get_model()

OUTPUT_DIR.mkdir(exist_ok=True)
backend = FilesystemBackend(root_dir=OUTPUT_DIR.resolve(), virtual_mode=True)

# Is script mein ek hi subagent research karega, isliye budget thoda bada
rt.SEARCH_LIMIT = 4
rt.FETCH_LIMIT = 3
reset_state()

TODAY = date.today().isoformat()

researcher = {
    "name": "researcher",
    "description": (
        "Researches one topic about a company using web_search and fetch_page. "
        "Returns a short list of facts, each with its source URL."
    ),
    "system_prompt": (
        f"Today's date is {TODAY}. You research ONE topic given in the task.\n"
        "Use web_search first, then fetch_page on at most 2 pages.\n"
        "Return at most 8 bullet facts. Each bullet ends with the source URL.\n"
        "Only report facts that appear in tool results. Say 'Not found' if missing."
    ),
    "tools": [web_search, fetch_page],
}

MAIN_PROMPT = f"""You are the lead of a company research team. Today's date is {TODAY}.
You have no search tools yourself. Delegate research with the task tool,
using subagent_type "researcher". Call it once, with a clear description of
what to find (overview, products, recent news).
Then write the final brief to /company_research.md with sections:
Overview, Products, Recent News, Sources. Use only facts the researcher returned.
File tool parameters: write_file(file_path, content).
"""

agent = create_deep_agent(
    model=model,
    system_prompt=MAIN_PROMPT,
    tools=[],
    subagents=[researcher],
    backend=backend,
)

result = agent.invoke(
    {"messages": [{"role": "user", "content": "Research the company: Anthropic"}]}
)

print("=== MAIN AGENT'S TOOL CALLS ===")
for m in result["messages"]:
    for tc in getattr(m, "tool_calls", None) or []:
        if tc["name"] == "task":
            print("- task ->", tc["args"].get("subagent_type"))
            print("    description:", tc["args"].get("description", "")[:200])
        else:
            print("-", tc["name"])

print("\n=== WHAT THE SUBAGENT RETURNED TO THE MAIN AGENT ===")
for m in result["messages"]:
    if getattr(m, "type", "") == "tool" and getattr(m, "name", "") == "task":
        print(m.content)

print("\n=== SUBAGENT'S OWN WORK (seen only via our counters) ===")
print("pages fetched:", fetched_urls())
print("urls seen in search results:", len(seen_urls()))
print("messages in main agent's history:", len(result["messages"]))

print("\n=== company_research.md ===")
brief = OUTPUT_DIR / "company_research.md"
print(brief.read_text(encoding="utf-8") if brief.exists() else "(file not created)")