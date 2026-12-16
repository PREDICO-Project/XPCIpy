Detector Model and Noise
========================

XPCIpy includes a simplified but physically motivated detector model designed
for exploratory studies, method development, and educational purposes.
The detector response can be applied either during the simulation or
afterwards as a post-processing step, without rerunning the physical simulation.

This section describes the implemented detector effects, their interpretation,
and their limitations.

Overview
--------

The detector model in XPCIpy accounts for the following effects:

- Finite detector spatial resolution via a Point Spread Function (PSF)
- Detector pixel size and spatial resampling
- Additive Gaussian noise
- Poisson noise based on a fixed photon number ``N0``
- Direct (a-Se) and indirect (CsI) flat panels with conversion, Swank and
  electronic noise, optical spread and crosstalk, following Sengupta et al. (2022)

These effects can be modified interactively after the simulation has finished.
In polychromatic simulations the detector also sets the weight of each energy
(spectral response, see below), this part is applied during the simulation.

Spectral Response
-----------------

The intensity on the detector is the incoherent sum of the intensities at each
energy :math:`E` of the spectrum :math:`S(E)`, with a weight that depends on
what the detector records:

- **Photon counting** (default): every absorbed photon counts the same,
  :math:`w(E) \propto S(E)\,\eta(E)`.
- **Energy integrating**: the signal is the deposited energy,
  :math:`w(E) \propto E\,S(E)\,\eta(E)`. The a-Se and CsI flat panels below are
  also energy integrating.

The absorbed fraction :math:`\eta(E)` is given by the scintillator (or sensor)
material and thickness :math:`t`:

.. math::

   \eta(E) = 1 - e^{-\mu(E)\,t}, \qquad \mu(E) = \frac{4\pi\beta(E)}{\lambda},

with :math:`\beta` from the material tables in ``Resources/``. Without
scintillator :math:`\eta = 1`. The weights are normalized to sum 1, so a flat
field is still 1. In the GUI these are the *Detector type*, *Scintillator material*
and *Scintillator thickness (µm)* fields of the Detector section. In Python:

.. code-block:: python

   from src.PCSim.detector import Detector

   detector = Detector("Realistic", 10.0, 20.0, "poisson", 1.0,
                       detector_type="integrating", scintillator_material="aSe", scintillator_thickness=200.0)

Flat Panel Detectors (a-Se and CsI)
-----------------------------------

Two detector types follow the models of direct and indirect flat panels of

   A. Sengupta, A. Badal, A. Makeev and A. Badano, "Computational models of
   direct and indirect X-ray breast imaging detectors for in silico trials",
   *Medical Physics* **49**, 6856-6870 (2022). https://doi.org/10.1002/mp.15935

- **Direct conversion (a-Se)** (``detector_type="direct"``): the absorbed energy
  makes electron-hole pairs in amorphous selenium. There is no charge spread
  between pixels, except an optional crosstalk.
- **Indirect conversion (CsI)** (``detector_type="indirect"``): the absorbed
  energy makes optical photons in a CsI scintillator. They spread before they
  reach the photodiode, and the spread depends on the depth of interaction.

The paper uses Monte Carlo up to the first interaction of each photon in the
detector. XPCIpy has the mean intensity of a wave simulation, so the same model
is written in analytic form. The steps are the following, with the equation
numbers of the paper.

1. **Absorbed photons.** The number of absorbed photons per detector pixel in
   the flat field is :math:`N_0 \cdot QE \cdot \bar\eta`. The noise in the number
   of photons :math:`K` is Poisson, and the deposited energy is
   :math:`E = K\bar E + \sqrt{K}\,\sigma_E\,g`, with :math:`\bar E` and
   :math:`\sigma_E` the mean and standard deviation of the absorbed spectrum and
   :math:`g` a standard normal number. In Monte Carlo this comes from each photon.
