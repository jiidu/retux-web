#!/usr/bin/env python3
"""Build the browser version of ReTux into web/dist/.

Usage: python3 web/build.py
Needs Python 3.9+, pip and network access. Downloads are cached in web/.cache/.
"""
import json
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

# Shown on the page. Increase it whenever the published version changes.
WEB_VERSION = "0.3.0"

PYODIDE_VERSION = "0.27.7"
PYODIDE_URL = ("https://github.com/pyodide/pyodide/releases/download/"
               f"{PYODIDE_VERSION}/pyodide-{PYODIDE_VERSION}.tar.bz2")
PYODIDE_PACKAGES = ("pygame-ce",)
# The lock file is written last, so its presence means a complete extraction.
LOCK_FILE = "pyodide-lock.json"
PYODIDE_FILES = re.compile(
    r"pyodide/(pyodide\.js|pyodide\.asm\.(js|wasm)|python_stdlib\.zip|"
    r"pyodide-lock\.json|pygame_ce-[^/]*\.whl)$")

# The versions the browser version has been tested with. SGE's optional uniseg
# is left out: it wraps lines in every language but freezes the game for a
# moment, and without it SGE wraps at spaces, which is enough for English.
PYTHON_LIBRARIES = [
    "sge==2.0.2",
    "xsge_gui==2.0",
    "xsge_lighting==1.0.3",
    "xsge_path==1.0.3",
    "xsge_physics==0.13.3",
    "xsge_tiled==2.0",
]

WEB_DIR = Path(__file__).resolve().parent
ROOT_DIR = WEB_DIR.parent
DATA_DIR = ROOT_DIR / "data"
CACHE_DIR = WEB_DIR / ".cache"
DIST_DIR = WEB_DIR / "dist"

# The browser version's own Python code.
WEB_MODULES = ("web_main.py", "fast_graphics.py")

# Not needed in the browser: only English is supported for now.
SKIPPED_DATA = ("fonts/", "locale/", "sounds/sources/")
SKIPPED_SUFFIX = ".sfxr"

# The name ends in a quote in both forms: "cave.ogg" and "play_music cave.ogg".
MUSIC_REFERENCE = re.compile(r'([\w-]+\.ogg)"')

# Name in dist/ -> file in the extracted Pyodide. Python archives are shipped
# as .bin, and loader.js maps the original names to these.
PYODIDE_DIST_FILES = {
    "pyodide.js": "pyodide.js",
    "pyodide.asm.js": "pyodide.asm.js",
    "pyodide.asm.wasm": "pyodide.asm.wasm",
    "stdlib.bin": "python_stdlib.zip",
    "pygame.bin": "pygame_ce-*.whl",
}
# The page is decorated with the game's own graphics (paths under data/images/).
PAGE_IMAGES = [
    "misc/icon.png",
    "misc/logo.png",
    "backgrounds/arctis1-bottom.png",
    "backgrounds/arctis1-middle.png",
    "backgrounds/arctis2-middle.png",
    "backgrounds/arctis3.png",
    "objects/tux/tux_arms_stand.png",
    "objects/tux/tux_body_stand.png",
]
# The files loader.js downloads with fetch, which the progress bar counts.
FETCHED_FILES = ["pyodide.asm.wasm", "game.bin", "stdlib.bin", "pygame.bin",
                 LOCK_FILE]


def download_pyodide():
    """Return the path of the Pyodide release archive."""
    archive_path = CACHE_DIR / f"pyodide-{PYODIDE_VERSION}.tar.bz2"
    if not archive_path.exists():
        print("Downloading Pyodide (about 390 MB, first time only)...")
        partial_path = archive_path.with_suffix(".part")
        urllib.request.urlretrieve(PYODIDE_URL, partial_path)
        partial_path.rename(archive_path)
    return archive_path


def prepare_pyodide():
    """Extract the needed Pyodide files and return their directory."""
    pyodide_dir = CACHE_DIR / f"pyodide-{PYODIDE_VERSION}"
    if (pyodide_dir / LOCK_FILE).exists():
        return pyodide_dir

    pyodide_dir.mkdir(parents=True, exist_ok=True)
    contents = {}
    with tarfile.open(download_pyodide()) as archive:
        for member in archive:
            if member.isfile() and PYODIDE_FILES.match(member.name):
                file_name = Path(member.name).name
                contents[file_name] = archive.extractfile(member).read()

    lock_content = contents.pop(LOCK_FILE)
    for file_name, content in contents.items():
        (pyodide_dir / file_name).write_bytes(content)
    (pyodide_dir / LOCK_FILE).write_bytes(lock_content)
    return pyodide_dir


