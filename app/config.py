import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
CONFIG_PATH = DATA_DIR / "config.json"
RULES_PATH = DATA_DIR / "rules.json"

def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

def load_rules():
    with open(RULES_PATH, "r", encoding="utf-8") as f:
        return json.load(f)