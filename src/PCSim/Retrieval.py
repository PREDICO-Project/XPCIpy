import numpy as np


def cosfunc(t, A, w, p, c):  
  return A * np.cos(w*t + p) + c

def Getting_Phase(Diff_Phase, thickness_sample,G1Period,G2period,zs,z01, wavelength, pixel_size, m,Grating_Phase):
  (y,x) = Diff_Phase.shape
  Phase = np.zeros((y,x))
  if Grating_Phase == 'pi':
    M= 2*G2period/G1Period
    z12 = m*G1Period**2/(8*wavelength)*M
  if Grating_Phase == 'pi_2':
    M= G2period/G1Period
    z12 = m*G1Period**2/(2*wavelength)*M

  if zs<0:
    f = 1+zs/z01
  else: 
    f = 1-zs/z12
  #display_image(thickness_sample)
  
  
  #dx = np.zeros_like(thickness_sample)
  # Cumulative integration along x.
  Phase = numerical_integration(Diff_Phase, pixel_size)
  Phase = Phase*G2period/(wavelength*z12*f )
  
  Delta = Getting_delta(Phase,thickness_sample, wavelength)
  return Phase, Delta

def Getting_delta(Phase, thickness, wavelength):
  """
  Refractive-index decrement delta from a phase map and the sample thickness.

  Parameters
  ----------
  Phase : np.ndarray
      Phase map (rad).
  thickness : np.ndarray
      Thickness map (µm).
  wavelength : float
      Wavelength (µm).

  Returns
  -------
  np.ndarray
      delta map, 0 where the thickness is 0.
  """
  thickness = np.asarray(thickness, dtype=float)
  with np.errstate(divide='ignore', invalid='ignore'):
    delta = wavelength*np.asarray(Phase, dtype=float)/(2*np.pi*thickness)
  return np.where(thickness == 0.0, 0.0, delta)

def Getting_beta(Attenuation, thickness, wavelength):
  """
  Absorption index beta from an attenuation map and the sample thickness.

  Uses ``T = exp(-4*pi*beta*L/lambda)``, i.e. ``Attenuation = -ln(T)``.

  Parameters
  ----------
  Attenuation : np.ndarray
      Attenuation map ``-ln(T)``.
  thickness : np.ndarray
      Thickness map (µm).
  wavelength : float
      Wavelength (µm).

  Returns
  -------
  np.ndarray
      beta map, 0 where the thickness is 0.
  """
  thickness = np.asarray(thickness, dtype=float)
  with np.errstate(divide='ignore', invalid='ignore'):
    beta = wavelength*np.asarray(Attenuation, dtype=float)/(4*np.pi*thickness)
  return np.where(thickness == 0.0, 0.0, beta)


def DPC_Retrieval(images, images_reference):
  #wavelength = 1.23984193/(1000*energy) # in um
  pixel_size = 1

  o, p, v =FFT_Algorithm(images)
  o_r, p_r, v_r = FFT_Algorithm(images_reference)

  DPC = p-p_r
  DPC = check_limits_DPC(DPC)
 
  DF = v/v_r
  At = -np.log(o/o_r)
  Transmission = o/o_r
  #Phase = Get_Phase(DPC, G2Period,DG1O,DSO, wavelength, pixel_size,DOD)

  return DPC, Transmission, DF


def FFT_Algorithm(images):
  """
  First-harmonic analysis of a phase-stepping stack (phase steps ``2*pi*k/N``).

  Parameters
  ----------
  images : np.ndarray
      (N, H, W) phase-stepping stack.

  Returns
  -------
  offset : np.ndarray
      (H, W) mean intensity.
  p : np.ndarray
      (H, W) phase of the first harmonic (rad).
  visibility : np.ndarray
      (H, W) ``|c1| / c0``.
  """
  (z,y,x) = images.shape
  steps = np.arange(0,images.shape[0],1)*2*np.pi/images.shape[0]
  Matrix = np.ones((z,2), dtype=complex)
  Matrix[:,1] = np.exp(1j*steps)
  A = np.linalg.pinv(Matrix)
  # Least-squares solution for all pixels at once.
  coefficients = A @ np.asarray(images, dtype=float).reshape(z, -1)
  c0 = coefficients[0].real.reshape(y, x)
  c1 = coefficients[1].reshape(y, x)

  offset = c0
  p = np.arctan2(c1.imag,c1.real)
  visibility = np.sqrt(c1.imag**2+c1.real**2)/c0
  return offset, p, visibility


def check_limits_DPC(DPC):
  """
  Function to secure that the Phase Gradient value is in the range [-pi,pi]

  Args:
      PG (numpy array): Phase Gradient Image

  Returns:
      numpy array: Phase Gradient Image
  """
  DPC = DPC.copy()
  DPC[DPC > np.pi] -= 2 * np.pi
  DPC[DPC < -np.pi] += 2 * np.pi
  return DPC


