"""Make the repo root importable so tests can use the real package path."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
