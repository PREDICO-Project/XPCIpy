import numpy as np
from functools import lru_cache
from pathlib import Path

MATERIALS_DIR = Path(__file__).resolve().parents[2] / "Resources" / "complex_refractive_index"


def list_available_materials(directory):
    directory = MATERIALS_DIR if directory is None else directory
    return [p.stem for p in directory.glob("*.txt")]

def load_material_table(material):
    """
    Load (E_keV, delta, beta) columns for a material.
    """
    directory = MATERIALS_DIR
    material_name = Path(str(material)).stem
    path = directory / f"{material_name}.txt"
    if not path.exists():
        raise FileNotFoundError(
            f"Material table not found: {path}\nAvailable: {', '.join(list_available_materials(directory))}"
        )
    E, delta, beta = load_material_file(str(path))
    # Copies, so a change of the returned arrays does not change the table kept in memory
    return E.copy(), delta.copy(), beta.copy()


@lru_cache(maxsize=128)
def load_material_file(path):
    """Read a material table (kept in memory, call load_material_file.cache_clear() after editing a file)."""
    path = Path(path)
    try:
        data = np.loadtxt(path, dtype=float, comments="#")
    except Exception as e:
        raise ValueError(f"Failed to load material file '{path}': {e}")

    if data.ndim != 2 or data.shape[1] < 3:
        raise ValueError(f"Material file '{path}' must have at least 3 columns: E_keV, delta, beta.")

    E = data[:, 0].astype(float)
    delta = data[:, 1].astype(float)
    beta = data[:, 2].astype(float)
    return E, delta, beta


def interp_loglog(E, E_tab, values, extrapolate):
    """
    Interpolate in log-log space.
    """
    E = np.asarray(E, dtype=float)
    if np.any(values <= 0) or np.any(E_tab <= 0) or np.any(E <= 0):
        return np.interp(E, E_tab, values)

    logEtab = np.log(E_tab)
    logv = np.log(values)
    logE = np.log(E)
    out = np.interp(logE, logEtab, logv)

    if extrapolate and E_tab.size >= 2:
        low = logE < logEtab[0]
        high = logE > logEtab[-1]
        if np.any(low):
            slope = (logv[1] - logv[0]) / (logEtab[1] - logEtab[0])
            out = np.where(low, logv[0] + slope * (logE - logEtab[0]), out)
        if np.any(high):
            slope = (logv[-1] - logv[-2]) / (logEtab[-1] - logEtab[-2])
            out = np.where(high, logv[-1] + slope * (logE - logEtab[-1]), out)

    return np.exp(out)


def make_material(material, energies_keV, out_of_range = "extrapolate"):
    """
    Complex refractive-index decrement ``delta - i*beta`` of a material.
    """

    E_tab, d_tab, b_tab = load_material_table(material) # Info from text files

    E_in = np.asarray(energies_keV, dtype=float)

    E_min, E_max = float(E_tab[0]), float(E_tab[-1])

    if out_of_range == "raise":
        if (E_in < E_min).any() or (E_in > E_max).any():
            raise ValueError(
                f"Energies outside table range [{E_min:.6g}, {E_max:.6g}] keV: {E_in[(E_in<E_min) | (E_in>E_max)]}"
            )
        Eq = E_in
    elif out_of_range == "clip":
        Eq = np.clip(E_in, E_min, E_max)
    elif out_of_range == "extrapolate":
        Eq = E_in
    else:
        raise ValueError("out_of_range must be one of: 'raise', 'clip', 'extrapolate'.")

    extrapolate = out_of_range == "extrapolate"
    delta = interp_loglog(Eq, E_tab, d_tab, extrapolate)
    beta = interp_loglog(Eq, E_tab, b_tab, extrapolate)

    # Apply ideal material, i.e. Pure Phase or Pure Absorption modes
    if material == "Pure_Phase":
        beta = np.zeros_like(beta)
    elif material == "Pure_Absorption":
        delta = np.zeros_like(delta)

    n = delta - 1j * beta

    if E_in.ndim == 0:
        return complex(n)
    return n