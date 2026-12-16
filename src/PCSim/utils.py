import numpy as np
import scipy.ndimage as ndimage 
import os
import warnings

def obtain_eta(G1Phase):
    if G1Phase == 'pi':
        eta = 2
    if G1Phase == 'pi_2':
        eta = 1
    return eta

def Calculate_Talbot_distance(period, energy):
    # Energy in keV
    wavelength = 1.23984193/(energy*1000)
    Talbot_distance = period**2/(wavelength)*10**-4 # in cm
    return Talbot_distance
    
def Calculate_fractional_Talbot_distance(period, energy, eta):
    # Energy in keV
    wavelength = 1.23984193/(energy*1000)
    Fractional_Talbot_distance = period**2/(2*wavelength*eta**2)*10**-4 #in cm
    return Fractional_Talbot_distance

def noisy(noise_typ,image):
    if noise_typ == "gauss":
      #print(image.shape)
      row,col= image.shape
      mean = 0
      var = 0.001
      sigma = var**0.5
      gauss = np.random.normal(mean,sigma,(row,col))
      gauss = gauss.reshape(row,col)
      noisy = image + gauss
      return noisy

def convert_pixels_to_length(pixels,pixel_size):
    return pixels/pixel_size

def refractive_index_eta(energy, thickness, eta):
    # It returns the parameters of the index of refraction simulating a pi/2 phase
    wavelength = 1.23984193/(1000*energy) # in um
    if eta == 0:
      delta = -1j*1E-6
    else:
      delta = eta* wavelength/(4*thickness)
    return delta