def Get_Phase(Diff_Phase, G2period,zs,z01, wavelength, pixel_size,distance):
  """
  Function to calculate the Phase using the Phase Gradient Image and experimental information.

  Args:
      Diff_Phase (numpy array): Phase Gradient Image
      G2period (float): Period of G2 grating (microns)
      zs (float): Distance between the sample and G1 (cm)
      z01 (float): Distance between G0 and G1 (cm)
      wavelength (float): Wavelength of design (microns)
      pixel_size (float): pixel size (microns)
      distance (float): Distance between G1 and G2 (cm)

  Returns:
      numpy array: Phase Image
  """
  
  z12 = distance*10**4 # In um
  zsample =zs*10**4 #In um
  z01um = z01*10**4
  if zs<0:
    f = 1+zsample/z01um
  else: 
    f = 1-zsample/z12
  Phase = numerical_integration(Diff_Phase, pixel_size)
  Phase = Phase*G2period/(wavelength*z12*f ) 
  return Phase


def numerical_integration(image, dx):
    """
    Function to obtain the Phase from the Phase Gradient image. It uses the numerical integration.

    Args:
        image (numpy array): Phase Gradient Image
        dx (float): Pixel Size (microns)

    Returns:
        numpy array: Integrated Phase.
    """
    # Analytical integration along x-direction.
    return np.cumsum(image * dx, axis=1)


def calculate_sine_parameters(spectrum):
# It calculates the sine parameters using the fourier spectra
  peaks = np.argmax(np.abs(spectrum[1:]))+1
  a = 2*spectrum[peaks].real
  b = 2*spectrum[peaks].imag

  if (a>=0) and (b>=0): 
    phase = np.arctan(b/a)
  if (a<0) and (b>0): 
    phase =np.arctan(b/a)-np.pi 
  if (a<=0) and (b<=0):
    phase =np.arctan(b/a)+np.pi  
  if (a>0) and (b<0):
    phase =np.arctan(b/a) 
  module=np.sqrt(np.power(a,2)+np.power(b,2))
  return phase, module

def calculate_visibility(amplitude,offset):
  """
  Function to calculate the visibility given the amplitude and the offset

  Args:
      amplitude (numpy array): Array with the amplitude value at each pixel
      offset (numpy array): Array with the offset value at each pixel

  Returns:
      numpy array: Array with the visibility value at each pixel
  """
  return amplitude/offset 


def paganin_phase_retrieval(I, I_flat, pixel_size_um, distance_cm, energy_keV, delta, beta, magnification=1.0):
  """
  Single-material phase retrieval for propagation-based imaging (Paganin / TIE-Hom).

  Assumes a homogeneous object of known ``delta/beta`` and solves::

      t = -(1/mu) ln( F^-1[ F(I/I_flat) / (1 + 4 pi^2 z_eff (delta/mu) |f|^2) ] ),

  with ``mu = 4 pi beta / lambda``. For a cone beam the effective propagation distance is
  ``z_eff = z / M`` and the image is sampled at the object plane with ``pixel / M``
  (Fresnel scaling theorem).

  Args:
      I (np.ndarray): (H, W) intensity image with the object.
      I_flat (np.ndarray): (H, W) flat-field image (same shape as ``I``).
      pixel_size_um (float): Pixel size of the images at the detector plane (µm).
      distance_cm (float): Object-to-detector distance (cm).
      energy_keV (float): Photon energy (keV).
      delta, beta (float): Refractive-index decrement and absorption index of the object material.
      magnification (float): Geometric magnification ``M`` of the object at the detector (1 for a plane wave).

  Returns:
      phi (np.ndarray): (H, W) phase shift ``k * delta * t`` (rad).
      t (np.ndarray): (H, W) projected thickness (µm).

  Raises:
      ValueError: If the images have different shapes or a physical parameter is not positive.
  """
  import scipy.fft as sfft

  I = np.asarray(I, dtype=float)
  I_flat = np.asarray(I_flat, dtype=float)
  if I.shape != I_flat.shape or I.ndim != 2:
    raise ValueError(f"I and I_flat must be 2D arrays with the same shape, got {I.shape} and {I_flat.shape}.")
  if beta <= 0:
    raise ValueError("beta must be > 0 for Paganin retrieval (the filter divides by mu).")
  if delta < 0:
    raise ValueError("delta must be >= 0.")
  if pixel_size_um <= 0 or energy_keV <= 0 or magnification <= 0 or distance_cm < 0:
    raise ValueError("pixel_size_um, energy_keV and magnification must be > 0 and distance_cm >= 0.")

  wavelength = 1.23984193 / (1000.0 * energy_keV)  # µm
  k = 2.0 * np.pi / wavelength
  mu = 4.0 * np.pi * beta / wavelength  # 1/µm
  z_eff = distance_cm * 1e4 / magnification  # µm
  px_object = pixel_size_um / magnification  # µm

  with np.errstate(divide='ignore', invalid='ignore'):
    ratio = np.where(I_flat > 0, I / I_flat, 1.0)

  H, W = I.shape
  fy2 = np.fft.fftfreq(H, d=px_object) ** 2
  fx2 = np.fft.fftfreq(W, d=px_object) ** 2
  denominator = 1.0 + 4.0 * np.pi**2 * z_eff * (delta / mu) * (fy2[:, None] + fx2[None, :])

  filtered = sfft.ifft2(sfft.fft2(ratio, workers=-1) / denominator, workers=-1).real
  filtered = np.clip(filtered, np.finfo(float).tiny, None)
  t = -np.log(filtered) / mu
  phi = k * delta * t
  return phi, t
