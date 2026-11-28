import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bot.config import ROOT
from bot.journal import Journal
print(Journal(ROOT / 'runtime').export())
