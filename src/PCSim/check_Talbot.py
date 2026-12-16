import numpy as np
import src.PCSim.propagation as prop
import src.PCSim.Objects as obj
import src.PCSim.utils as utils
from tqdm import tqdm
import matplotlib.pyplot as plt

    
def Talbot_carpet(n, Source, period, DC, Talbot_multiple, steps, grating_type, pixel_size, design_energy, material = 'Si', grating_height=None, progress_cb=None):
    """
    Talbot carpet of a grating: intensity profile versus propagation distance.

    Parameters
    ----------
    n : int
        Number of pixels across the grating.
    Source : Source
        Source providing the spectrum (energies and weights).
    period : float
        Grating period (µm).
    DC : float
        Duty cycle (0-1).
    Talbot_multiple : float
        Maximum distance in units of the Talbot distance ``2 p^2 / lambda``.
    steps : int
        Number of propagation distances.
    grating_type : str
        'custom', 'phase_pi' or 'phase_pi_2'.
    pixel_size : float
        Pixel size (µm).
    design_energy : float
        Design energy (keV) used for the Talbot distance and phase gratings.
    material : str
        Grating material.
    grating_height : float or None
        Line height (µm), required for 'custom' gratings.
    progress_cb : callable or None
        Called with the completed fraction (0-1) after each energy.

    Returns
    -------
    np.ndarray
        (n, steps) Talbot carpet.
    """

    if material is None:
        # It is needed a material for initialization
        material = 'Si'

    energies = Source.energies
    mean_energy = Source.mean_energy
    energies_intensities = Source.intensities
    wavelength = 1.23984193/(1000*design_energy) # in um

    Talbot_distance = 2*period**2/(wavelength) *10**(-4) # cm.

    distances = np.linspace(0, Talbot_multiple*Talbot_distance, steps)
    Talbot_carpet = np.zeros((n, steps))

    # Grating definition
    G = obj.Grating(n, period, DC, pixel_size, material, 0,grating_height, grating_type, design_energy = design_energy)
    
    for ie,energy in enumerate(tqdm(energies,  desc='Energy')):
        i = 0
        for distance in distances:
            profile = profile_after_propagation(n, G, energy, pixel_size, distance, PSF_Source=None)
            Talbot_carpet[:,i] += np.transpose(profile) * energies_intensities[ie]
            i+=1
        if progress_cb is not None:
            progress_cb((ie + 1) / len(energies))

    return Talbot_carpet  
    

def map_Visibility_DC_Energy(n, energies_keV, DC_list, distance_cm, period_um, pixel_size, grating_type='custom', grating_material='Si', design_energy = None,grating_height_um=None,PSF_Source=None):
    energies_array = np.array(energies_keV)
    DC_array = np.array(DC_list)
    V = np.zeros((len(energies_array), len(DC_array)), dtype=float)

    if design_energy is None:
        design_energy = np.mean(energies_array)

    for j, DC in enumerate(tqdm(DC_array, desc='DC list')):

        G = obj.Grating(n, period_um, DC, pixel_size, grating_material, 0,grating_height_um, grating_type, design_energy = design_energy)

        for i, E in enumerate(energies_array):
            profile = profile_after_propagation(
                n, G, E, pixel_size, distance_cm, PSF_Source=PSF_Source)
            V[i, j] = visibility(profile)
    return V, energies_array, DC_array
    

def visibility(profile):
    profile = np.asarray(profile, dtype=np.float64)
    if profile.size == 0:
        return 0.0

    profile = np.nan_to_num(profile, nan=0.0, posinf=0.0, neginf=0.0).ravel()
    max_val = np.max(profile)
    min_val = np.min(profile)
    denom = max_val + min_val

    if np.isclose(denom, 0.0):
        return 0.0

    return float((max_val - min_val) / denom)

