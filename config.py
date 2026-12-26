import os
import pathlib

# Path to the GRID data repo, cloned next to this project (never inside it).
DATA_DIR = pathlib.Path(
    os.environ.get("STL_DATA_DIR", pathlib.Path(__file__).resolve().parent.parent / "stl-hackathon-2026-grid-starter")
)
