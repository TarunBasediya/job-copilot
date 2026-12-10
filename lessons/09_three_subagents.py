from datetime import date
from pathlib import Path

from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend

from job_copilot.llm import get_model
from job_copilot.config import OUTPUT_DIR
from job_copilot.tools.research_factory import make_research_tools
from job_copilot.tools.research import reset_state, fetched_urls, seen_urls
from job_copilot.utils.url_check import check_urls

model = get_model()

OUTPUT_DIR.mkdir(exist_ok=True)
backend = FilesystemBackend(root_dir=OUTPUT_DIR.resolve(), virtual_mode=True)

reset_state()
TODAY = date.today().isoformat()


def make_researcher(name: str, focus: str, search_hint: str):
    # Har subagent ko apne tools (apna budget): 2 search, 2 fetch
    web_search, fetch_page = make_research_tools(max_searches=2, max_fetches=2)
    return {
        "name": name,
        "description": f"Researches ONLY {focus} of a company. Returns facts with source URLs.",
        "system_prompt": (
            f"Today's date is {TODAY}. You research ONLY: {focus}.\n"
            f"Hint for searching: {search_hint}\n"
            "Use web_search first, then fetch_page on at most 2 pages.\n"
            "Return at most 6 bullet facts. Each bullet ends with the exact source URL.\n"
            "Include the date of an item only if it appears in the tool results.\n"
            "Only report facts that appear in tool results. Say 'Not found' if missing."
        ),
        "tools": [web_search, fetch_page],
    }


subagents = [
    make_researcher("overview-researcher",
                    "the company overview (what it is, mission, founding, size, funding)",
                    "company about page, Wikipedia"),
    make_researcher("products-researcher",
                    "the company's products and current model/product lineup",
                    "official product pages, model announcements"),
    make_researcher("news-researcher",
                    "recent news from the last 12 months",
                    "include the current year in the query"),
]

MAIN_PROMPT = f"""You are the lead of a company research team. Today's date is {TODAY}.
You have no search tools yourself. Delegate with the task tool: call
overview-researcher, products-researcher and news-researcher, once each,
with the company name in the description.
Then write the final brief to /company_research.md with sections:
Overview, Products, Recent News, Sources.
Rules for the brief:
- Use only facts the researchers returned. Keep the source URL next to each bullet.
- If two researchers give different numbers for the same thing, show both with
  their sources. Do not pick one.
- Recent News must contain only items from the last 12 months before {TODAY}.
File tool parameters: write_file(file_path, content).
"""

agent = create_deep_agent(
    model=model,
    system_prompt=MAIN_PROMPT,
    tools=[],
    subagents=subagents,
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
        else:
            print("-", tc["name"])

print("\n=== WHAT EACH SUBAGENT RETURNED ===")
for m in result["messages"]:
    if getattr(m, "type", "") == "tool" and getattr(m, "name", "") == "task":
        print("\n--- result ---")
        print(m.content)

print("\n=== company_research.md ===")
brief = OUTPUT_DIR / "company_research.md"
text = brief.read_text(encoding="utf-8") if brief.exists() else ""
print(text or "(file not created)")

print("\n=== URL CHECK (done by code) ===")
for status, url in check_urls(text, fetched_urls(), seen_urls()):
    print(f"[{status}] {url}")
print("pages fetched:", len(fetched_urls()))
print("messages in main agent's history:", len(result["messages"]))