def profile_after_propagation(n, G, energy_keV, pixel_size_um, distance_cm, PSF_Source=None):

    trans = G.transmission_function(energy_keV, pixel_size_um)

    u = prop.propagate(trans, pixel_size_um, distance_cm, energy_keV, padding=0)

    I = np.abs(u)**2
    if PSF_Source is not None:
        I = utils.convolve(PSF_Source, I)

    profile = I[n // 2, :].astype(np.float64, copy=False)
    return profile

def plot_visibility_energy_dc(V, energies_keV, DCs, title=None):
    fig, ax = plt.subplots(figsize=(6.5, 5.2), dpi=120)
    im = ax.imshow(V, origin='lower', aspect='auto',extent=[DCs.min(), DCs.max(), energies_keV.min(), energies_keV.max()])
    ax.set_xlabel('Duty cycle (DC)')
    ax.set_ylabel('Energy (keV)')
    if title:
        ax.set_title(title)
    cbar = plt.colorbar(im, ax=ax)
    cbar.set_label('Visibility')
    plt.tight_layout()
    return fig, ax

def stack_visibility(stack):
    """Median over the pixels of the visibility 2|c1|/c0 of a phase-stepping stack (N, Y, X)."""
    stack = np.asarray(stack, dtype=float)
    k = np.arange(stack.shape[0])[:, None, None]
    c0 = np.mean(stack, axis=0)
    c1 = np.mean(stack * np.exp(-2j * np.pi * k / stack.shape[0]), axis=0)
    visibility = 2 * np.abs(c1) / c0
    return float(np.median(visibility[np.isfinite(visibility)]))


def visibility_vs_energy(n, Source, Geometry, G1, G2, TL_CONFIG, Detector, progress_cb=None):
    """
    Visibility of a Talbot-Lau interferometer (reference scan, no object) for each energy of the spectrum.

    Each energy is simulated alone with Experiment_Phase_Stepping (same source blur and gratings as a
    full simulation). The detector integrates the fringes over its pixels, without blur or noise.

    Args:
        n (int): number of pixels of the simulation grid.
        Source (Source): source with the spectrum and focal spot.
        Geometry (Geometry): geometry with DSD = source-G2 distance.
        G1, G2 (Grating): gratings of the interferometer.
        TL_CONFIG (TL_CONFIG): phase stepping (moving grating, number of steps, step length).
        Detector (Detector): detector of the setup. Its pixel size and spectral response are used.
        progress_cb (callable or None): called with the completed fraction (0-1).

    Returns:
        dict: ``energies`` (keV), ``visibility`` (one value per energy), ``weights`` (detected spectrum, sum 1),
        ``mean_visibility`` (sum of weights*visibility) and ``polychromatic_visibility`` (visibility of the full
        spectrum, as in a real scan, lower if the fringes of each energy are shifted).
    """
    import src.PCSim.experiments as exp
    from src.PCSim.source import Source as SourceClass
    from src.PCSim.detector import Detector as DetectorClass

    # Ideal detector with the same pixel and spectral response: only the binning of the fringes
    ideal = DetectorClass("Ideal", Detector.pixel_size_detector, 0.0, None, Source.pixel_size, detector_type=Detector.detector_type,
                          scintillator_material=Detector.scintillator_material, scintillator_thickness=Detector.scintillator_thickness)
    energies = np.asarray(Source.energies, dtype=float)
    weights = ideal.spectral_weights(energies, Source.intensities)

    visibility = np.zeros(len(energies))
    for i, energy in enumerate(energies):
        mono = SourceClass((Source.width, Source.height), "Mono", float(energy), Source.Beam_distribution, Source.pixel_size)
        _, references = exp.Experiment_Phase_Stepping(n, ideal, mono, Geometry, [], G1, G2, TL_CONFIG, padding=0)
        visibility[i] = stack_visibility(references)
        if progress_cb is not None:
            progress_cb((i + 1) / (len(energies) + 1))

    _, references = exp.Experiment_Phase_Stepping(n, ideal, Source, Geometry, [], G1, G2, TL_CONFIG, padding=0)
    polychromatic_visibility = stack_visibility(references)
    if progress_cb is not None:
        progress_cb(1.0)

    return {"energies": energies, "visibility": visibility, "weights": weights, "mean_visibility": float(np.sum(weights * visibility)),
            "polychromatic_visibility": polychromatic_visibility}