2. **Optical spread (CsI).** At a height :math:`z` above the photodiode the
   light spreads as a Lorentzian (Eqs. 8-9):

   .. math::

      L_z(r) = \frac{1}{1 + c_1^2 r^2}, \qquad c_1 = \frac{2}{g_0 z + g_1},

   and only the fraction :math:`\zeta(z) = b_0 z + b_1` is collected (Eq. 10).
   The point spread function :math:`O_z = \zeta\,L_z/\sum L_z` (Eqs. 11-12) is cut at
   :math:`k_o = 125` µm. The scintillator is divided in 5 layers (as the depths
   25-225 µm of the paper) and the layers are weighted with the energy absorbed
   in each one, :math:`S(E)\,E\,[e^{-\mu d_1} - e^{-\mu d_2}]`. The quantum noise is
   added before the spread, so the noise is also blurred.
3. **Pixel binning** to the detector pixel size.
4. **Crosstalk (a-Se).** A 3x3 kernel (Eq. 6) shares the signal of a pixel with
   the adjacent (:math:`\beta`) and diagonal (:math:`\alpha`) pixels, the pixel
   keeps :math:`1 - 4(\alpha + \beta)`. The paper uses :math:`\alpha = 0.02`,
   :math:`\beta = 0.04` for the 70 µm a-Se panel and no crosstalk for the 85 µm one.
5. **Conversion and electronic noise.** For a-Se (Eqs. 2, 4, 5):

   .. math::

      \mu_{ehp} = \frac{E}{W_0}, \qquad
      \sigma_{ehp} = \sqrt{\frac{E}{W_0}\sqrt{\frac{1}{A_s} - 1}},

   and for CsI (Eqs. 14-17):

   .. math::

      \mu_{op} = \frac{E}{\gamma}, \quad
      \sigma_{op} = \sqrt{\frac{E}{\gamma}\sqrt{\frac{1}{A_s} - 1}}, \quad
      \mu_{ehp} = \eta\,\mu_{op}, \quad
      \sigma_{ehp} = \sigma_{op} + \sqrt{\mu_{ehp}}.

   Both add the electronic noise and give the pixel value
   :math:`PV = \mu_{ehp} + g_0(\sigma_{ehp} + N_e)`. As in the paper, the standard
   deviations are added, not the variances.
6. **Normalization.** :math:`PV` is divided by the mean flat field signal, so a
   flat field is 1 as for the other detector types.

.. list-table:: Parameters (Table 2 of the paper)
   :header-rows: 1

   * - Parameter
     - Value
     - Attribute
   * - :math:`W_0`, energy per electron-hole pair in a-Se
     - 50 eV
     - ``conversion_energy``
   * - :math:`\gamma`, energy per optical photon in CsI
     - 16 eV
     - ``conversion_energy``
   * - :math:`A_s`, Swank factor
     - 0.99
     - ``swank_factor``
   * - :math:`N_e`, electronic noise
     - 5200 e⁻ RMS
     - ``electronic_noise``
   * - :math:`g_0`, :math:`g_1`, FWHM of the optical spread
     - 0.17, 15.44 µm
     - ``lorentz_g0``, ``lorentz_g1``
   * - :math:`b_0`, :math:`b_1`, collected fraction
     - -0.0029 /µm, 0.9164
     - ``collection_b0``, ``collection_b1``
   * - :math:`k_o`, size of the optical PSF
     - 125 µm
     - ``kernel_radius``
   * - :math:`\eta`, photodiode efficiency (not given in the paper)
     - 1.0
     - ``photodiode_efficiency``

The paper uses 200 µm of a-Se and 250 µm of CsI. The material tables are
``aSe`` and ``CsI`` (photoelectric absorption, as in the paper Compton scattering
is not included). The noise type selects which noise is added: ``"poisson"`` the
quantum noise, ``"gaussian"`` the conversion and electronic noise, and
``"poisson+gaussian"`` the full model. The FWHM, the measured MTF and
``gaussian_sigma`` are not used by these two types.

.. code-block:: python

   import numpy as np
   from src.PCSim.detector import Detector

   detector = Detector("Realistic", 85.0, 0.0, "poisson+gaussian", 5.0, N0=5000,
                       detector_type="direct", scintillator_material="aSe", scintillator_thickness=200.0,
                       crosstalk_alpha=0.0, crosstalk_beta=0.0, electronic_noise=5200.0)
   detector.spectral_weights(energies, intensities)  # done by the experiments
   image = detector.applyDetector(intensity, current_pixel_size=5.0)
   freq, mtf = detector.compute_MTF(pixel_size=5.0)   # without the pixel aperture
   freq, nps = detector.compute_NPS(n_images=20)

