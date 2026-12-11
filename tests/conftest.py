import sys
from pathlib import Path

# Os testes importam builder/ e scripts/ a partir da raiz do repositório.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
