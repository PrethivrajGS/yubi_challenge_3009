import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATABASE = Path(os.environ.get("VOICEGUARD_DB", ROOT / "voiceguard.sqlite3"))
MODEL = ROOT / "models/classifier.joblib"
POLICIES = ROOT / "src/policies/safety_policies.json"
MAX_BATCH = 1000
