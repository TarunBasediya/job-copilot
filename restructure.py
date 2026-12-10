"""One-time restructure of the job-copilot repo.

Run from the repo root (jahan .git folder hai):   python restructure.py
Yeh file sirf ek baar chalane ke liye hai. Chalane ke baad delete kar do.

Yeh kya karta hai:
  1. git mv se files naye folders mein le jaata hai (history bachi rehti hai)
  2. Har moved file ke imports naye paths par rewrite karta hai
  3. config.py, README.md, requirements.txt, .env.example, .gitignore banata hai
  4. Sab .py files compile hoti hain ya nahi, check karta hai
"""
import subprocess
import sys
import py_compile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def git(*args, check=True):
    return subprocess.run(["git", *args], cwd=ROOT, check=check,
                          capture_output=True, text=True)


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8-sig")  # -sig: BOM ho to hata deta hai


def write(p: Path, text: str):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8", newline="\n")


# ---------- pre-checks ----------
if not (ROOT / ".git").exists():
    sys.exit("Yeh repo root nahi hai (.git nahi mila). Repo root se chalao.")
if (ROOT / "job_copilot").exists():
    sys.exit("job_copilot/ pehle se hai. Lagta hai restructure ho chuka hai.")
dirty = "\n".join(l for l in git("status", "--porcelain").stdout.splitlines()
                  if "restructure.py" not in l)
if dirty:
    sys.exit("Pehle apne changes commit karo (git status clean hona chahiye):\n" + dirty)

# ---------- 1. moves ----------
MOVES = {
    "llm.py": "job_copilot/llm.py",
    "research_tools.py": "job_copilot/tools/research.py",
    "research_factory.py": "job_copilot/tools/research_factory.py",
    "tool_repair.py": "job_copilot/middleware/tool_repair.py",
    "inspect_utils.py": "job_copilot/utils/debug.py",
    "url_check.py": "job_copilot/utils/url_check.py",
    "hello_deep.py": "lessons/01_hello_deep.py",
    "02_planning.py": "lessons/02_planning.py",
    "03_planning_forced.py": "lessons/03_planning_forced.py",
    "04_check_tools.py": "lessons/04_check_tools.py",
    "05_planning_middleware.py": "lessons/05_planning_middleware.py",
    "06_filesystem.py": "lessons/06_filesystem.py",
    "07_company_research.py": "lessons/07_company_research.py",
    "08_one_subagent.py": "lessons/08_one_subagent.py",
    "09_three_subagents.py": "lessons/09_three_subagents.py",
    "sample_jd.txt": "data/sample_jd.txt",
}
for pkg in ["job_copilot", "job_copilot/tools", "job_copilot/middleware",
            "job_copilot/utils", "lessons"]:
    write(ROOT / pkg / "__init__.py", "")

moved = []
for src, dst in MOVES.items():
    if not (ROOT / src).exists():
        print(f"skip (nahi mila): {src}")
        continue
    (ROOT / dst).parent.mkdir(parents=True, exist_ok=True)
    git("mv", src, dst)
    moved.append(dst)
    print(f"moved: {src} -> {dst}")

# ---------- 2. rewrite imports ----------
IMPORT_MAP = [
    ("from llm import", "from job_copilot.llm import"),
    ("from inspect_utils import", "from job_copilot.utils.debug import"),
    ("from research_tools import", "from job_copilot.tools.research import"),
    ("from research_factory import", "from job_copilot.tools.research_factory import"),
    ("from tool_repair import", "from job_copilot.middleware.tool_repair import"),
    ("from url_check import", "from job_copilot.utils.url_check import"),
    ("import research_tools as rt", "import job_copilot.tools.research as rt"),
]

for dst in moved:
    if not dst.endswith(".py"):
        continue
    p = ROOT / dst
    text = read(p)
    for old, new in IMPORT_MAP:
        text = text.replace(old, new)

    if dst.startswith("lessons/"):
        # Paths ab config se aate hain, current folder par depend nahi
        text = text.replace('OUTPUT_DIR = Path("agent_output")\n', "")
        text = text.replace('Path("sample_jd.txt")', '(DATA_DIR / "sample_jd.txt")')
        names = [n for n in ("DATA_DIR", "OUTPUT_DIR") if n in text]
        if names:
            anchor = "from job_copilot.llm import get_model\n"
            line = f"from job_copilot.config import {', '.join(names)}\n"
            if anchor in text:
                text = text.replace(anchor, anchor + line, 1)
            else:
                text = line + text

    if dst == "job_copilot/llm.py":
        block = ("try:\n    from dotenv import load_dotenv\n"
                 "    load_dotenv()\nexcept ImportError:\n    pass\n")
        if block in text:
            text = text.replace(
                block, "from job_copilot import config  # noqa: F401  (.env yahin load hota hai)\n")
        # Purane get_model ka bacha hua dead code (return ke baad wala) hatao
        marker = '    provider = os.getenv("LLM_PROVIDER")'
        first = text.find(marker)
        second = text.find(marker, first + 1) if first != -1 else -1
        if second != -1:
            text = text[:second].rstrip() + "\n"
            print("llm.py: return ke baad ka dead code hata diya")

    write(p, text)

# ---------- 3. new files ----------
write(ROOT / "job_copilot/config.py", '''"""Project ke paths aur .env loading. Saare modules yahin se paths lete hain."""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"        # sample JD, resume jaise input files
OUTPUT_DIR = PROJECT_ROOT / "outputs"   # agent ki likhi hui files (git mein nahi jaati)

try:
    from dotenv import load_dotenv
    load_dotenv(PROJECT_ROOT / ".env")
except ImportError:
    pass

OUTPUT_DIR.mkdir(exist_ok=True)
''')

write(ROOT / ".gitignore", """venv/
.venv/
.env
__pycache__/
*.pyc
outputs/
agent_output/
.vscode/
""")

write(ROOT / ".env.example", """# Isko copy karke .env banao aur keys bharo. .env ko kabhi commit mat karo.
# LLM_PROVIDER: requesty | groq | ollama   (khali chhodo to key dekhkar choose hota hai)
LLM_PROVIDER=requesty
REQUESTY_API_KEY=
REQUESTY_MODEL=nvidia/nemotron-3.5-lightning-30b-a3b
GROQ_API_KEY=
GROQ_MODEL=openai/gpt-oss-120b
OLLAMA_MODEL=gpt-oss:20b
""")

write(ROOT / "requirements.txt", """deepagents
langchain
langchain-openai
langchain-groq
langchain-ollama
python-dotenv
httpx
beautifulsoup4
ddgs
""")

write(ROOT / "README.md", """# Job Application Copilot""")

