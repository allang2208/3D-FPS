"""Apply the current game costs to the three machine-gun folio entries."""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from folio_costs import update

if __name__ == '__main__':
    update(sys.argv[1], 'MachineGuns')
