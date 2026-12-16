Physics and Conventions
=======================

This page summarises the physical models of PCSim and TLRec, their units and
their conventions. The :doc:`validation` page compares the simulations with
analytic solutions.

Units
-----

.. list-table::
   :header-rows: 1
   :widths: 40 20

   * - Quantity
     - Unit
   * - Pixel sizes, object sizes, grating periods, thicknesses, steps
     - µm
   * - Distances between source, objects, gratings and detector
     - cm
   * - Energy
     - keV
   * - Phase, DPC
     - rad

The wavelength is :math:`\lambda\,[\mu m] = 1.23984193 / (1000\,E\,[keV])` and
:math:`k = 2\pi/\lambda`.

Objects and Materials
---------------------

Each material is described by the refractive index decrement
:math:`n = 1 - \delta + i\beta`, read from the tables in
``Resources/complex_refractive_index`` (columns: energy, :math:`\delta`,
:math:`\beta`). Between table points :math:`\delta(E)` and :math:`\beta(E)` are
interpolated in log-log scale, and outside the table they are extrapolated with a
power law. The special materials ``Pure_Phase`` (:math:`\beta = 0`) and
``Pure_Absorption`` (:math:`\delta = 0`) are useful for tests.

An object of projected thickness :math:`t(x,y)` is a thin phase screen with
transmission

.. math::

   T(x,y) = \exp\left[-i k\,(\delta - i\beta)\,t(x,y)\right]
          = e^{-i k \delta t}\, e^{-k \beta t},

so the phase is :math:`\Phi = -k\delta t` and the intensity transmission is
:math:`e^{-\mu t}` with :math:`\mu = 2k\beta = 4\pi\beta/\lambda`. Objects placed
at the same distance are combined in one plane.

Free-Space Propagation
----------------------

The wavefield is propagated with the Fresnel transfer function

.. math::

   U(z) = \mathcal{F}^{-1}\left\{ \mathcal{F}\{U(0)\}\;
          e^{-i\pi\lambda z (f_x^2 + f_y^2)} \right\},

where the constant phase :math:`e^{ikz}` is dropped. The spatial frequencies
are centred (``np.fft.fftshift`` convention). Optional padding repeats the edge
values of the field.

**Sampling.** The transfer function is well sampled only when

.. math::

   z \le \frac{N\,\Delta x^2}{\lambda},

with :math:`N` the number of pixels (with padding) and :math:`\Delta x` the pixel
size. For longer distances the propagator is aliased and the image shows
artifacts, splitting the distance in smaller steps does not help, because the
product of the sub-step propagators is the same propagator. PCSim warns when the
condition fails (``propagation.check_propagation_sampling``), and the GUI shows the
warning before the run for the lowest energy of the spectrum.

Cone Beam
---------

A point source at distance :math:`z_1` from a plane gives a magnification
:math:`M = z_2/z_1` at distance :math:`z_2`. By the Fresnel scaling theorem, the
propagation of a spherical wave from :math:`z_1` to :math:`z_2` is equivalent to a
plane-wave propagation over the distance :math:`(z_2 - z_1)/M`, with the pixel size
multiplied by :math:`M` at the end. PCSim propagates in this way from plane to
plane, so the pixel size grows with the magnification along the setup. With a
plane beam :math:`M = 1`.

Polychromatic Beams
-------------------

The simulation is done for each energy of the spectrum and the intensities are
added incoherently. The weight of each energy is set by the detector (photon
counting, energy integrating or the a-Se and CsI flat panels, and the absorption
of the sensor), see
:doc:`detector_model`. The weights are normalized, so a flat field is 1.

Source Size
-----------

A source with a Gaussian profile of size :math:`s` (FWHM) blurs the image. In the
detector plane the blur (penumbra) has a size :math:`s\,(M-1)`, with :math:`M`
the magnification from the object plane to the detector. A plane beam has no
penumbra.

