import sys
from pathlib import Path
# ensure repo root importable when running pytest from aplus_v2
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
