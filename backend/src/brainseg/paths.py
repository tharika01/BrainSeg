"""Where data and settings live on this computer. None of it goes in Git."""

import os
from pathlib import Path

ROOT = Path(__file__).parents[3]
DATA = Path(os.environ.get("BRAINSEG_DATA", ROOT / "data"))
ENV_FILE = ROOT / ".env"
