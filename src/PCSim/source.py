import numpy as np
import scipy.fft as sfft
from pathlib import Path

class Source():
    
    def __init__(self, FWHM, Spectrum, energy, Beam_distribution, pixel_size, N0=1e5):
        self.width = FWHM[0] # x-FWHM (microns)
        self.height = FWHM[1] # y-FWHM (microns)
        self.Spectrum = Spectrum 
        self.energy = energy
        self.mean_energy, self.energies, self.intensities = self.obtain_energies()
        self.Beam_distribution = Beam_distribution # Plane or Conical
        self.pixel_size = pixel_size
        self.N0 = N0 ## Number of photons per pixel emmited
        # OTF of the last blur: in phase stepping the same blur is applied many times
        self.saved_otf = None
        self.saved_otf_key = None
        self.saved_psf_is_point = False
        

    def import_spectrum(self):
        """Enables to open and read the txt files inside 'Spectra' folder"""
        spectra_dir = Path(__file__).resolve().parents[2] / "Resources" / "Spectra"
        path = spectra_dir / f"{self.Spectrum}.txt"
        data = np.loadtxt(path, dtype=float, comments="#")
        if data.ndim != 2 or data.shape[1] < 2:
            raise ValueError(f"Spectrum file must have at least two columns: energy_keV intensity. Got shape {data.shape}")
        return data 
    
    def obtain_energies(self):
        """Return (mean_energy, energies, normalized_intensities)."""
        if self.Spectrum.lower() == "mono":
            energies = [self.energy]
            intensities = [1.0]
            mean_energy = self.energy
        else:
            spec = self.import_spectrum()
            energies = spec[:, 0]
            intensities = spec[:, 1]

            # Normalize to sum=1
            s = sum(intensities)
            if s <= 0:
                raise ValueError("Spectrum intensities must have a positive sum.")
            intensities = intensities / s
            mean_energy = np.average(energies, weights=intensities)

        return mean_energy, energies, intensities

    def Source_PSF(self, H, W, current_pixel_size=None, Magnification=1.0, pixel_size_y=None):
        """
        Source PSF (Gaussian).

        Returns a delta function (impulse) if PSF is sub-pixel, for robustness.
        pixel_size_y (um) is the pixel size in y when it is not the same as in x (None = the same).
        """
        # Just in case
        if Magnification <= 0:
            psf = np.zeros((H, W), float); psf[H//2, W//2] = 1.0
            return psf

        if current_pixel_size is None:
            current_pixel_size = self.pixel_size
        if pixel_size_y is None:
            pixel_size_y = current_pixel_size

        # Effective FWHM at the plane
        fwhm_x_eff_um = self.width * Magnification
        fwhm_y_eff_um = self.height * Magnification

        denom = 2.0 * np.sqrt(2.0 * np.log(2.0))
        sigma_x_px = (fwhm_x_eff_um / current_pixel_size) / denom
        sigma_y_px = (fwhm_y_eff_um / pixel_size_y) / denom

        # Return delta if PSF is sub-pixel (sigma < 0.5): convolution could be done wrong
        MIN_SIGMA_PX = 0.5
        if sigma_x_px < MIN_SIGMA_PX or sigma_y_px < MIN_SIGMA_PX:
            psf = np.zeros((H, W), float)
            psf[H // 2, W // 2] = 1.0
            return psf

        if sigma_x_px <= 0 or sigma_y_px <= 0:
            psf = np.zeros((H, W), float)
            psf[H // 2, W // 2] = 1.0
            return psf

        yy = np.arange(H) - (H - 1) / 2.0
        xx = np.arange(W) - (W - 1) / 2.0
        X, Y = np.meshgrid(xx, yy, indexing="xy")

        # 2D Gaussian
        psf = np.exp(-0.5 * ((X / sigma_x_px) ** 2 + (Y / sigma_y_px) ** 2))

        ssum = psf.sum()
        if ssum > 0:
            psf /= ssum
        return psf
    
    def PSF_blurr(self, image, current_pixel_size=None, Magnification=1, pixel_size_y=None):
        """
        Blur an image or a stack with the source PSF via FFT convolution.

        Parameters
        ----------
        image : np.ndarray
            2D (H, W) or 3D (Z, H, W).
        current_pixel_size : float or None
            Pixel size (µm) of 'image'. If None, uses self.pixel_size.
        Magnification : float
            Factor applied to the source FWHM (M - 1 for an object with magnification M).
        pixel_size_y : float or None
            Pixel size (µm) in y when it is not the same as in x (None = the same).

        Returns
        -------
        np.ndarray
            Blurred image with the same shape as input.
        """

        if current_pixel_size is None:
            current_pixel_size = self.pixel_size

        if image.ndim == 2:
            H, W = image.shape
            otf = self.source_OTF(H, W, current_pixel_size, Magnification, pixel_size_y)
            if self.saved_psf_is_point:
                return np.array(image, dtype=float) # point source: no blur, no FFT needed
            img_ft = sfft.fft2(image, workers=-1)
            blurred = sfft.ifft2(img_ft * otf, workers=-1).real
            return blurred

        elif image.ndim == 3:
            Z, H, W = image.shape
            otf = self.source_OTF(H, W, current_pixel_size, Magnification, pixel_size_y)
            if self.saved_psf_is_point:
                return np.array(image, dtype=float)
            out = np.empty_like(image, dtype=float)
            for k in range(Z):
                img_ft = sfft.fft2(image[k], workers=-1)
                out[k] = sfft.ifft2(img_ft * otf, workers=-1).real
            return out

        else:
            raise ValueError("image must be 2D or 3D (Z,H,W).")

    def source_OTF(self, H, W, current_pixel_size, Magnification, pixel_size_y=None):
        """Optical Transfer Function of the source blur (the last one is kept, it does not change during a simulation)."""
        key = (H, W, current_pixel_size, Magnification, self.width, self.height, pixel_size_y)
        if self.saved_otf_key != key:
            psf = self.Source_PSF(H, W, current_pixel_size=current_pixel_size, Magnification=Magnification, pixel_size_y=pixel_size_y)
            self.saved_otf = sfft.fft2(np.fft.ifftshift(psf), workers=-1)
            self.saved_otf_key = key
            self.saved_psf_is_point = psf.max() == 1.0 # delta: the blur does not change the image
        return self.saved_otf