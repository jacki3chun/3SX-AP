"""Packages 3SX-AP for testers: dist/3sx-ap-windows.zip with the game build, the apworld, the setup guide and the
full source (3SX is AGPL: whoever gets the build must be able to get its source).

Build first (MSYS2 MinGW64 shell, in the repository root):
    cmake --build build --parallel && cmake --install build --prefix build/application
and the apworld:
    python tools/archipelago/build_apworld.py
"""

import pathlib
import subprocess
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
BIN = ROOT / "build" / "application" / "bin"
APWORLD = ROOT / "dist" / "sf3_third_strike.apworld"
DOCS = ROOT / "apworld" / "sf3_third_strike" / "docs"
GUIDES = {"SETUP.md": DOCS / "setup_en.md", "SETUP_es.md": DOCS / "setup_es.md"}
OUT = ROOT / "dist" / "3sx-ap-windows.zip"
TOP = pathlib.Path("3sx-ap")

NOTE = """3SX-AP: Street Fighter III 3rd Strike for Archipelago
====================================================

game/                      the 3SX build with Archipelago support (run game/3sx.exe)
sf3_third_strike.apworld   the Archipelago world and client: double-click it to install
SETUP.md                   how to set it up and play
SETUP_es.md                guia de instalacion en espanol
source/                    the source of this build (3SX and the apworld)

You need your own PS2 copy of Street Fighter III: 3rd Strike or Street Fighter Anniversary Collection.

3SX is licensed under the GNU AGPL v3 (see game/licenses and source/LICENSE). This build is modified to support
Archipelago; its complete source is in source/. Based on 3SX commit {commit}.
"""

# Source folders and files that aren't build output or downloaded dependencies
SKIP_PARTS = {"build", "third_party", ".git", "__pycache__", ".cache"}


def git(*args: str) -> str:
    try:
        return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def source_files() -> list[pathlib.Path]:
    """Files tracked by git plus new ones git doesn't ignore: 3SX, the apworld and the tools."""
    listed = git("ls-files", "--cached", "--others", "--exclude-standard")
    files = [ROOT / line for line in listed.splitlines() if line]
    return [f for f in files if f.is_file() and not (set(f.relative_to(ROOT).parts) & SKIP_PARTS)]


def main() -> None:
    if not (BIN / "3sx.exe").exists():
        raise SystemExit(f"No game build found at {BIN}")

    if not APWORLD.exists():
        raise SystemExit(f"No apworld at {APWORLD}: run tools/archipelago/build_apworld.py first")

    OUT.parent.mkdir(exist_ok=True)
    commit = git("rev-parse", "--short", "HEAD") or "unknown"
    sources = source_files()

    tmp = OUT.with_suffix(".tmp")

    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(BIN.rglob("*")):
            if path.is_file():
                z.write(path, TOP / "game" / path.relative_to(BIN))

        z.write(APWORLD, TOP / APWORLD.name)
        for name, guide in GUIDES.items():
            z.write(guide, TOP / name)

        for path in sorted(sources):
            z.write(path, TOP / "source" / path.relative_to(ROOT))

        z.writestr(str(TOP / "README.txt"), NOTE.format(commit=commit))

    try:
        tmp.replace(OUT)
    except PermissionError:
        raise SystemExit(f"{OUT.name} is open in another program. Close it and run this again (new zip kept as {tmp.name}).")

    print(f"Wrote {OUT} ({len(sources)} source files)")


if __name__ == "__main__":
    main()
