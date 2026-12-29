"""Build isolated viewer fixtures without reading anyone's private tree."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import family

if __name__ == "__main__":
    family.HOME = Path(sys.argv[1])
    family.DB = family.HOME / "fixture.sqlite"
    family.VIEW = family.HOME / "viewer"
    for args in [
        ["init", "--name", "Марта"],
        ["add", "Ганна", "--as", "mother", "--to", "P-0001", "--source", "Лист"],
        ["finding", "P-0001", "--title", "Книга", "--reference", "арк. 7", "--text", "Марта", "--reason", "Тезка"],
        ["story", "P-0001", "Спогад про маму", "--sources", "A-0001"],
    ]:
        sys.argv = ["family.py", *args]
        family.run(family.arguments())
        if args[0] == "init":
            family.VIEW.rename(family.HOME / "single")
