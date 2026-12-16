Validation
==========

The notebook ``Notebooks/Validation.ipynb`` compares two simulations with their
analytic solution. Both use a monochromatic plane wave, no source blur and an
ideal detector, so only the propagation and the reconstruction are tested.
A third part compares the a-Se and CsI detector models with the published ones,
and a fourth part the dark field of objects with small-angle scattering with its
model. The physical models are described in :doc:`physics`.

Fresnel Diffraction of a Straight Edge
--------------------------------------

A screen with complex transmission :math:`T` covers :math:`x < 0` (20 µm of Al
at 20 keV, partially transparent), the region :math:`x > 0` is free. With the
propagator :math:`e^{-i\pi\lambda z f^2}` used in PCSim, the field at a distance
:math:`z` is

.. math::

   u(x) = T + (1 - T)\,\frac{1-i}{2}\left[\left(C(w) + \tfrac{1}{2}\right)
          + i\left(S(w) + \tfrac{1}{2}\right)\right],
   \qquad w = x\sqrt{\frac{2}{\lambda z}},

with :math:`C` and :math:`S` the Fresnel integrals, and :math:`I = |u|^2`.
The comparison is limited to :math:`|x| < \lambda z/(4\,\Delta x)`: farther from
the edge the local fringe period :math:`\lambda z/x` is smaller than two pixels and
can not be sampled.

.. figure:: _static/images/validation_edge.png
   :width: 80%
   :align: center

   Straight edge at 20 keV and z = 50 cm, pixel 0.5 µm: simulation (points) and
   analytic solution (line), with the difference below.

.. list-table:: Error in the same region for two pixel sizes
   :header-rows: 1

   * - Pixel (µm)
     - Max. error
     - RMS error
   * - 0.50
     - 0.011
     - 0.004
   * - 0.25
     - 0.003
     - 0.001

The error comes from the pixelated edge and it decreases about 4 times when the
pixel size is halved (second order convergence).

Differential Phase Contrast of a Sphere
---------------------------------------

A polystyrene (C8H8) sphere of radius :math:`R = 100` µm is simulated in a
Talbot-Lau interferometer (20 keV, :math:`\pi` grating G1 of 6 µm, G2 of 3 µm,
8 phase steps) and reconstructed with TLRec (least squares). The sphere is 1 cm
before G1 and the detector pixel is two G2 periods (6 µm).

The projected phase of the sphere is
:math:`\Phi(x,y) = -k\,\delta\,2\sqrt{R^2 - x^2 - y^2}` and the expected DPC is

.. math::

   \phi_{DPC} = \frac{\lambda\, z}{p_2} \frac{\partial \Phi}{\partial x},

with :math:`z` the effective distance (:doc:`physics`). The fringes are made by
G1, so for an object before G1 in a plane beam :math:`z = d`, the G1-G2 distance,
whatever the distance from the object to G1 (versions before 1.4.1 used the
distance from the sphere to G2 here, which is not right).
Because the detector pixel :math:`P` averages the signal, the analytic value of
each pixel is the finite difference :math:`[\Phi(x+P/2) - \Phi(x-P/2)]/P`,
averaged in :math:`y` over the pixel.

.. figure:: _static/images/validation_sphere_dpc.png
   :width: 80%
   :align: center

   DPC along the central row of the sphere: PCSim + TLRec (points) and analytic
   solution averaged over the pixel (line), with the difference below.

.. list-table:: DPC error along the central row
   :header-rows: 1

   * - Region
     - Max. error (rad)
     - Max. DPC (rad)
   * - :math:`|x| < 0.5R`
     - 0.002
     - 0.09
   * - :math:`|x| < 0.8R`
     - 0.003
     - 0.20

Inside the sphere the agreement is good. The error grows in the last pixels of
the border, where the refraction changes strongly inside one detector pixel: the
average of the fringe phase over the pixel is not the phase of the averaged
fringes. With this
stepping direction TLRec gives :math:`-\phi_{DPC}`, the sign is only a
convention.

Detector Models (a-Se and CsI)
------------------------------

The direct and indirect flat panels (:doc:`detector_model`) follow Sengupta
*et al.*, Med. Phys. 49, 6856 (2022). That paper compares its Monte Carlo models
with measured MTF and noise power spectra, here the analytic version of PCSim is
compared with the curves of the paper (Mo/Rh 28 kVp spectrum, 200 µm of a-Se,
250 µm of CsI). The presampled MTF is the MTF of the model times the pixel
aperture :math:`|\mathrm{sinc}(f p)|`.

.. figure:: _static/images/validation_detector_mtf.png
   :width: 80%
   :align: center

   Presampled MTF of the three panels of the paper, up to the Nyquist frequency.

.. list-table:: MTF at 5 lp/mm
   :header-rows: 1

   * - Detector
     - PCSim
     - Paper (simulated)
   * - a-Se, 85 µm, no crosstalk
     - 0.73
     - about 0.65 (Fig. 7a)
   * - a-Se, 70 µm, crosstalk :math:`\alpha = 0.02`, :math:`\beta = 0.04`
     - 0.61
     - about 0.55 (Fig. 6a)
   * - CsI, 100 µm
     - 0.25
     - about 0.2 (Fig. 5a)

PCSim gives slightly higher values, the K-fluorescence reabsorption of the Monte
Carlo, which is not modelled, lowers the MTF a bit more.

.. figure:: _static/images/validation_detector_nnps.png
   :width: 80%
   :align: center

   NNPS of the 70 µm a-Se panel with crosstalk at low exposure (1700 incident
   photons per pixel) for several electronic noise values, as Fig. 8c of the paper.

The NNPS has the values (2-5·10⁻⁶ mm²) and the trend of Fig. 8c: more electronic
noise gives a higher and flatter NNPS, and the crosstalk makes it decrease with
the frequency.

Dark Field from Small-Angle Scattering
--------------------------------------

An object with small-angle scattering :math:`s` (see :doc:`physics`) is
simulated in a Talbot-Lau interferometer (plane wave, 20 keV, :math:`\pi`
grating G1 of 4 µm, G2 of 2 µm, 8 phase steps, object 5 cm before G1, detector
pixel of two G2 periods) and the dark field is reconstructed with TLRec (least
squares). The model is

.. math::

   D = \exp\left(-\frac{2\pi^2 z^2 s\,t}{p_2^2}\right),

with :math:`z = d = 3.23` cm the effective distance of an object before G1 in a
plane beam (:doc:`physics`) and :math:`s = 2` µrad²/µm. For the sphere the model is averaged over each
detector pixel.

.. figure:: _static/images/validation_dark_field.png
   :width: 100%
   :align: center

   Left: dark field in the centre of a uniform disk against its thickness. Right:
   dark field along the central row of a sphere of radius 60 µm.

In the disk the relative error is below :math:`10^{-3}`. In the sphere the
error is :math:`5\cdot 10^{-4}` for :math:`|x| < 0.8R`, and the last pixels of the
border also follow the pixel-averaged model. With a cone beam and fringes with
higher harmonics the measured dark field can differ a few percent from
:math:`D` when the number of phase steps is small (see :doc:`physics`).

To run the comparisons yourself, open ``Notebooks/Validation.ipynb`` (about one
minute).