Notes on the implementation:

- Eq. 10 of the paper is written as :math:`\zeta = 0.01(b_0 z + b_1)`, but with the
  given :math:`b_0, b_1` this is below 1 %, while Fig. 2b shows 27-85 %. XPCIpy
  uses :math:`\zeta = b_0 z + b_1` as a fraction, with :math:`z` from the photodiode.
- The optical spread is averaged over the spectrum and applied to the image
  already summed over the energies. The fringes of each energy are different, so
  this is an approximation for polychromatic phase contrast.
- The number of photons follows the same spatial pattern as the energy image.

See :doc:`validation` for the MTF and noise power spectrum of both models.

Photon Number Scaling (N0)
--------------------------

XPCIpy introduces a global photon number parameter ``N0`` to control noise
statistics in a consistent manner.

When Poisson noise is enabled, the output image is a noisy estimate of the
normalized intensity. The number of detected photons per pixel in the flat field
is :math:`N_0 \cdot QE \cdot \bar\eta`, where :math:`\bar\eta` is the fraction
of the spectrum absorbed by the scintillator (1 without scintillator). In the
detector post-processing panel, ``N0`` is directly the number of detected photons.

This approach allows realistic control of noise levels while preserving
comparability between simulations.

Detector Spatial Resolution (PSF)
---------------------------------

The detector spatial resolution is modeled using a separable two-Gaussian
Point Spread Function (PSF):

- A narrow Gaussian core
- A broader Gaussian tail with lower weight

The Full Width at Half Maximum (FWHM) parameter defines the detector resolution
and is converted internally to Gaussian standard deviations.

The PSF is applied via FFT-based convolution for computational efficiency.
The kernel is normalized to ensure energy conservation.

Detector Pixel Size and Resampling
----------------------------------

The detector pixel size defines the spatial sampling of the recorded image.

If the detector pixel size differs from the simulation grid pixel size:

- The image is downsampled accordingly
- Integer ratios are handled via local averaging
- Non-integer ratios use linear interpolation with anti-aliasing

This ensures consistent behavior for both idealized and realistic detector
configurations.

Noise Models
------------

Gaussian Noise
~~~~~~~~~~~~~~

Gaussian noise is implemented as additive noise with zero mean and configurable
standard deviation ``sigma``:

- Useful for modeling electronic readout noise
- Independent of the signal level
- Applied after detector blurring and resampling

This model is simple and does not represent photon statistics.

Poisson Noise
~~~~~~~~~~~~~

Poisson noise is implemented based on the photon number ``N0``.

This produces signal-dependent noise, where low-intensity regions exhibit
higher relative noise.

Important considerations:

- Very low ``N0`` values can lead to images dominated by noise
- Increasing ``N0`` improves the signal-to-noise ratio
- The same ``N0`` value always produces statistically different realizations

Detector Post-Processing (No Rerun)
-----------------------------------

After a simulation has completed, detector effects can be modified without
rerunning the physical simulation.

The following parameters can be changed interactively:

- Detector pixel size
- Detector resolution (FWHM)
- Noise model and parameters

Both object and reference images (in Talbot-Lau simulations) are updated
consistently.

This feature is particularly useful for:

- Sensitivity studies
- Detector optimization
- Algorithm robustness testing

Limitations and Intended Use
----------------------------

The detector model in XPCIpy is intentionally simplified.

For the photon counting and generic integrating types the energy-dependent
response is limited to the absorption in the scintillator (and the energy weight
of an integrating detector), light spread, Swank noise and crosstalk are only in
the a-Se and CsI models. Not included in any model:

- K-fluorescence escape and reabsorption (Se 11.2 keV, Cs and I about 30 keV)
- Fixed pattern noise (pixel gain variations), lag and ghosting
- Fill factor of the photodiodes, electronic offsets or saturation effects

The model is not intended to replace detailed detector Monte Carlo simulations,
but rather to provide a flexible and transparent framework for method
development and qualitative studies.

For publication-grade detector modeling, results should be interpreted with
these limitations in mind.

