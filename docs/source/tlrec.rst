TLRec: Talbot-Lau Phase Retrieval
=================================

The TLRec module performs phase retrieval from Talbot-Lau phase-stepping
measurements. It operates on intensity stacks acquired with and without
the sample and extracts several contrast channels from the modulation curves.

TLRec can be used either:

- Interactively through the GUI, or
- In batch mode for large datasets

Phase-Stepping Principle
------------------------

In a Talbot-Lau interferometer, the recorded intensity at each detector pixel
varies as a function of the relative grating position (phase step).
For each pixel, this produces an intensity modulation curve.

From this curve, TLRec retrieves:

- The average intensity
- The phase shift of the curve
- The modulation amplitude

These quantities are used to compute the different contrast channels.

Input Data
----------

TLRec expects:

- A phase-stepping image stack with the object
- A corresponding reference stack without the object

Both stacks must:

- Contain the same number of phase steps
- Be spatially aligned
- Share the same acquisition parameters

In the GUI, simulation results can be sent directly to TLRec without
manual file handling.

Reconstruction Algorithms
-------------------------

Several reconstruction algorithms are available.

FFT-Based Reconstruction
~~~~~~~~~~~~~~~~~~~~~~~~

The FFT-based method assumes:

- Uniform phase stepping
- Constant step size covering one full period

It performs a discrete Fourier transform of the modulation curve and
extracts the relevant harmonics.

Advantages:

- Very fast
- Non-iterative
- Robust for ideal or near-ideal acquisitions

Limitations:

- Sensitive to step-position errors
- Sensitive to dose fluctuations
- Requires evenly spaced steps

This method is recommended for simulated data and well-controlled experiments.

Least Squares Reconstruction
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The Least Squares (LS) method fits the modulation curve pixel-by-pixel
to a sinusoidal model.

Advantages:

- More flexible than FFT
- Can handle non-uniform phase steps
- More robust to experimental imperfections

Limitations:

- Slower than FFT
- Still sensitive to strong noise

Fast Least Squares
~~~~~~~~~~~~~~~~~~

The Fast Least Squares implementation is an optimized version of the
standard LS method.

It offers:

- Improved performance
- Similar robustness
- Reduced computational cost

This method is recommended when FFT assumptions are violated but
performance is still a concern.

Step Correction Algorithm
~~~~~~~~~~~~~~~~~~~~~~~~~

The Step Correction algorithm extends the Least Squares approach by
explicitly accounting for:

- Phase step position errors
- Dose fluctuations between steps

This method is particularly useful for experimental datasets affected
by mechanical instabilities or beam fluctuations.

While slower than FFT, it significantly reduces reconstruction artifacts
such as Moiré patterns.

Retrieved Channels
------------------

TLRec outputs several complementary contrast channels.

Transmission
~~~~~~~~~~~~

The transmission image corresponds to the mean intensity of the
modulation curve and represents conventional absorption contrast.

Differential Phase Contrast (DPC)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The DPC image measures the local phase gradient introduced by the sample.
It is proportional to the angular deviation of the X-ray beam.

This channel is highly sensitive to weakly absorbing structures.

Phase
~~~~~

The phase image is obtained by integrating the differential phase signal.
It represents the accumulated phase shift induced by the object.

Depending on the retrieval settings, phase unwrapping may be required.

Dark Field
~~~~~~~~~~

The dark-field image quantifies the reduction of the modulation amplitude
due to small-angle scattering inside the sample.

It provides sensitivity to unresolved microstructures and interfaces.

Acquisition Diagnostics
-----------------------

Two values help to judge the quality of an acquisition before and after the
reconstruction:

- **Stack visibility**: shown under each stack preview when the stacks are loaded.
  It is the median over all pixels of the visibility of the modulation curve,
  :math:`V = 2|c_1|/c_0`, with :math:`c_0` and :math:`c_1` the zero and first
  Fourier coefficients of the curve (equivalent to
  :math:`(I_{max}-I_{min})/(I_{max}+I_{min})` for a sinusoid). Low values mean
  poor gratings alignment or a too large source.
- **Phase-step errors** (Step Correction only): the error of each phase step
  estimated by the algorithm, in degrees and relative to the first step, for the
  object and reference stacks, with their RMS. Large or growing errors point to
  mechanical problems of the stepping stage.

Both are also saved in the metadata of the results. From Python:

.. code-block:: python

   from src.TLRec.Experimental_Retrieval import Modulation_Curve_Reconstruction, Stack_Visibility

   visibility = Stack_Visibility(images_reference)
   result = Modulation_Curve_Reconstruction(images, images_reference, G2_period, DSO, DOD, DG1O, energy, pixel_size,
                                            "Step_correction", return_step_errors=True)
   step_errors = result[6]  # {"object": ..., "reference": ...} in radians

GUI Integration
---------------

Within the GUI:

- TLRec can be launched directly after a Talbot-Lau simulation
- Reconstruction parameters can be adjusted interactively
- Results are visualized immediately
- Individual channels can be exported as TIFF images

Batch reconstruction is also available for automated processing of
large datasets.

Practical Recommendations
-------------------------

- Use **FFT** for simulated data or highly stable experimental setups
- Use **Least Squares** for moderate deviations from ideal stepping
- Use **Step Correction** when phase-step or dose fluctuations are present
- Always verify the modulation curve quality before reconstruction

Limitations
-----------

- TLRec assumes a sinusoidal modulation model
- Strong noise can degrade all reconstruction methods
- Extremely irregular phase stepping may lead to unstable fits

Despite these limitations, TLRec provides a flexible and efficient
framework for Talbot-Lau phase retrieval in both simulated and
experimental contexts. We will update and improve the module in future releases. 
Giving the users more algorithm choices and features based on feedback.

