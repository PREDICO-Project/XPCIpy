import numpy as np
#from skimage.transform import resize, downscale_local_mean
from scipy.ndimage import zoom, gaussian_filter
from scipy.interpolate import interp1d
from scipy.ndimage import convolve
from src.PCSim.material import make_material

# Detector types:
#  "counting": photon counting, each absorbed photon counts 1
#  "integrating": generic energy integrating, double Gaussian PSF or measured MTF
#  "direct": a-Se flat panel of Sengupta et al., Med. Phys. 49, 6856 (2022)
#  "indirect": CsI flat panel of Sengupta et al., Med. Phys. 49, 6856 (2022)
DETECTOR_TYPES = ("counting", "integrating", "direct", "indirect")

class Detector():
    def __init__(self, Image_option, pixel_size_detector, FWHM_detector, noise_type, pixel_size, gaussian_sigma=0.0, N0 = 1e5, QE =1.0, random_seed=None,
                 detector_type="counting", scintillator_material=None, scintillator_thickness=0.0,
                 electronic_noise=5200.0, crosstalk_alpha=0.0, crosstalk_beta=0.0, photodiode_efficiency=1.0):
        self.Image_option = Image_option # "Ideal" or "Realistic"
        self.pixel_size_detector = float(pixel_size) if pixel_size_detector is None else float(pixel_size_detector) # microns, µm
        self.FWHM_detector = FWHM_detector # microns,µm
        self.noise_type = noise_type # "poisson", "gaussian", "poisson+gaussian", or None
        self.pixel_size = pixel_size #microns per pixel of the input grid
        self.gaussian_sigma = gaussian_sigma # Standard deviation for Gaussian noise
        self.N0 = N0 # Number of photons per pixel
        self.QE = QE # Quantum efficiency
        if detector_type not in DETECTOR_TYPES:
            raise ValueError("detector_type must be 'counting', 'integrating', 'direct' or 'indirect'.")
        self.detector_type = detector_type
        self.scintillator_material = scintillator_material # None means all photons are absorbed
        self.scintillator_thickness = scintillator_thickness # microns
        if self.is_flat_panel() and (scintillator_material is None or scintillator_thickness <= 0):
            raise ValueError("The direct (a-Se) and indirect (CsI) detectors need a sensor material and a thickness > 0.")
        self.QE_spectrum = 1.0 # quantum efficiency
        self.spectrum_energies = None # keV, set by spectral_weights()
        self.spectrum_intensities = None # incident spectrum normalized to sum 1

        # Flat panel model of Sengupta et al. (2022), parameters of Table 2
        self.electronic_noise = electronic_noise # electrons RMS per pixel
        self.crosstalk_alpha = crosstalk_alpha # fraction of the signal in each diagonal pixel (direct)
        self.crosstalk_beta = crosstalk_beta # fraction of the signal in each adjacent pixel (direct)
        self.photodiode_efficiency = photodiode_efficiency # optical photons to electrons (indirect)
        if detector_type == "indirect":
            self.conversion_energy = 16.0 # eV per optical photon in CsI (gamma)
        else:
            self.conversion_energy = 50.0 # eV per electron-hole pair in a-Se (W0)
        self.swank_factor = 0.99
        self.lorentz_g0 = 0.17 # FWHM of the optical spread = g0*z + g1 (Eq. 9)
        self.lorentz_g1 = 15.44 # um
        self.collection_b0 = -0.0029 # collected fraction = b0*z + b1, z in um (Eq. 10)
        self.collection_b1 = 0.9164
        self.kernel_radius = 125.0 # um, size of the optical PSF
        self.n_depth_layers = 5 # depths of interaction used for the optical PSF
        self.random_seed = random_seed
        self._rng = np.random.default_rng(random_seed)
        # Custom MTF (set via set_custom_MTF)
        self._custom_mtf_freq = None
        self._custom_mtf_values = None
        # OTF of the last blur: the same one is applied to every image of a phase-stepping scan
        self.saved_otf = None
        self.saved_otf_key = None

    def set_custom_MTF(self, freq, mtf):
        """
        Store a user-measured 1D radial MTF to replace the analytical double-Gaussian PSF.
        
        Parameters
        ----------
        freq : array-like
            Spatial frequencies in lp/mm. Must start at 0 and be monotonically increasing.
        mtf : array-like
            MTF values in [0, 1], same length as freq. MTF(0) should be ~1.

        Raises
        ------
        ValueError
            If arrays are inconsistent, freq[0] != 0, or mtf values are out of range.
        """
        freq = np.asarray(freq, dtype=float)
        mtf = np.asarray(mtf, dtype=float)
        if freq.shape != mtf.shape or freq.ndim != 1:
            raise ValueError("freq and mtf must be 1D arrays of the same length.")
        if freq.size < 2:
            raise ValueError("freq must have at least 2 points.")
        if not np.isclose(freq[0], 0.0):
            raise ValueError("freq must start at 0 (DC component).")
        if np.any(np.diff(freq) <= 0):
            raise ValueError("freq must be monotonically increasing.")
        if np.any(mtf < 0) or np.any(mtf > 1.0 + 1e-6):
            raise ValueError("mtf values must be in [0, 1].")
        self._custom_mtf_freq = freq
        self._custom_mtf_values = np.clip(mtf, 0.0, 1.0)
        self.saved_otf_key = None

    def clear_custom_MTF(self):
        """Remove the custom MTF and revert to the analytical double-Gaussian PSF."""
        self._custom_mtf_freq = None
        self._custom_mtf_values = None
        self.saved_otf_key = None# the PSF changed

    def is_flat_panel(self):
        """True for the direct (a-Se) and indirect (CsI) models of Sengupta et al. (2022)."""
        return self.detector_type in ("direct", "indirect")

    def attenuation_coefficient(self, energies):
        """Linear attenuation coefficient mu = 4 pi beta / lambda of the scintillator, in 1/um."""
        energies = np.asarray(energies, dtype=float)
        beta = -np.imag(make_material(self.scintillator_material, energies))
        wavelength = 1.23984193/(1000*energies) # in um
        return 4*np.pi*beta/wavelength

    def absorption_efficiency(self, energies):
        """
        Fraction of photons absorbed in the scintillator, 1 - exp(-mu t).

        Args:
            energies (np.ndarray): energies in keV.

        Returns:
            np.ndarray: absorbed fraction for each energy (1 if there is no scintillator).
        """
        energies = np.asarray(energies, dtype=float)
        if self.scintillator_material is None or self.scintillator_thickness <= 0:
            return np.ones_like(energies)
        mu = self.attenuation_coefficient(energies)
        return 1 - np.exp(-mu*self.scintillator_thickness)

    def spectral_weights(self, energies, intensities):
        """
        Weight of each energy in the detected image.

        Args:
            energies (np.ndarray): energies in keV.
            intensities (np.ndarray): incident spectrum (number of photons per energy).

        Returns:
            np.ndarray: weights normalized to sum 1, so a flat field is still 1.
        """
        energies = np.asarray(energies, dtype=float)
        intensities = np.asarray(intensities, dtype=float)
        absorbed = intensities*self.absorption_efficiency(energies)
        if np.sum(absorbed) <= 0:
            raise ValueError("The scintillator does not absorb any photon of the spectrum.")
        self.QE_spectrum = float(np.sum(absorbed)/np.sum(intensities))
        
        self.spectrum_energies = energies
        self.spectrum_intensities = intensities/np.sum(intensities)
        self.saved_otf_key = None # the optical PSF depends on the spectrum
        if self.detector_type == "counting":
            weights = absorbed
        else:
            weights = absorbed*energies # signal is proportional to the deposited energy
        return weights/np.sum(weights)

    def check_spectrum(self):
        """Raise an error if spectral_weights() was not called (needed by the flat panel models)."""
        if self.spectrum_energies is None:
            raise ValueError("Call spectral_weights(energies, intensities) before using a direct or indirect detector.")

    def mean_absorbed_energy(self):
        """
        Mean energy of the absorbed photons and its standard deviation.

        Returns:
            tuple: (mean, sigma) in keV.
        """
        self.check_spectrum()
        absorbed = self.spectrum_intensities*self.absorption_efficiency(self.spectrum_energies)
        absorbed = absorbed/np.sum(absorbed)
        mean = np.sum(absorbed*self.spectrum_energies)
        sigma = np.sqrt(np.sum(absorbed*(self.spectrum_energies - mean)**2))
        return float(mean), float(sigma)

    def collection_efficiency(self, z):
        """Fraction of optical photons collected by the photodiode, z = height above the photodiode in um (Eq. 10)."""
        # Eq. 10 of Sengupta et al. 2022: collection = b0*z + b1, clipped to [0, 1]
        return np.clip(self.collection_b0*z + self.collection_b1, 0.0, 1.0)

    def depth_layers(self):
        """
        Depth of interaction in the scintillator for the indirect detector.

        Returns:
            tuple: (z, weights). z: height of the centre of each layer above the photodiode in um.
            weights: fraction of the deposited energy in each layer (sum 1).
        """
        self.check_spectrum()
        thickness = self.scintillator_thickness
        depth = np.linspace(0, thickness, self.n_depth_layers + 1)
        z = thickness - (depth[:-1] + depth[1:])/2
        mu = self.attenuation_coefficient(self.spectrum_energies)
        weights = np.zeros(self.n_depth_layers)
        for i in range(self.n_depth_layers):
            absorbed = self.spectrum_intensities*(np.exp(-mu*depth[i]) - np.exp(-mu*depth[i+1]))
            weights[i] = np.sum(absorbed*self.spectrum_energies)
        return z, weights/np.sum(weights)

    def optical_PSF(self, height, width, current_pixel_size):
        """
        Optical spread of the indirect (CsI) detector, averaged over the depth of interaction.

        For each depth z the spread is a Lorentzian 1/(1 + c1^2 r^2) with c1 = 2/(g0 z + g1),
        normalized and multiplied by the collected fraction (Eqs. 8-12 of Sengupta et al. 2022).
        The layers are weighted with the energy deposited in each one.

        Args:
            height, width (int): size of the PSF in pixels.
            current_pixel_size (float): pixel size in um.

        Returns:
            tuple: (psf, collection). psf: 2D kernel normalized to sum 1, centred at (height//2, width//2).
            collection: mean fraction of optical photons collected by the photodiode.
        """
        z, weights = self.depth_layers()
        y = (np.arange(height) - height//2)*current_pixel_size
        x = (np.arange(width) - width//2)*current_pixel_size
        X, Y = np.meshgrid(x, y)
        r2 = X**2 + Y**2
        inside = r2 <= self.kernel_radius**2

        psf = np.zeros((height, width))
        for i in range(len(z)):
            fwhm = self.lorentz_g0*z[i] + self.lorentz_g1 # Eq. 9
            c1 = 2/fwhm
            lorentz = inside/(1 + c1**2*r2) # Eq. 8
            psf += weights[i]*self.collection_efficiency(z[i])*lorentz/np.sum(lorentz) # Eqs. 11-12
        return psf/np.sum(psf), self.mean_collection()

    def mean_collection(self):
        """Mean fraction of optical photons collected by the indirect detector."""
        z, weights = self.depth_layers()
        return float(np.sum(weights*self.collection_efficiency(z)))

    def crosstalk_kernel(self):
        """3x3 crosstalk kernel between detector pixels of the direct detector (Eq. 6)."""
        a = self.crosstalk_alpha
        b = self.crosstalk_beta
        return np.array([[a, b, a], [b, 1 - 4*(a + b), b], [a, b, a]])

    def set_random_seed(self, random_seed=None):
        """Set or reset the detector RNG seed for reproducible noise."""
        self.random_seed = random_seed
        self._rng = np.random.default_rng(random_seed)

    def PSF(self, height, width, current_pixel_size=None):
        """
        Separable 2-Gaussian PSF. Returns a (height, width) kernel normalized to sum=1.
        For the indirect detector it is the optical PSF of CsI, for the direct one no blur (a delta).

        Parameters
        ----------
        height, width : int
            PSF size (usually the image size for FFT convolution).
        current_pixel_size : float or None
            Pixel size (µm/px) of the image to be blurred. If None, uses self.pixel_size.
        """
        if current_pixel_size is None:
            current_pixel_size = self.pixel_size

        # Flat panel models: optical spread of CsI, no spread in a-Se
        if self.detector_type == "indirect":
            return self.optical_PSF(height, width, current_pixel_size)[0]
        if self.detector_type == "direct":
            psf = np.zeros((height, width), dtype=float)
            psf[height // 2, width // 2] = 1.0
            return psf

        if self._custom_mtf_freq is not None:
            return self._psf_from_custom_mtf(height, width, current_pixel_size)

        # Convert FWHM to sigma 
        fwhm_px = self.FWHM_detector / current_pixel_size
        sigma_base = fwhm_px / (2.0 * np.sqrt(2.0 * np.log(2.0)))
        if sigma_base <= 0:
            psf = np.zeros((height, width), dtype=float)
            psf[height // 2, width // 2] = 1.0
            return psf
        sigma1 = sigma_base
        sigma2 = 3.0 * sigma_base
        w1, w2 = 0.90034, 0.099613

        # Centered coordinates in pixels
        yy = np.arange(height) - (height - 1) / 2.0
        xx = np.arange(width) - (width - 1) / 2.0
        X, Y = np.meshgrid(xx, yy, indexing="xy")

        def g(x, s):
            return np.exp(-0.5 * (x / s) ** 2)

        gx = w1 * g(X, sigma1) + w2 * g(X, sigma2) # Gaussian X-axis
        gy = w1 * g(Y, sigma1) + w2 * g(Y, sigma2) # Gaussian Y-axis
        psf = gx * gy

        psf_sum = psf.sum()
        if psf_sum > 0:
            psf /= psf_sum
        return psf

    def _psf_from_custom_mtf(self, height, width, current_pixel_size):
        """
        Build a 2D PSF kernel from the stored custom 1D radial MTF.

        The MTF is assumed to be radially symmetric. It is interpolated onto a 2D
        frequency grid and the PSF is recovered via IFFT.
        """
        pixel_size_mm = current_pixel_size / 1000.0

        # 2D frequency grid centred at (cy, cx) in lp/mm
        cy, cx = height // 2, width // 2
        fy = (np.arange(height) - cy) / (height * pixel_size_mm)
        fx = (np.arange(width) - cx) / (width * pixel_size_mm)
        FX, FY = np.meshgrid(fx, fy)
        r_2d = np.sqrt(FX ** 2 + FY ** 2)

        interp = interp1d(
            self._custom_mtf_freq,
            self._custom_mtf_values,
            kind="linear",
            bounds_error=False,
            fill_value=(self._custom_mtf_values[0], 0.0),
        )
        mtf_2d = interp(r_2d)

        otf_centred = np.fft.ifftshift(mtf_2d)
        psf = np.fft.ifft2(otf_centred).real
        psf = np.fft.fftshift(psf)

        # Clip numerical negatives and normalise to sum = 1
        psf = np.clip(psf, 0.0, None)
        psf_sum = psf.sum()
        if psf_sum > 0:
            psf /= psf_sum
        return psf

    def PSF_blurr(self, image, current_pixel_size=None):
        """
        Blur an image or a stack with the detector PSF via FFT convolution.

        Parameters
        ----------
        image : np.ndarray
            2D (H, W) or 3D (Z, H, W).
        current_pixel_size : float or None
            Pixel size (µm) of 'image'. If None, uses self.pixel_size.

        Returns
        -------
        np.ndarray
            Blurred image with the same shape as input.
        """

        if current_pixel_size is None:
            current_pixel_size = self.pixel_size

        if image.ndim == 2:
            H, W = image.shape
            otf = self.detector_OTF(H, W, current_pixel_size)
            img_ft = np.fft.fft2(image)
            blurred = np.fft.ifft2(img_ft * otf).real
            return blurred

        elif image.ndim == 3:
            Z, H, W = image.shape
            otf = self.detector_OTF(H, W, current_pixel_size)
            out = np.empty_like(image, dtype=float)
            for k in range(Z):
                img_ft = np.fft.fft2(image[k])
                out[k] = np.fft.ifft2(img_ft * otf).real
            return out

        else:
            raise ValueError("image must be 2D or 3D (Z,H,W).")
          
    def detector_OTF(self, H, W, current_pixel_size):
        """Optical Transfer Function of the detector blur."""
        key = (H, W, current_pixel_size, self.FWHM_detector, self.detector_type)
        if self.saved_otf_key != key:
            psf = self.PSF(H, W, current_pixel_size=current_pixel_size)
            self.saved_otf = np.fft.fft2(np.fft.ifftshift(psf))
            self.saved_otf_key = key
        return self.saved_otf

    def add_noise(self, image):
        """
        Add Gaussian, Poisson, or combined Poisson+Gaussian noise.

        Parameters
        ----------
        image : np.ndarray (2D)
        """
        if self.noise_type is None:
            return image

        noise = self.noise_type.lower()

        valid_modes = ("poisson", "gaussian", "poisson+gaussian", "gaussian+poisson")
        if noise not in valid_modes:
            raise ValueError("Unknown noise_type. Use 'gaussian', 'poisson', 'poisson+gaussian', or None.")

        use_poisson = "poisson" in noise
        use_gaussian = "gaussian" in noise

        out = image

        if use_poisson:
            if self.N0 <= 0:
                raise ValueError("N0 must be greater than 0.")
            if self.QE <= 0:
                raise ValueError("QE must be greater than 0.")
            detected = self.N0 * self.QE * self.QE_spectrum
            counts = out * detected
            counts = self._rng.poisson(np.clip(counts, 0, None))
            out = counts / detected

        # Gaussian noise
        if use_gaussian:
            if self.gaussian_sigma > 0:
                out = out + self._rng.normal(0.0, self.gaussian_sigma, size=out.shape)

        return out

    def downsample_image(self, image, current_pixel_size=None):
        """
        Downsample 'image' to the detector pitch using local mean for integer factors,
        otherwise use linear resize with anti-aliasing.

        Parameters
        ----------
        image : np.ndarray
            2D (H, W) or 3D (Z, H, W).
        current_pixel_size : float or None
            Pixel size (µm/px) of 'image'. If None, uses self.pixel_size.
        """
        if current_pixel_size is None:
            current_pixel_size = self.pixel_size

        if current_pixel_size <= 0:
            raise ValueError("current_pixel_size must be > 0.")

        
        factor = self.pixel_size_detector / float(current_pixel_size)

        if factor <= 0:
            raise ValueError("pixel_size_detector must be > 0.")
        
        if np.isclose(factor, 1.0):
            return image.copy()

        if image.ndim == 3:
            return np.stack(
                [
                    self.downsample_image(image[k], current_pixel_size=current_pixel_size)
                    for k in range(image.shape[0])
                ],
                axis=0,
            )

        if image.ndim != 2:
            raise ValueError("image must be 2D or 3D (Z,H,W).")

        
        int_factor = int(round(factor))
        if np.isclose(factor, int_factor, atol=1e-6):
            #print("downsample local mean")
            H, W = image.shape
            if int_factor > min(H, W):
                new_shape = (max(1, int(round(H / factor))), max(1, int(round(W / factor))))
                return self._resize_linear_reflect(image, new_shape)
            Hc = (H // int_factor) * int_factor
            Wc = (W // int_factor) * int_factor
            cropped = image[:Hc, :Wc]
            #return downscale_local_mean(cropped, (int_factor, int_factor))
            return self._downscale_local_mean_numpy(cropped, int_factor)
        # Slower
        else:
            new_shape = (max(1, int(round(image.shape[0] / factor))), max(1, int(round(image.shape[1] / factor))),)
            #return resize(image, new_shape, order=1, mode="reflect", anti_aliasing=True, preserve_range=True)
            return self._resize_linear_reflect(image, new_shape)

    def applyDetector(self, image, current_pixel_size=None):
        """
        Apply detector
        """
        if current_pixel_size is None:
            current_pixel_size = self.pixel_size

        if self.Image_option == "Ideal":
            out = self.downsample_image(image, current_pixel_size=current_pixel_size) # There was a bug here
            return out

        # Realistic
        if self.is_flat_panel():
            if image.ndim == 3:
                return np.stack([self.apply_flat_panel(image[k], current_pixel_size) for k in range(image.shape[0])], axis=0)
            return self.apply_flat_panel(image, current_pixel_size)

        blurred = self.PSF_blurr(image, current_pixel_size=current_pixel_size)
        down = self.downsample_image(blurred, current_pixel_size=current_pixel_size)
        

        if self.noise_type is None:
            return down
        return self.add_noise(down)


    def noise_options(self):
        """Return (use_poisson, use_gaussian) from noise_type."""
        if self.noise_type is None:
            return False, False
        noise = self.noise_type.lower()
        if noise not in ("poisson", "gaussian", "poisson+gaussian", "gaussian+poisson"):
            raise ValueError("Unknown noise_type. Use 'gaussian', 'poisson', 'poisson+gaussian', or None.")
        return "poisson" in noise, "gaussian" in noise

    def deposited_energy(self, mean_photons):
        """
        Energy deposited by a random number of absorbed photons (like a Monte Carlo simulation).

        Args:
            mean_photons (np.ndarray): mean number of absorbed photons per pixel.

        Returns:
            np.ndarray: deposited energy per pixel in keV.
        """
        mean_energy, sigma_energy = self.mean_absorbed_energy()
        photons = self._rng.poisson(np.clip(mean_photons, 0, None))
        spread = np.sqrt(photons)*sigma_energy*self._rng.standard_normal(photons.shape)
        return photons*mean_energy + spread

    def energy_to_charge(self, energy, add_noise):
        """
        Convert the deposited energy to the pixel value in electrons (Sengupta et al. 2022)::

            Direct (a-Se), Eqs. 2, 4 and 5:
                mu_ehp = E/W0, sigma_ehp = sqrt(E/W0 * sqrt(1/As - 1))
            Indirect (CsI), Eqs. 14-17:
                mu_op = E/gamma, sigma_op = sqrt(E/gamma * sqrt(1/As - 1))
                mu_ehp = eta*mu_op, sigma_ehp = sigma_op + sqrt(mu_ehp)
            Both: sigma_d = sigma_ehp + Ne and PV = mu_ehp + g0*sigma_d, g0 a standard normal number.

        The standard deviations are added (not the variances), as in the paper.

        Args:
            energy (np.ndarray): deposited energy per pixel in keV (collected energy for CsI).
            add_noise (bool): True to add the conversion (Swank) and electronic noise.

        Returns:
            np.ndarray: pixel value in electrons.
        """
        quanta = np.clip(energy, 0, None)*1000/self.conversion_energy # eV / eV per quantum
        if self.detector_type == "indirect":
            charge = self.photodiode_efficiency*quanta
        else:
            charge = quanta
        if not add_noise:
            return charge
        sigma = np.sqrt(quanta*np.sqrt(1/self.swank_factor - 1))
        if self.detector_type == "indirect":
            sigma = sigma + np.sqrt(charge) # (Eq. 15)
        sigma = sigma + self.electronic_noise
        return charge + self._rng.standard_normal(charge.shape)*sigma

    def apply_flat_panel(self, image, current_pixel_size):
        """
        Direct (a-Se) or indirect (CsI) flat panel detector of Sengupta et al., Med. Phys. 49, 6856 (2022).

        Steps: absorbed photons (Poisson) -> optical spread of CsI -> pixel binning -> crosstalk of a-Se
        -> conversion to electrons with Swank and electronic noise. noise_type selects the noise:
        'poisson' = quantum noise, 'gaussian' = conversion and electronic noise, both, or None.
        N0 is the number of incident photons per detector pixel in the flat field.

        Args:
            image (np.ndarray): 2D intensity normalized to the flat field (= 1).
            current_pixel_size (float): pixel size of image in um.

        Returns:
            np.ndarray: image at the detector pixel size, divided by the mean flat field signal (flat field = 1).
        """
        use_poisson, use_gaussian = self.noise_options()
        mean_energy = self.mean_absorbed_energy()[0]
        photons = self.N0*self.QE*self.QE_spectrum # absorbed photons per detector pixel in the flat field
        if photons <= 0:
            raise ValueError("N0 and QE must be greater than 0.")

        if self.detector_type == "indirect":
            # Quantum noise before the optical spread, so the noise is also blurred
            if use_poisson:
                area = (current_pixel_size/self.pixel_size_detector)**2 # area of one pixel of image, in detector pixels
                energy = self.deposited_energy(image*photons*area)/area
            else:
                energy = image*photons*mean_energy
            collection = self.mean_collection()
            energy = self.PSF_blurr(energy, current_pixel_size=current_pixel_size)*collection
            energy = self.downsample_image(energy, current_pixel_size=current_pixel_size)
        else:
            collection = 1.0
            down = self.downsample_image(image, current_pixel_size=current_pixel_size)
            if use_poisson:
                energy = self.deposited_energy(down*photons)
            else:
                energy = down*photons*mean_energy
            if self.crosstalk_alpha != 0 or self.crosstalk_beta != 0:
                energy = convolve(energy, self.crosstalk_kernel(), mode="reflect") # Eq. 7

        signal = self.energy_to_charge(energy, use_gaussian)
        flat_signal = self.energy_to_charge(np.array(photons*mean_energy*collection), False)
        return signal/flat_signal

    def _resize_linear_reflect(self, image, new_shape):
        new_h, new_w = new_shape
        scale_h = new_h / image.shape[0]
        scale_w = new_w / image.shape[1]
        out = image.astype(float)

        # Anti-aliasing approximation
        if scale_h < 1 or scale_w < 1:
            sigma_h = max(0, (1/scale_h - 1) * 0.5)
            sigma_w = max(0, (1/scale_w - 1) * 0.5)
            out = gaussian_filter(out, sigma=(sigma_h, sigma_w), mode="reflect")

        zoom_factors = (scale_h, scale_w)
        return zoom(out, zoom_factors, order=1, mode="reflect")
    
    def compute_MTF(self, pixel_size=None, n_pts=512):
        """
        Compute the radially averaged Modulation Transfer Function (MTF) from the detector PSF.
        For the direct detector it includes the pixel crosstalk. The pixel aperture is not included.

        Parameters
        ----------
        pixel_size : float or None
            Pixel size in µm/px. If None, uses self.pixel_size.
        n_pts : int
            Grid size used to evaluate the PSF/MTF.

        Returns
        -------
        freq : np.ndarray
            Spatial frequencies in lp/mm.
        mtf : np.ndarray
            1D radially-averaged MTF, normalized so that MTF(0) = 1.
        """
        if pixel_size is None:
            pixel_size = self.pixel_size
        if pixel_size <= 0:
            raise ValueError("pixel_size must be > 0.")

        psf = self.PSF(n_pts, n_pts, current_pixel_size=pixel_size)

        otf = np.fft.fft2(np.fft.ifftshift(psf))
        mtf_2d = np.abs(np.fft.fftshift(otf))

        dc = mtf_2d[n_pts // 2, n_pts // 2]
        if dc > 0:
            mtf_2d /= dc

        pixel_size_mm = pixel_size / 1000.0
        df = 1.0 / (n_pts * pixel_size_mm)

        cy, cx = n_pts // 2, n_pts // 2
        y_idx, x_idx = np.mgrid[0:n_pts, 0:n_pts]
        r_px = np.sqrt((x_idx - cx) ** 2 + (y_idx - cy) ** 2)

        if self.detector_type == "direct":
            # Transfer function of the 3x3 crosstalk kernel, with the detector pixel pitch
            fx = (x_idx - cx) * df * self.pixel_size_detector / 1000.0 # cycles per detector pixel
            fy = (y_idx - cy) * df * self.pixel_size_detector / 1000.0
            cos_x = np.cos(2 * np.pi * fx)
            cos_y = np.cos(2 * np.pi * fy)
            a = self.crosstalk_alpha
            b = self.crosstalk_beta
            mtf_2d = mtf_2d * np.abs(1 - 4 * (a + b) + 2 * b * (cos_x + cos_y) + 4 * a * cos_x * cos_y)

        r_max = n_pts // 2
        r_bins = np.arange(0, r_max + 1)
        mtf_1d = np.zeros(len(r_bins))
        for i, r in enumerate(r_bins):
            mask = (r_px >= r - 0.5) & (r_px < r + 0.5)
            if mask.any():
                mtf_1d[i] = mtf_2d[mask].mean()

        freq = r_bins * df  # lp/mm
        return freq, mtf_1d

    def compute_NPS(self, n_images=50, image_shape=(256, 256), pixel_size=None):
        """
        1D radially averaged Noise Power Spectrum (NPS) from simulated flat-field noisy images.
        For the direct and indirect detectors the full flat panel model is used, at the detector pixel size.

        Parameters
        ----------
        n_images : int
        image_shape : tuple of int
            (H, W) of each flat-field image
        pixel_size : float or None
            Pixel size in micrometers/px. If None, uses self.pixel_size.

        Returns
        -------
        freq : np.ndarray
            Spatial frequencies in lp/mm.
        nps : np.ndarray
            1D radially-averaged NPS in mm^2  (noise variance per spatial-frequency
            bin, normalised by detector pixel area and number of pixels).

        Raises
        ------
        ValueError
            If noise_type is None (NPS is zero for a noiseless detector).
        """
        if self.noise_type is None:
            raise ValueError(
                "noise_type is None, NPS is identically zero for a noiseless detector."
            )
        if n_images < 1:
            raise ValueError("n_images must be >= 1.")
        if pixel_size is None:
            pixel_size = self.pixel_size
        if self.is_flat_panel():
            pixel_size = self.pixel_size_detector # the flat field is simulated at the detector pixel size
        if pixel_size <= 0:
            raise ValueError("pixel_size must be > 0.")

        H, W = image_shape
        pixel_size_mm = pixel_size / 1000.0
        flat = np.ones((H, W), dtype=float)

        nps_sum = np.zeros((H, W), dtype=float)
        for _ in range(n_images):
            if self.is_flat_panel():
                noisy = self.apply_flat_panel(flat, pixel_size)
            else:
                noisy = self.add_noise(flat.copy())
            detrended = noisy - noisy.mean()
            nps_sum += np.abs(np.fft.fftshift(np.fft.fft2(detrended))) ** 2

        nps_2d = (pixel_size_mm ** 2 / (H * W)) * (nps_sum / n_images)

        cy, cx = H // 2, W // 2
        y_idx, x_idx = np.mgrid[0:H, 0:W]
        df_h = 1.0 / (H * pixel_size_mm)
        df_w = 1.0 / (W * pixel_size_mm)
        fy = (y_idx - cy) * df_h
        fx = (x_idx - cx) * df_w
        r = np.sqrt(fx ** 2 + fy ** 2)

        df = min(df_h, df_w)
        r_max = min(cy * df_h, cx * df_w)
        r_bins = np.arange(0, r_max, df)

        nps_1d = np.zeros(len(r_bins))
        for i, r_center in enumerate(r_bins):
            mask = (r >= r_center - df / 2) & (r < r_center + df / 2)
            if mask.any():
                nps_1d[i] = nps_2d[mask].mean()

        return r_bins, nps_1d

    def _downscale_local_mean_numpy(self, image, int_factor):
        """
        Similar to skimage.transform.downscale_local_mean
        """
        H, W = image.shape
        Hc = (H // int_factor) * int_factor
        Wc = (W // int_factor) * int_factor
        cropped = image[:Hc, :Wc]
       
        return cropped.reshape(Hc // int_factor, int_factor, Wc // int_factor, int_factor).mean(axis=(1, 3))

