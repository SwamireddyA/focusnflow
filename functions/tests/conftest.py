import sys
from pathlib import Path

# allow `pytest functions/tests` from the repo root as well as `pytest tests` inside functions/
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
