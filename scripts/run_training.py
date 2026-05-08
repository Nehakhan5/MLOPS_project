from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import json
from app.ml.train import train_isolation_forest

if __name__ == "__main__":
    result = train_isolation_forest()
    print(json.dumps(result, indent=2))
