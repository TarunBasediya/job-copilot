"""Project ke paths aur .env loading. Saare modules yahin se paths lete hain."""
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
