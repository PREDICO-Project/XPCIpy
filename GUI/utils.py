"""Shared helpers for the XPCIpy GUI: resources, run metadata, image saving and session persistence."""

import datetime
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import tifffile

# Settings of the GUI (last session, preferences, TLRec defaults), in the user's home folder.
USER_CONFIG_DIR = Path.home() / ".xpcipy"
LAST_SESSION_FILE = USER_CONFIG_DIR / "last_session.json"
SETTINGS_FILE = USER_CONFIG_DIR / "settings.json"
TLREC_CONFIG_FILE = USER_CONFIG_DIR / "config_TLRec.json"


def load_settings():
    """GUI preferences (dict), ``remember_session`` defaults to True."""
    settings = {"remember_session": True}
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            stored = json.load(f)
        if isinstance(stored, dict):
            settings.update(stored)
    except Exception:
        pass
    return settings


def save_settings(settings):
    """Store the GUI preferences, failures are ignored."""
    try:
        write_json(SETTINGS_FILE, settings)
    except Exception:
        pass


def clear_saved_parameters():
    """
    Delete the stored parameters (last session and TLRec defaults).

    Returns:
        list of str: Names of the files that were deleted.
    """
    removed = []
    for path in (LAST_SESSION_FILE, TLREC_CONFIG_FILE):
        try:
            if path.exists():
                path.unlink()
                removed.append(path.name)
        except OSError:
            pass
    return removed


def open_folder(path):
    """Open a folder in the system file manager (it is created if missing)."""
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    if sys.platform.startswith("win"):
        os.startfile(str(path))
    elif sys.platform == "darwin":
        subprocess.run(["open", str(path)], check=False)
    else:
        subprocess.run(["xdg-open", str(path)], check=False)


def resource_path(relative_path):
    """Absolute path of a bundled resource, valid both from source and from a PyInstaller build."""
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)


def _git_commit():
    """Short git commit of the source tree, or None if unavailable (e.g. frozen build)."""
    try:
        repo_dir = Path(__file__).resolve().parents[1]
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=repo_dir, capture_output=True, text=True, timeout=5)
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=repo_dir, capture_output=True, text=True, timeout=5)
        if out.returncode != 0:
            return None
        return out.stdout.strip() + ("-dirty" if dirty.stdout.strip() else "")
    except Exception:
        return None


def _to_jsonable(value):
    """Convert numpy scalars/arrays and paths so that ``json.dump`` accepts them."""
    if isinstance(value, dict):
        return {str(k): _to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_to_jsonable(v) for v in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, Path):
        return str(value)
    return value


def _looks_like_path(text):
    """True for absolute file paths (POSIX, Windows drive or UNC) and '~' paths."""
    if text.startswith("/") or text.startswith("~"):
        return True  # Linux/macOS absolute path or home folder
    if text.startswith("\\\\"):
        return True  # Windows network path, e.g. \\server\share
    # Windows drive path, e.g. C:\Users or C:/Users
    if len(text) >= 3 and text[0].isalpha() and text[1] == ":" and text[2] in ("\\", "/"):
        return True
    return False


def anonymise(value):
    """
    Remove information that identifies the user or the computer from metadata.

    Absolute paths are reduced to their file name, and any remaining occurrence of the
    home folder (which contains the user name) is replaced by '~'. Results with
    metadata are meant to be shared, so they must not reveal local folder structures.

    Args:
        value (object): Metadata (nested dicts, lists and scalars).

    Returns:
        object: A copy without local paths.
    """
    if isinstance(value, dict):
        return {k: anonymise(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [anonymise(v) for v in value]
    if isinstance(value, Path):
        return value.name
    if isinstance(value, str):
        if _looks_like_path(value.strip()):
            return Path(value.strip().replace("\\", "/")).name
        home = str(Path.home())
        # The home folder may be written with \ or with / (both forms are replaced).
        for variant in [home, home.replace("\\", "/")]:
            value = value.replace(variant, "~")
        return value
    return value


def build_run_metadata(simulation, inputs, derived=None):
    """
    Metadata describing a simulation run, to be stored with its results.

    Args:
        simulation (str): Name of the simulation or reconstruction (e.g. 'Inline', 'Talbot-Lau').
        inputs (dict): All user inputs of the run (as collected from the GUI).
        derived (dict or None): Quantities computed for the run (distances, magnification, pixel sizes, seed...).

    Returns:
        dict: JSON-serialisable metadata with timestamp, software version and git commit. Local paths are removed (see ``anonymise``) because these files are shared with results.
    """
    from GUI import __version__

    return anonymise(_to_jsonable({"simulation": simulation, "timestamp": datetime.datetime.now().isoformat(timespec="seconds"), "xpcipy_version": __version__,
                         "git_commit": _git_commit(), "inputs": inputs, "derived": derived or {}}))


def write_json(path, data):
    """Write ``data`` as indented JSON (numpy types are converted)."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(_to_jsonable(data), f, indent=2)


def save_array(path, data, metadata=None):
    """
    Save an image or stack as TIFF (float32) or NPY, chosen by the file extension.

    A JSON sidecar ``<name>.json`` with ``metadata`` is written next to the file when given.

    Args:
        path (str or Path): Output file, '.npy' saves a NumPy array, anything else a TIFF.
        data (array-like): 2D image or (N, H, W) stack (a list of 2D images is stacked).
        metadata (dict or None): Run metadata to store in the sidecar.

    Returns:
        Path: The path of the saved image.
    """
    path = Path(path)
    array = np.asarray(np.stack(data, axis=0) if isinstance(data, (list, tuple)) else data)
    if path.suffix.lower() == ".npy":
        np.save(path, array)
    else:
        tifffile.imwrite(path, array.astype(np.float32), photometric="minisblack")
    if metadata is not None:
        write_json(path.with_suffix(".json"), dict(metadata, saved_file=path.name, saved_shape=list(array.shape)))
    return path


def load_last_session():
    """Return the stored last-session settings (dict), or an empty dict if missing or invalid."""
    try:
        with open(LAST_SESSION_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_last_session(data):
    """Store the last-session settings, failures are ignored (the GUI must keep working)."""
    try:
        write_json(LAST_SESSION_FILE, data)
    except Exception:
        pass
