Quick Start
===========

This section provides a minimal, practical guide to start using XPCIpy through
its graphical user interface (GUI). No prior knowledge of the internal code
structure is required.

The typical workflow consists of:

1. Running TLRec to perform phase retrieval on Talbot-Lau simulation data or
   experimental datasets.

OR:

1. Running a simulation (Inline or Talbot-Lau)
2. Optionally applying detector post-processing
3. Visualizing and exporting results
4. Performing phase retrieval with TLRec (if applicable)

Launching the GUI
-----------------

If you installed XPCIpy with the Windows installer, open it from the Start menu.
From the source code (see :doc:`installation`), run the main GUI script:

.. code-block:: bash

   python gui.py

Once started, the application is organized into several tabs, each corresponding
to a specific task: **TLRec**, **TLRec batch (beta)**, **Inline (PBI)**,
**Talbot carpet**, **Talbot-Lau** and **Simple numerical**.

.. figure:: _static/images/gui_main.png
   :width: 85%
   :align: center

   Main XPCIpy graphical interface.

Inline Phase-Contrast Simulation
--------------------------------

1. Open the **Inline (PBI)** tab.
2. Set the main simulation parameters:

   - Grid size ``n``
   - Pixel size
   - Source-object and object-detector distances
   - Source size (FWHM)
   - Beam shape and spectrum

3. Add one or more objects with **Manage objects...** and define their parameters.
4. Choose the detector configuration: pixel size, resolution, the detector type
   (photon counting, energy integrating, or the a-Se and CsI flat panels) and the
   sensor or scintillator (see :doc:`detector_model`). The noise of the detector
   is added in the **Detector post-processing** section after the run.
5. Click **Run**.

If the Fresnel propagator is not well sampled for the chosen distance, a
*Propagation Sampling Warning* is shown before the run (see :doc:`physics`).

After completion, two images are displayed:

- **RAW (Pre-detector)**: intensity before detector effects
- **Post-Processing**: detector response applied during the simulation

.. figure:: _static/images/gui_inline_simulation.png
   :width: 85%
   :align: center

   Inline Simulation XPCIpy graphical interface.

Detector Post-Processing (No Rerun)
-----------------------------------

After a simulation has finished, additional detector effects can be applied
*without rerunning the simulation*.

1. Locate the **Detector (post-processing, no rerun)** panel.
2. Modify one or more of the following:

   - Detector pixel size
   - Detector resolution (FWHM)
   - Noise model:

     - Gaussian noise
     - Poisson noise

3. Click **Apply** to update the post-processed image.
4. Use **Reset (raw)** to return to the original simulated data.

This allows rapid exploration of detector configurations while preserving
the underlying physical simulation.

Talbot-Lau Phase-Contrast Simulation
------------------------------------

1. Open the **Talbot-Lau** tab.
2. Define the interferometer geometry:

   - G1 period and phase
   - Talbot order
   - Phase-stepping parameters

3. Set the source, object, and detector parameters.
4. Click **Run**.

The results include:

- Phase-stepping intensity stacks (object and reference)
- The modulation curve
- A preview of a single projection

As with the Inline case, detector post-processing can be applied afterwards
to both object and reference stacks without rerunning the simulation.

Sending Results to TLRec
------------------------

After a Talbot-Lau simulation:

1. Click **Send to TLRec**.
2. The **TLRec** tab opens automatically.
3. Select the reconstruction algorithm (FFT or Least Squares).
4. Run the phase retrieval.

The reconstructed channels include:

- Transmission
- Differential Phase Contrast (DPC)
- Phase
- Dark-field

Batch Reconstruction
--------------------

For large datasets, XPCIpy provides a batch reconstruction mode:

1. Open the **TLRec batch** tab.
2. Select the root *Acquisitions* folder.
3. Choose the reconstruction algorithm.
4. Click **Run batch**.

Each acquisition is processed automatically, supporting both local and global
reference configurations.

Analysing Images
----------------

Double-click any result image to open the analysis window. There you can draw a
line profile (with an optional averaging width) and measure the CNR and SNR of
rectangular regions. Distances are shown in µm when the pixel size is known.

Exporting Results
-----------------

XPCIpy allows exporting:

- Individual images or image stacks (TIFF)
- Reproducible ZIP packages containing:

  - Input parameters
  - Output images
  - Metadata

This facilitates reproducibility and data sharing.

Next Steps
----------

For more detailed information, refer to:

- :doc:`physics` for the physical models, units and conventions
- :doc:`detector_model` for detector response and noise models
- :doc:`tlrec` for reconstruction algorithms
- :doc:`batch_reconstruction` for large-scale processing workflows
- :doc:`api/index` to use XPCIpy from Python scripts and notebooks