def make_gaussian(shape, pixel_size, FWHM):
    """
    Centred 2D Gaussian normalized to sum 1.

    Args:
        shape (tuple): (rows, columns) of the image.
        pixel_size (float): pixel size in um.
        FWHM (float): full width at half maximum in um.

    Returns:
        np.ndarray: Gaussian with the peak at pixel (rows//2, columns//2).
    """
    sigma = FWHM/(2*np.sqrt(2*np.log(2))) # In um 
    x = (np.arange(shape[1]) - shape[1]//2)*pixel_size
    y = (np.arange(shape[0]) - shape[0]//2)*pixel_size
    X, Y = np.meshgrid(x, y)
    gaussian = np.exp(-X**2/(2*sigma**2))*np.exp(-Y**2/(2*sigma**2))
    return gaussian/np.sum(gaussian)


def gaussian_blurr(image, pixel_size, resolution):
    """Blur an image with a Gaussian of FWHM = resolution (um). Borders are periodic (FFT)."""
    if resolution <= 0:
        return np.array(image, dtype=float)
    gaussian = make_gaussian(image.shape, pixel_size, resolution)
    gaussianF = np.fft.fft2(np.fft.ifftshift(gaussian)) # peak moved to pixel (0, 0)
    imageF = np.fft.fft2(image)
    return np.real(np.fft.ifft2(gaussianF*imageF))


def scipy_gaussian_blur(image, pixel_size, resolution):
    # The resolution in um
    FWHM = resolution/pixel_size
    sigmax = FWHM/(2*np.sqrt(2*np.log(2)))
    image_detector = ndimage.gaussian_filter(image, sigma=sigmax, order=0)
    return image_detector

def thickness_eta(energy, delta, eta):
    # Return the thickness (um) of the object in order to obtain a similar phase shift as pi (eta=2) or pi/2 (eta=1)
    wavelength = 1.23984193/(1000*energy) # in um
    if eta == 1:
        thickness = wavelength/(2*delta)
    elif eta == 2:
        thickness = wavelength/(4*delta)
    return thickness

def thickness_pi_2(energy, delta):
    # It returns the thickness (um) of the object in order to obtain a similar phase shift as pi/2 
    wavelength = 1.23984193/(1000*energy) # in um
    thickness = wavelength/(4*delta)
    return thickness

def thickness_pi(energy, delta):
    wavelength = 1.23984193/(1000*energy) # in um
    thickness = wavelength/(2*delta)
    return thickness

def pi_2(energy, thickness):
    # It returns the parameters of the index of refraction simulating a pi/2 phase
    wavelength = 1.23984193/(1000*energy) # in um
    delta = wavelength/(4*thickness)
    return delta
    
def pi(energy, thickness):
    # It returns the parameters of the index of refraction simulating a pi phase
    wavelength = 1.23984193/(1000*energy) # in um
    delta = wavelength/(2*thickness)
    return delta

def import_material(material):
    # Permits to open and read the txt files inside 'materials_data' folder
    material = material+'.txt'
    file =os.path.join(os.path.dirname(__file__), "materials_data", material)
    return np.loadtxt(file)

def closest_to(list, value):
    # It returns the position of the closest value in a list to the reference value
    list = np.asarray(list)
    position = (np.abs(list-value)).argmin()
    return position

def interpolate(x,x0,x1,y0,y1):
    # Linear interpolation to obtain delta and beta values from the txt file
    y = y0+(y1-y0)*(x-x0)/(x1-x0)
    return y

def read_file(filename):
    filename = filename+'.txt'
    file = os.path.join(os.path.dirname(__file__), "input", filename)
    #file = pd.read_csv(file, sep="\t", header=None)
    file_lines ={}
    with open(file, 'r') as f:
        lines = f.readlines()
    count = 0
    for line in lines:
        line = line.strip('\n')
        file_lines[count] = line
        count +=1
    f.close()
    return file_lines

def convolve(psf, image):
    I = np.fft.fft2(np.fft.ifftshift(image))  
    PSF = np.fft.fft2(np.fft.ifftshift(psf))
    image_conv = np.fft.fftshift(np.fft.ifft2(I*PSF)).real  
    return image_conv

def is_multiple(value, period, rtol=1e-3):
    """Return True if ``value`` is an integer multiple of ``period``."""
    ratio = value / period
    return abs(ratio - round(ratio)) <= rtol


def check_grating_sampling(period_px):
    """
    Check that a grating period is sampled with enough pixels.

    Gratings have sub-pixel edges, so the period does not need to be a whole number of pixels,
    but with too few pixels per period the fringes are worse.

    Args:
        period_px (float): grating period in pixels.

    Returns:
        list of str: warning messages, empty if the sampling is fine (also emitted with warnings.warn).
    """
    messages = []
    if period_px < 4:
        messages.append(f"WARNING: The grating period is sampled with only {period_px:.2f} px, at least 4-6 px per period are recommended.")
    for message in messages:
        warnings.warn(message)
    return messages


def check_phase_stepping(n_steps, period_px, step_size_px):
    """
    Check a phase-stepping scan against the reconstruction convention.

    The retrieval algorithms (PCSim.Retrieval and TLRec) assume phase steps 2*pi*k/N,
    that is N * step = period (or an integer multiple of it).

    Args:
        n_steps (int): number of phase steps N (at least 2).
        period_px (float): period of the stepped pattern (G2 period) in pixels.
        step_size_px (float): displacement per step in pixels.

    Returns:
        list of str: warning messages, empty if the scan is fine (also emitted with warnings.warn).
    """
    if n_steps < 2:
        raise ValueError("n_steps must be at least 2 for phase stepping.")
    if period_px <= 0 or step_size_px <= 0:
        raise ValueError("period_px and step_size_px must be > 0.")

    messages = []
    total_shift = n_steps * step_size_px

    if is_multiple(step_size_px, period_px):
        messages.append(f"WARNING: Each step ({step_size_px:.2f} px) is a whole grating period ({period_px:.2f} px), consecutive images will repeat.")
    elif total_shift < period_px * (1 - 1e-3):
        messages.append(f"WARNING: {n_steps} steps of {step_size_px:.2f} px ({total_shift:.2f} px in total) do not cover a full grating period ({period_px:.2f} px). "
                        f"The reconstruction assumes N x step = period, use a step of {period_px / n_steps:.2f} px.")
    elif not is_multiple(total_shift, period_px):
        messages.append(f"WARNING: N x step ({total_shift:.2f} px) is not an integer multiple of the grating period ({period_px:.2f} px). "
                        f"The reconstruction assumes N x step = period, errors can appear.")

    for message in messages:
        warnings.warn(message)
    return messages


class SimulationCancelled(Exception):
    """Raised to stop a running simulation."""


def roi_mean_std(image, roi):
    """Mean and standard deviation of ``image[roi]``."""
    values = np.asarray(image, dtype=float)[roi]
    if values.size == 0:
        raise ValueError("ROI is empty.")
    return float(values.mean()), float(values.std())


def cnr(image, roi_signal, roi_background):
    """
    Contrast-to-noise ratio ``|mean_signal - mean_background| / std_background``.

    Args:
        image (np.ndarray): 2D image.
        roi_signal, roi_background (tuple of slice): Regions of interest, e.g. ``(slice(10, 20), slice(30, 40))``.

    Returns:
        float: CNR, ``np.inf`` if the background has zero standard deviation.
    """
    mean_s, _ = roi_mean_std(image, roi_signal)
    mean_b, std_b = roi_mean_std(image, roi_background)
    if std_b == 0:
        return np.inf
    return abs(mean_s - mean_b) / std_b


def snr(image, roi_signal, roi_noise):
    """
    Signal-to-noise ratio ``mean_signal / std_noise``.

    Args:
        image (np.ndarray): 2D image.
        roi_signal, roi_noise (tuple of slice): Region used for the mean signal and region used for the noise.

    Returns:
        float: SNR, ``np.inf`` if the noise region has zero standard deviation.
    """
    mean_s, _ = roi_mean_std(image, roi_signal)
    _, std_n = roi_mean_std(image, roi_noise)
    if std_n == 0:
        return np.inf
    return mean_s / std_n


def roi_from_corners(shape, corner_a, corner_b):
    """
    Rectangular region of interest between two (x, y) corners, clipped to the image.

    Args:
        shape (tuple of int): Image shape (rows, columns).
        corner_a, corner_b (tuple of float): Opposite corners in pixel coordinates (x = column, y = row), in any order.

    Returns:
        tuple of slice: ``(rows, columns)`` slices covering every pixel touched by the rectangle (at least one pixel).
    """
    (xa, ya), (xb, yb) = corner_a, corner_b
    rows, cols = shape[:2]
    # Pixel that contains each corner (pixel centres at integer coordinates), inside the image
    first_row = int(np.clip(np.floor(min(ya, yb) + 0.5), 0, rows - 1))
    last_row = int(np.clip(np.floor(max(ya, yb) + 0.5), 0, rows - 1))
    first_col = int(np.clip(np.floor(min(xa, xb) + 0.5), 0, cols - 1))
    last_col = int(np.clip(np.floor(max(xa, xb) + 0.5), 0, cols - 1))
    return slice(first_row, last_row + 1), slice(first_col, last_col + 1)


def roi_statistics(image, roi):
    """
    Basic statistics of a region of interest.

    Args:
        image (np.ndarray): 2D image.
        roi (tuple of slice): Region of interest, e.g. ``(slice(10, 20), slice(30, 40))``.

    Returns:
        dict: ``mean``, ``std``, ``min``, ``max`` and number of pixels ``n``.
    """
    values = np.asarray(image, dtype=float)[roi]
    if values.size == 0:
        raise ValueError("ROI is empty.")
    return {"mean": float(values.mean()), "std": float(values.std()), "min": float(values.min()), "max": float(values.max()),
            "n": int(values.size)}


def line_profile(image, start, end, num=None, order=1, width=1):
    """
    Intensity profile of an image along a straight line.

    Args:
        image (np.ndarray): 2D image.
        start, end (tuple of float): End points (x, y) in pixel coordinates (x = column, y = row).
        num (int or None): Number of samples, by default one per pixel of line length (at least 2).
        order (int): Spline interpolation order (1 = bilinear, 0 = nearest pixel).
        width (int): Line width in pixels. With width > 1 the profile is the mean of ``width`` parallel lines,
            one pixel apart and centred on the line (less noise, no blur along the profile).

    Returns:
        distance (np.ndarray): Distance of each sample from ``start``, in pixels.
        values (np.ndarray): Interpolated image values along the line (averaged across its width).
    """
    (x0, y0), (x1, y1) = start, end
    length = float(np.hypot(x1 - x0, y1 - y0))
    if num is None:
        # One sample per pixel of length.
        num = int(np.ceil(length - 1e-6)) + 1
        num = max(num, 2)
    num = int(num)
    if num < 2:
        raise ValueError("num must be at least 2.")
    width = int(width)
    if width < 1:
        raise ValueError("width must be at least 1.")

    image = np.asarray(image, dtype=float)
    t = np.linspace(0.0, 1.0, num)
    rows = y0 + t * (y1 - y0)
    cols = x0 + t * (x1 - x0)

    if length > 0:
        normal_row = (x1 - x0) / length
        normal_col = -(y1 - y0) / length
    else:
        normal_row = 0.0
        normal_col = 0.0

    values = np.zeros(num)
    for i in range(width):
        offset = i - (width - 1) / 2.0
        coordinates = np.vstack([rows + offset * normal_row, cols + offset * normal_col])
        values += ndimage.map_coordinates(image, coordinates, order=order, mode="nearest")
    values = values / width
    return t * length, values
