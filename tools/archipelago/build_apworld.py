"""Packages apworld/sf3_third_strike into dist/sf3_third_strike.apworld."""

import pathlib
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "apworld" / "sf3_third_strike"
OUT = ROOT / "dist" / "sf3_third_strike.apworld"


def main() -> None:
    OUT.parent.mkdir(exist_ok=True)

    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(SRC.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
                z.write(path, pathlib.Path("sf3_third_strike") / path.relative_to(SRC))

    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
