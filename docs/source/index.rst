.. XPCIpy documentation master file, created by
   sphinx-quickstart on Fri Dec 19 10:43:16 2025.
   You can adapt this file completely to your liking, but it should at least
   contain the root `toctree` directive.

XPCIpy Documentation
====================

XPCIpy is an open-source Python framework for the simulation and reconstruction 
of X-ray Phase-Contrast Imaging (XPCI) experiments, with a particular focus on
inline phase contrast and Talbot-Lau interferometry.

The project combines physically motivated simulation models with an interactive
graphical user interface (GUI), enabling both studies and reproducible
research workflows.

XPCIpy is designed for researchers and students working on:

- X-ray phase-contrast imaging
- Talbot-Lau interferometry
- Wavefront propagation and Fresnel diffraction
- Detector modeling and image reconstruction

Key Features
------------

- Inline phase-contrast simulation (propagation-based imaging), monochromatic or polychromatic
- Talbot-Lau phase-stepping simulations
- Phase retrieval using FFT, Least Squares and Step Correction methods
- Detector model with spectral response (photon counting or energy integrating, scintillator absorption)
- Direct (a-Se) and indirect (CsI) flat panel detectors following Sengupta et al. (2022)
- Detector post-processing without rerunning simulations:

  - Detector PSF (resolution)
  - Pixel size resampling
  - Gaussian and Poisson noise models

- Batch reconstruction for large experimental datasets
- Graphical User Interface (GUI) for simulation and reconstruction, also as a Windows installer
- Export of reproducible ZIP packages (parameters + results)
- Validation against analytic solutions (:doc:`validation`)

Important Notes
---------------

XPCIpy is intended as a research and development tool.
Some physical models (e.g. detector noise and response) are intentionally simplified
and should be interpreted accordingly. These limitations are explicitly documented.

Contents
--------

.. toctree::
   :maxdepth: 2
   :caption: User Guide

   installation
   quickstart
   shortcuts
   workflows
   detector_model
   tlrec
   batch_reconstruction

.. toctree::
   :maxdepth: 2
   :caption: Physics

   physics
   validation

.. toctree::
   :maxdepth: 2
   :caption: Reference

   api/index
   faq
   changelog

Citation and License
--------------------

If you use XPCIpy in your research, please cite the associated publication:

   V. Sanchez-Lara and D. Garcia-Pinto, "XPCIpy: A Python toolkit for X-ray
   phase-contrast imaging", *Optics Express* **33**, 45949-45966 (2025).
   https://doi.org/10.1364/OE.573918

The citation data is also in the ``CITATION.cff`` file of the repository.
XPCIpy is distributed under the GNU General Public License v3.0 (see ``LICENSE``).