def prepare_libraries():
    """Install the game's Python libraries and return their directory."""
    libraries_dir = CACHE_DIR / "libraries"
    # Listing the versions makes a version change trigger a new installation.
    marker = CACHE_DIR / "libraries.txt"
    wanted = "\n".join(PYTHON_LIBRARIES)
    if marker.exists() and marker.read_text() == wanted:
        return libraries_dir

    shutil.rmtree(libraries_dir, ignore_errors=True)
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-deps",
                    "--target", str(libraries_dir), *PYTHON_LIBRARIES],
                   check=True)
    marker.write_text(wanted)
    return libraries_dir


def used_music():
    """Return the names of the music files that the game can play."""
    sources = [ROOT_DIR / "retux.py", *DATA_DIR.rglob("*.json")]
    tracks = set()
    for source in sources:
        tracks.update(MUSIC_REFERENCE.findall(source.read_text("utf-8")))
    # The game looks for an optional intro of a track by this name.
    intros = {track.replace(".ogg", "-start.ogg") for track in tracks}
    return tracks | intros


def game_data_files():
    """Yield (path, name relative to data/) of the data files to include."""
    included_music = used_music()
    for path in sorted(DATA_DIR.rglob("*")):
        name = path.relative_to(DATA_DIR).as_posix()
        if not path.is_file() or path.suffix == SKIPPED_SUFFIX:
            continue
        if name.startswith(SKIPPED_DATA):
            continue
        if name.startswith("music/") and path.name not in included_music:
            continue
        yield path, name


def library_files(libraries_dir):
    """Yield (path, name relative to the directory) of the library files."""
    for path in sorted(libraries_dir.rglob("*")):
        name = path.relative_to(libraries_dir).as_posix()
        if not path.is_file() or name.startswith("bin/"):
            continue
        if "__pycache__" in name or "/docs/" in name:
            continue
        yield path, name


def pack_game(libraries_dir):
    """Pack the game, its data and its libraries into dist/game.bin."""
    with zipfile.ZipFile(DIST_DIR / "game.bin", "w", zipfile.ZIP_DEFLATED,
                         compresslevel=9) as archive:
        archive.write(ROOT_DIR / "retux.py", "game/retux.py")
        archive.write(ROOT_DIR / "COPYING", "game/COPYING")
        for module in WEB_MODULES:
            archive.write(WEB_DIR / module, f"game/{module}")
        for path, name in game_data_files():
            archive.write(path, f"game/data/{name}")
        for path, name in library_files(libraries_dir):
            archive.write(path, f"game/{name}")


def copy_pyodide(pyodide_dir):
    for dist_name, pattern in PYODIDE_DIST_FILES.items():
        shutil.copy(next(pyodide_dir.glob(pattern)), DIST_DIR / dist_name)

    lock = json.loads((pyodide_dir / LOCK_FILE).read_text("utf-8"))
    lock["packages"] = {name: lock["packages"][name]
                        for name in PYODIDE_PACKAGES}
    (DIST_DIR / LOCK_FILE).write_text(json.dumps(lock), "utf-8")


def write_page():
    """Copy the page to dist/ and return the size of the download in bytes."""
    shutil.copy(WEB_DIR / "style.css", DIST_DIR)
    shutil.copy(WEB_DIR / "loader.js", DIST_DIR)
    shutil.copy(ROOT_DIR / "COPYING", DIST_DIR / "COPYING.txt")

    images_dir = DIST_DIR / "images"
    images_dir.mkdir()
    for image in PAGE_IMAGES:
        shutil.copy(DATA_DIR / "images" / image, images_dir)

    total_bytes = sum((DIST_DIR / name).stat().st_size
                      for name in FETCHED_FILES)
    template = (WEB_DIR / "index.html").read_text("utf-8")
    page = (template.replace("__TOTAL__", str(total_bytes))
            .replace("__VERSION__", WEB_VERSION))
    (DIST_DIR / "index.html").write_text(page, "utf-8")
    return total_bytes


def main():
    pyodide_dir = prepare_pyodide()
    libraries_dir = prepare_libraries()

    shutil.rmtree(DIST_DIR, ignore_errors=True)
    DIST_DIR.mkdir()
    pack_game(libraries_dir)
    copy_pyodide(pyodide_dir)
    total_bytes = write_page()

    print(f"Done: {DIST_DIR} ({total_bytes / 1e6:.0f} MB to load)")
    print("Try it: python3 -m http.server 8000 -d web/dist")


if __name__ == "__main__":
    main()
