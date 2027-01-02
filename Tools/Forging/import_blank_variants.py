"""Historical command name. Build a checked private candidate; never publish into the game."""
import importlib.util
from pathlib import Path

def main():
    root = Path(__file__).resolve().parents[2]
    program = root / "Tools/AssetHygiene/SourceConsolidation/ForgingCloseout/RECIPES/catalog.py"
    spec = importlib.util.spec_from_file_location("fg_recipe_catalog", program)
    catalog = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(catalog)
    catalog.main("variants")


if __name__ == "__main__":
    main()
