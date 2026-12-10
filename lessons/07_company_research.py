from pathlib import Path

from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
from langchain.agents.middleware import TodoListMiddleware

from job_copilot.utils.debug import show_tool_calls, show_todo_history
from job_copilot.llm import get_model
from job_copilot.config import OUTPUT_DIR
from job_copilot.tools.research import web_search, fetch_page
from job_copilot.middleware.tool_repair import ToolCallRepairMiddleware
from datetime import date

from job_copilot.tools.research import web_search, fetch_page, reset_state, fetched_urls, seen_urls
from job_copilot.utils.url_check import check_urls

model = get_model()

OUTPUT_DIR.mkdir(exist_ok=True)
backend = FilesystemBackend(root_dir=OUTPUT_DIR.resolve(), virtual_mode=True)

SYSTEM_PROMPT = """You are a company research assistant helping a job seeker.

Rules:
1. Begin with write_todos. Mark an item completed only after its work is done.
2. Use web_search first, then fetch_page on at most 2 promising results.
3. Only state facts that appear in tool results. If something could not be
   found, write "Not found" for it instead of guessing.
4. Save the final brief to /company_research.md with these sections:
   Overview, Products, Recent News, Sources.
5. Under Sources, list every URL you actually used.
6. Finish with a 3-line summary.
7. File tool parameters (use these exact names):
   write_file(file_path, content), read_file(file_path),
   edit_file(file_path, old_string, new_string), ls(path).
"""

SYSTEM_PROMPT += (
    f"\nToday's date is {date.today().isoformat()}. "
    "Only list items from the last 12 months under Recent News, and only use dates "
    "that appear in the tool results. If a date is not shown, write the item without a date.\n"
)
reset_state()

SHORT_TODO_PROMPT = (
    "Use write_todos to keep a short plan. "
    "Mark an item completed only after its work is done. "
    "Before your final answer, call write_todos once more so every item is completed. "
    "Then write the final answer as a separate message. "
    "Never put instructions to yourself in the final answer."
)
SHORT_TODO_DESC = (
    "Create or update the task list. Pass todos: a list of {content, status} "
    "where status is pending, in_progress or completed. Keep 3-5 short items."
)

agent = create_deep_agent(
    model=model,
    system_prompt=SYSTEM_PROMPT,
    tools=[web_search, fetch_page],
    middleware=[
        TodoListMiddleware(
            system_prompt=SHORT_TODO_PROMPT,
            tool_description=SHORT_TODO_DESC,
        ),
        ToolCallRepairMiddleware(),
    ],
    backend=backend,
)

company = "Anthropic"
result = agent.invoke(
    {"messages": [{"role": "user", "content": f"Research the company: {company}"}]}
)

show_tool_calls(result)
show_todo_history(result)

print("\n=== company_research.md ===")
brief = OUTPUT_DIR / "company_research.md"
print(brief.read_text(encoding="utf-8") if brief.exists() else "(file not created)")

print("\n=== FINAL ANSWER ===")
print(result["messages"][-1].content)

print("\n=== URL CHECK (done by code, not by the model) ===")
brief_text = brief.read_text(encoding="utf-8") if brief.exists() else ""
for status, url in check_urls(brief_text, fetched_urls(), seen_urls()):
    print(f"[{status}] {url}")
print("fetched by tool:", fetched_urls())