In Talbot-Lau simulations the blur acts on the fringe pattern in front of G2,
with :math:`M` computed from the G1 plane, and the same blur is applied to the
object and reference stacks, so it does not create a false dark-field signal.

Talbot-Lau Interferometer
-------------------------

**Design.** For a G1 of period :math:`p_1`, the first fractional Talbot distance
of a plane wave at the design energy is

.. math::

   d_T = \frac{p_1^2}{8\lambda}\ (\pi\ \text{grating}), \qquad
   d_T = \frac{p_1^2}{2\lambda}\ (\pi/2\ \text{grating}),

and the G1-G2 distance is :math:`d = m\,d_T` for the Talbot order :math:`m`. For
a cone beam with source-G1 distance :math:`L`, the distance is corrected to
:math:`d = L\,m d_T/(L - m d_T)` and :math:`M = (L + d)/L`. The G2 period is
:math:`p_2 = M p_1/2` for a :math:`\pi` grating and :math:`p_2 = M p_1` for a
:math:`\pi/2` grating (``Geometry.Talbot_design``).

**Gratings.** The grating profile is calculated with the coverage of each pixel,
so the period does not need to be an integer number of pixels: with a period of
4.8 pixels and a duty cycle of 0.5, the first pixels have values 1.0, 1.0 and 0.4.
At least 4-6 pixels per period are recommended. Phase gratings (``phase_pi``,
``phase_pi_2``) get the line height that gives the phase :math:`\varphi` at the
design energy,

.. math::

   h = \frac{\varphi\,\lambda}{2\pi\,\delta(E_d)},

so in polychromatic simulations their phase and absorption follow
:math:`\delta(E)` and :math:`\beta(E)` of the material. With ``ideal_phase=True``
the grating is a pure phase grating with the same phase at all energies.

**Visibility vs energy.** ``check_Talbot.visibility_vs_energy`` simulates the
reference scan (no object) for each energy of the spectrum alone, with the same
source, gratings and detector pixel as a full simulation, and returns the
visibility of each energy, its mean weighted with the detected spectrum and the
visibility of the full spectrum (lower when the fringes of the energies are
shifted). It helps to choose the design energy and the gratings. The detector
pixel must contain at least one G2 period. In the GUI it is the button *Visibility
vs energy...* of the Talbot-Lau tab.

.. code-block:: python

   from src.PCSim.check_Talbot import visibility_vs_energy

   result = visibility_vs_energy(n, source, geometry, G1, G2, tl_config, detector)
   print(result["energies"], result["visibility"], result["polychromatic_visibility"])

**Dark field from small-angle scattering.** A material with a microstructure
smaller than the pixel (powders, foams, lung tissue) scatters the beam in many
small angles. After many scattering events the angle has a Gaussian distribution
with a variance proportional to the thickness, :math:`\sigma_\theta^2 = s\,t`
(linear diffusion model). This is a Gaussian blur of the fringes with variance
:math:`\sigma^2 = s\,t\,z^2`, with :math:`z` the effective distance of the object
(see the DPC below), which reduces their visibility by

.. math::

   D = \exp\left(-\frac{2\pi^2 z^2 s\,t}{p_2^2}\right).

In PCSim each object has the parameter ``scattering`` :math:`= s` in
µrad²/µm (``Sphere(..., scattering=0.3)``, 0 by default). In
``Experiment_Phase_Stepping`` the intensity in front of G2 of the object scan is
blurred with the variance map :math:`\sum s\,t(x,y)\,z^2` of the objects
(``experiments.apply_small_angle_scattering``, a blur that changes from pixel to
pixel, interpolated between 16 levels), and the reference scan is not changed.
Transmission and DPC do not change, and TLRec gives :math:`D` as dark-field signal.
In the GUI it is the field *Small-angle scattering* of each object in the
Talbot-Lau tab. Limits of the model:

- :math:`s` does not depend on the energy, in a real material it decreases
  about as :math:`1/E^2`,
