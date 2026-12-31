"""Where data lives on this computer. None of it goes in Git."""

import os
from pathlib import Path

DATA = Path(os.environ.get("BRAINSEG_DATA", Path(__file__).parents[3] / "data"))
