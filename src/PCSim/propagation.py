import numpy as np
import scipy.fft as sfft
import warnings
from functools import lru_cache

_FREQ_GRID_CACHE_SIZE = 8
_PROPAGATOR_CACHE_SIZE = 4

@lru_cache(maxsize=_FREQ_GRID_CACHE_SIZE)
def _frequency_grid(shape, pixel_size):
    """Cache the spatial frequencies (1/um) along x and y for a given array shape and pixel size."""
    H, W = int(shape[0]), int(shape[1])
    fx = np.fft.fftshift(np.fft.fftfreq(W, d=float(pixel_size)))
    fy = np.fft.fftshift(np.fft.fftfreq(H, d=float(pixel_size)))
    return fx, fy


@lru_cache(maxsize=_PROPAGATOR_CACHE_SIZE)
def create_propagator(shape, pixel_size, distance, energy):
    """Create a Fresnel propagator, cached per shape/energy/distance."""
    # Fresnel propagator
    # Energy is in keV and distance in cm
    wavelength = 1.23984193 / (1000 * float(energy))  # in um
    DOD = float(distance) * 10**4  # convert into um
    fx, fy = _frequency_grid(shape, pixel_size)
    propagator_x = np.exp(-1j * np.pi * wavelength * DOD * fx**2).astype(np.complex64)
    propagator_y = np.exp(-1j * np.pi * wavelength * DOD * fy**2).astype(np.complex64)
    propagator = propagator_y[:, np.newaxis] * propagator_x[np.newaxis, :]
    return propagator


def clear_propagator_cache():
    """Free the memory held by the propagator/frequency-grid caches.
    Call this between independent simulation runs.
    """
    create_propagator.cache_clear()
    _frequency_grid.cache_clear()


def propagate(Wavefront, pixel_size, distance, energy, padding=0):
    """To avoid artifacts padding is applied"""
    if pixel_size <= 0:
        raise ValueError("pixel_size must be > 0.")
    if energy <= 0:
        raise ValueError("energy must be > 0.")
    if padding < 0:
        raise ValueError("padding must be >= 0.")

    H0, W0 = Wavefront.shape
    pad_pixels = padding

    W = Wavefront
    if pad_pixels > 0:
        Wavefront_padded = padding_wavefront(pad_pixels, W)
    else:
        Wavefront_padded = W

    n = Wavefront_padded.shape
    check_propagation_sampling(min(n), pixel_size, distance, energy)

    # Evaluate distance
    zmax = zmax_fresnel(n[0], pixel_size, energy)
    num_prop = number_propagations(distance, zmax)
    sub_distance = distance / num_prop

    U = np.fft.fftshift(sfft.fft2(Wavefront_padded, workers=-1))
    H = create_propagator(tuple(n), pixel_size, sub_distance, energy)

    for _ in range(num_prop):
        U = H * U

    u = sfft.ifft2(np.fft.ifftshift(U), workers=-1) # Propagated Wavefront
    if pad_pixels > 0:
        u = u[pad_pixels:-pad_pixels, pad_pixels:-pad_pixels]

    return u

def padding_wavefront(pad_pixels, U):
    u = np.pad(U, ((pad_pixels, pad_pixels), (pad_pixels, pad_pixels)), mode='edge')
    return u


def zmax_fresnel(N, pixel_size, energy):
    if pixel_size <= 0:
        raise ValueError("pixel_size must be > 0.")
    if energy <= 0:
        raise ValueError("energy must be > 0.")

    wavelength = 1.23984193/(1000*energy) # in um
    zmax = (N * pixel_size * pixel_size) / wavelength
    return zmax * 10**(-4) # convert into cm

def check_propagation_sampling(n, pixel_size, distance, energy):
    """
    Check that the Fresnel transfer function is well sampled (no aliasing), z <= N px^2 / lambda.

    Args:
        n (int): number of pixels of the (padded) wavefront.
        pixel_size (float): pixel size in um.
        distance (float): propagation distance in cm (divided by M for a conical beam).
        energy (float): energy in keV (use the lowest energy of the spectrum).

    Returns:
        list of str: warning messages (empty if the sampling is fine), also emitted with warnings.warn.
    """
    messages = []
    zmax = zmax_fresnel(n, pixel_size, energy)
    if distance > zmax:
        messages.append(f"WARNING: The propagation distance ({distance:.3g} cm) is larger than N px^2 / lambda = {zmax:.3g} cm at {energy:.3g} keV. "
                        "The Fresnel propagator is aliased and the image can have artifacts. Use more pixels, a larger pixel size or a shorter distance.")
    for message in messages:
        warnings.warn(message)
    return messages


def number_propagations(z, zmax):
    if z <= zmax:
        return 1
    return int(np.ceil(z /zmax))