- the blur has the same width in x and y (isotropic microstructure),
- the fringes are not pure sinusoids, so with few phase steps their higher
  harmonics are mixed with the first one and the measured dark field can differ
  a few percent from :math:`D` (see *Phase stepping* below: 3 % with 8 steps
  and less than 0.1 % with 16 steps for a point source).

**Phase stepping.** One grating is moved in :math:`N` steps of length
:math:`s`. The reconstruction assumes that the steps cover exactly one period
of the intensity modulation, :math:`N\,s = p` (phase steps :math:`2\pi k/N`),
when G2 moves, :math:`p = p_2`. The GUI checks this before the run.

With :math:`N` steps the harmonics :math:`N-1` and :math:`N+1` of the stepping
curve are mixed with the first one. The fringes of a point source are sharp and
have strong high harmonics, so with 8 steps the DPC and the dark field can
change a few percent (and up to 20-30 % for the DPC on a fine grid), also in a
real measurement with such sharp fringes. A realistic focal spot and detector
smooth the fringes and reduce the effect. For validations use 16 or more steps.

**Sampling of the intensity.** The field :math:`u` on the grid has frequencies
up to the Nyquist frequency, and :math:`|u|^2` up to two times that frequency.
On the same grid the fine fringes of :math:`|u|^2` are aliased, and the fringe
phase is wrong: before version 1.4.1 the DPC was 10-40 % too large, depending on
the pixels per period. Now the field is interpolated to a grid two times finer
(Fourier interpolation, ``experiments.upsample_field``) before :math:`|u|^2` is
computed. In Talbot-Lau simulations the intensity, its blurs and G2 are
multiplied on this grid and then averaged over each pixel. The gratings have
vertical lines, so only x is made finer (2 x 2 points per pixel for rotated
gratings). In inline simulations each pixel takes the mean of :math:`|u|^2` at
its 2 x 2 points (``experiments.pixel_intensity``). The DPC of a wedge has then
the theoretical value within 0.1 % with 4 or 8 pixels per G2 period. A
Talbot-Lau simulation takes about 1.7-2 times longer than before.

Reconstruction (TLRec)
----------------------

In each pixel the intensity during phase stepping is modelled as

.. math::

   I_k = a_0 + a_1 \cos\left(\frac{2\pi k}{N} + \phi\right), \qquad k = 0, \dots, N-1,

for the object and the reference stacks. TLRec gives:

- **Transmission**: :math:`a_0^{obj} / a_0^{ref}` (absorption: its negative logarithm).
- **DPC**: :math:`\phi^{obj} - \phi^{ref}`, wrapped to :math:`(-\pi, \pi]`.
- **Dark field**: :math:`V^{obj} / V^{ref}`, with the visibility :math:`V = a_1/a_0`.

The DPC is related to the refraction angle :math:`\alpha` of the beam in the
object by

.. math::

   \phi_{DPC} = \frac{2\pi\, z\, \alpha}{p_2}
              = \frac{\lambda\, z}{p_2} \frac{\partial \Phi}{\partial x},

where :math:`\Phi` is the phase of the object and :math:`z` the effective
distance (``experiments.effective_distance``). The fringes are made by G1, so a
deflection before G1 changes the direction of the wave that reaches G1, and a
deflection after G1 moves the fringes directly:

.. math::

   z = egin{cases}
       d\,z_s/L & 	ext{object before G1 (cone beam)}, \
       d & 	ext{object before G1 (plane beam)}, \
       z_{G2} - z_s & 	ext{object after G1},
       \end{cases}

with :math:`z_s` the source-object distance, :math:`L` the source-G1 distance,
:math:`d` the G1-G2 distance and :math:`z_{G2}` the source-G2 distance. So the
sensitivity is highest just before G1 and decreases towards the source and
towards G2. The objects can be placed before or after G1 (*Position* in
*Manage objects* of the Talbot-Lau tab). The sign depends on the stepping direction: in the simulations
TLRec gives :math:`-\phi_{DPC}` as written here (see :doc:`validation`).
