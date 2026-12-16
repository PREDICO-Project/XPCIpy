# CHANGELOG.md

## XPCIpy GUI – Change Log
This document summarizes all approved updates, fixes, and improvements implemented in the Reconstruction (TLRec) and Simulation (PCSim) GUI modules.

> **Note:** We are working hard to make XPCIpy a useful toolkit for X-ray phase contrast researchers. Please, do not hesitate to propose new ideas, to check the code or to propose new algorithms to make the simulation/reconstruction faster and better. If you want to colaborate, please write to vicsan05@ucm.es.

## [v. 1.4.1] – PCSim Physics Fixes, Privacy and GUI Improvements

### PCSim – Talbot-Lau Design: Visibility vs Energy
- **Visibility vs energy**: new `check_Talbot.visibility_vs_energy()`. It simulates the reference scan for each energy of the spectrum alone (same source, gratings and detector pixel) and returns the visibility per energy, its mean weighted with the detected spectrum and the visibility of the full spectrum.
- GUI (Talbot-Lau tab): a *Visibility vs energy...* button with a plot of the visibility over the detected spectrum, and a warning when the detector pixel is smaller than the G2 period.

### PCSim – Dark Field from Small-Angle Scattering
- **New object parameter `scattering`** (µrad^2/µm, 0 by default) in all the objects. It is the variance of the scattering angle per µm of thickness of an unresolved microstructure. We are working in making it more realistic.
- GUI (Talbot-Lau object manager): *Small-angle scattering (µrad^2/µm)* field for each object.

- Validation notebook and docs: new part 4, the dark field of a disk and of a sphere reconstructed with TLRec against the model (`docs/source/validation.rst`).
- Fixed the docstring of `Modulation_Curve_Reconstruction`: it listed an `Abs` output that is not returned (the order is DPC, Transmission, DF, Phase, ...).

### PCSim – a-Se and CsI Flat Panel Detectors
- **New detector types** `detector_type="direct"` (a-Se) and `"indirect"` (CsI), following Sengupta et al., Med. Phys. 49, 6856 (2022), https://doi.org/10.1002/mp.15935. The equations of the paper are used as written (Table 2 parameters):
  - X-ray quantum noise (Poisson) with the energy spread of the absorbed spectrum,
  - CsI: depth-dependent Lorentzian optical spread and collection efficiency, averaged over 5 layers weighted with the absorbed energy (`Detector.optical_PSF()`, `depth_layers()`),
  - a-Se: optional 3x3 pixel crosstalk (`crosstalk_alpha`, `crosstalk_beta`),
  - conversion to electron-hole pairs (W0 = 50 eV) or optical photons with Swank noise, and electronic noise `electronic_noise` (5200 e RMS),
  - the image is divided by the mean flat field signal (flat field = 1).
- `compute_MTF()` and `compute_NPS()` support both types (crosstalk transfer function, full noise model).
- New material table `CsI` (density 4.51 g/cm³), made with `Resources/generate_compounds.py`.
- The other detector types give the same results as before.
- GUI: two new detector types, the sensor (aSe 200 µm or CsI 250 µm) is filled in when they are selected, new *Crosstalk* fields (a-Se only), the FWHM field is disabled for these types. The post-processing panel has a new *Electronic noise (e⁻ RMS)* field and uses the detector type and spectrum of the last run.
- GUI: the simulation itself no longer adds noise (it used `'gaussian'` with sigma 0, so the result does not change), noise is added in the post-processing panel.
- Validation: MTF and NNPS of both models compared with the paper in `Notebooks/Validation.ipynb` and the documentation.

### PCSim – Checks and Fixes
- **Propagator sampling check**: new `propagation.check_propagation_sampling()`. It warns when the distance is larger than `N·px²/λ`. `propagate()` calls it and the GUI shows the warning before the run, for the lowest energy of the spectrum.

### Notebooks
- New `Notebooks/Validation.ipynb`: Fresnel diffraction of a straight edge and DPC of a sphere (PCSim + TLRec) compared with analytic solutions, and MTF/NNPS of the a-Se and CsI detector models compared with Sengupta et al. (2022).
- `Notebook_Simulation.ipynb`: the TIFF export cell did not pass the images to `tiff.imwrite`.

### Documentation
- Sphinx documentation published in the repository (`docs/`) and ready for Read the Docs (`.readthedocs.yaml`, `docs/requirements.txt`).
- New pages: *Installation*, *Physics and Conventions*, *Validation* and *API Reference*, plus the changelog.

### Code Organization and Installation
- **One-step build**: `installer/build_installer.bat` creates a clean environment, builds the program with PyInstaller and the installer with Inno Setup.
- **Log file in the executable**: without console, messages and errors are written to `~/.xpcipy/xpcipy_log.txt`.
- `tqdm>=4.66`.
- **Windows installer**: new Inno Setup script `installer/XPCIpy.iss`.
- `XPCIpy.spec` fixed for current PyInstaller (`SPECPATH` instead of `__file__`, `unittest` is needed by pyparsing), OpenCV excluded and UPX disabled. Built from a clean environment the program folder is 288 MB instead of 381 MB.
- New minimal `pyproject.toml` for an editable install (`pip install -e .`), so `src.PCSim` and `src.TLRec` can be imported from any folder.



> **Note:** these fixes change simulated results. Talbot-Lau visibilities and DPC values obtained with previous versions are not directly comparable.

### TLRec – Reconstruction Diagnostics and TIFF Data Types
- **Phase-step errors**: `Modulation_Curve_Reconstruction(..., return_step_errors=True)` also returns the step errors estimated by `Step_correction`.
- **Stack visibility**: new `Stack_Visibility(images)` (median visibility of all pixels). The GUI shows it below each stack preview when the stacks are loaded, and saves it in the results metadata.

### PCSim – Source Blur
- **Talbot-Lau penumbra corrected**: the source blur in `Experiment_Phase_Stepping` now scales with `M − 1` evaluated from the G1 plane (previously `M`, which overestimated the blur by a factor `M/(M−1)`).
- **Blur applied in front of G2**: the source blur now acts on the fringe pattern before the analyser grating G2, instead of blurring G2 itself. The same blur is used for object and reference stacks to avoid a spurious dark-field signal.
- **No source blur for a plane beam**: `Experiment_Inline` no longer applies the full source FWHM as blur when `Beam_distribution='Plane'`.
- New helper `source_blur_magnification()` in `experiments.py`.

### PCSim – Gratings
- **Exact period**: `Grating` profiles are calculated with the coverage per pixel, i.e. if the period is 4.8 pixels and duty cycle 0.5, the first pixel has value of 1.0, the second 1.0 and the third 0.4. The period is no longer rounded to an integer number of pixels, it is an approximation.
- **Realistic phase gratings by default**: `phase_pi` / `phase_pi_2` gratings derive their line height from the grating material at `design_energy`, so phase and absorption follow \delta(E) and \beta(E) in polychromatic simulations.

### PCSim – Materials
- **Log-log interpolation** of \delta and \beta in `make_material()`, slightly more realistic. Change with respect to the linear interpolation, inside the tables between 10 and 100 keV.

### PCSim – Talbot-Lau Design
- **New `Geometry.Talbot_design()`** returning the Talbot distance, G1-G2 distance, G2 period and magnification.
- **Bug fix**: with a plane beam, `TL_multiple` was ignored in the G1–G2 distance.
- The TL tab of the GUI now uses `Talbot_design()` instead of duplicating the formulas.


### PCSim – Performance
- **Phase stepping loop reordered**: the wavefield in front of G1 is propagated once per energy instead of once per step.
- **Propagation**: separable Fresnel propagator, small cache of the last propagators and multithreaded `scipy.fft`.
- **Source and detector blur**: the OTF is saved and reused while the image size and pixel size do not change.
- **Objects**: transmission cache limited to 4 entries, the projected thickness is saved for the last pixel size, the complex exponential is evaluated only inside the object.
- **Materials**: material tables are read once and kept in memory.
- **Retrieval**: `FFT_Algorithm`, `Getting_delta`, `Getting_beta` and `Getting_Phase` vectorized.
- The GUI progress bar now advances during the energy loop of phase-stepping simulations.

### PCSim – New Analysis Tools
- **CNR and SNR**: `utils.cnr()` and `utils.snr()` over rectangular ROIs.
- **Cancellation**: a simulation can be cancelled.

### GUI
- **New layout of the simulation tabs**:
  - Parameters are grouped in **collapsible sections**.
  - **Computed values** are shown as read only values instead of disabled fields (better design).
  - A fixed **action bar** at the bottom: a blue **Run** button, Save/Load preset and "Export ZIP after run".
  - Consistent labels and units (µm, cm, keV).
- **File menu**
- **Tabs**: reordered, hopefully the bathc reconstruction and tomographic reconstruction will be tested soon. For now it is in beta.
- **Cancel button**.
- **Last session remembered**.
- **Privacy**:
  - Settings are stored in the folder `~/.xpcipy` of the user's home folder.
  - Only GUI parameters are stored, XPCIpy collects no usage data and contacts no server.
  - The metadata saved with results is anonymised: absolute paths are reduced to file names and the home folder (user name) is replaced by `~`, so results can be shared safely.
  - A new **Settings** menu lets users stop remembering parameters, open the settings folder and delete what is stored.
  - Documented in the README ("Privacy and Local Settings"), in `docs/source/faq.rst` and in the GUI (*Help > Privacy and local data*).
- **Image analysis window**: double-clicking any result image (Inline, Talbot-Lau, Simple Numerical, Talbot carpet, TLRec) opens it for measurements.
  - *Line profile*: drag a line to plot it.
  - *CNR / SNR*: drag a signal and a background rectangle, uses `cnr`/`snr` from `src.PCSim.utils`.
  - Distances in µm when the pixel size is known (Inline, TL, SNS).
  - In TLRec, a single click still plots the modulation curve and a double click no longer fits it.
    The single click waits 300 ms before fitting: with recent matplotlib versions, handling the first click took longer
    than the double-click time, so a double click fitted twice instead of opening the analysis window.
- **TLRec layout**:
  - Reference and object stacks side by side, each with its preview right below.
  - The modulation curve and the pixel coordinates moved to the right panel, under the Wiener filter and window/level controls.
  - The four result images are drawn directly at a size that fits the window (and follow it when the window is resized), so the window/level controls and the modulation curve stay visible.
  - Changing the window/level no longer moves or resizes the image and its colour bar.
  - Re-running a reconstruction or clicking a new pixel replaces the previous figures instead of stacking new ones on top.
- **Figure size on scaled screens**: with matplotlib 3.5 or newer (which scales Tk figures itself) the screen scaling is no longer applied twice, so plots are no longer 25 % too large on a 125 % screen.
- **Updated Help window**:
  - New tabs: *Getting Started*, *Results & Reproducibility* and *Privacy & Settings*. The last one shows the actual settings folder on that computer.
  - Text can be scrolled.
- Units added to labels (TL detector FWHM, SNS noise/dose/Moiré/dark-field, detector post-processing, Wiener filter). 

## [v. 1.4.0] –  Expanded Simulation

### TLRec – Reconstruction Methods and GPU Acceleration
- **Optional GPU acceleration for Step Correction**: Added a CuPy backend for the expensive covariance calculation, with a GUI toggle enabled when a compatible CUDA device is available. NumPy remains the default and fallback backend.

### PCSim – Expanded Geometries and Physics Utilities
- **CT disk phantom with inserts**: Added a disk phantom geometry whose material inserts replace the background within their regions, plus GUI controls to create and edit the insert definitions.
- **More geometry types in the object editor**: Added GUI support for Wedge, Disk, DoubleSlit, and KnifeEdge objects, including type-specific parameter validation.
- **Geometry utilities**: Added energy/wavelength conversions, Fresnel-number calculation, and geometric-blur estimation.
- **Propagation and simulation refinements**: Cached frequency grids and propagation kernels, improved propagation behavior, and refined phase-stepping simulation and detector/source blur handling.
- **Robustness improvements**: Improved material-file resolution and validation of degenerate Talbot visibility and phase-stepping inputs.

### Notebooks
- Updated the simulation, propagation, phase-stepping, and TLRec notebooks to reflect the current workflows and reconstruction changes.

## [v. 1.3.0] – PCSim Physics Engine Improvements

### PCSim – Insert Mode for CT-like Phantoms
- **New `is_insert` flag** on `GeometricObject` subclasses: setting `obj.is_insert = True` marks an object as an insert that physically replaces the base material instead of adding on top of it.
- **New function `_group_transmission_with_insert_replace()`** in `experiments.py`: when a group of objects at the same DSO plane contains inserts, the function replaces the base material contribution in the overlap region pixel-by-pixel, producing a physically correct CT-like phantom transmission.
  - Validates that exactly one base object exists per group, falls back to `_group_transmission_default` otherwise.
  - 5 unit tests added covering: no inserts, single insert, multiple inserts, fallback with no base, fallback with multiple bases.
- **README updated** with a new section "Insert Mode For CT-like Phantoms" explaining the physics, constraints, and a code example.

### PCSim – Source PSF Robustness
- **Sub-pixel PSF guard**: `Source.Source_PSF()` now detects when the effective Gaussian sigma is smaller than 0.5 pixels (sub-pixel regime) and returns a delta function instead of computing a numerically unstable Gaussian. Prevents homogeneous output images caused by near-zero PSF convolutions.

### PCSim – Object Positioning API: Physical Units
- **`x_shift` / `y_shift` now in µm** (physical units) across all `GeometricObject` subclasses (`Sphere`, `Wedge`, `Cylinder`, `Grating`, `DoubleSlit`, `KnifeEdge`, `Disk`). Previously these parameters were in pixels, which was non-intuitive and pixel-size dependent.
  - Each `make_geometry()` converts internally via `round(shift_µm / pixel_size)` so the physical position is always consistent regardless of pixel size.
  - **Migration**: multiply old pixel values by `pixel_size` to get the equivalent µm value.

### PCSim – Bug Fix: Object Shift Formula
- **Corrected grid shift formula** in all `make_geometry()` methods. The old formula `(-n ± shift_px)//2 : (n ± shift_px)//2` applied the shift at half the intended magnitude and with inverted sign. The new formula `-n//2 + shift_px : n//2 + shift_px` produces the correct 1:1 physical displacement in the expected direction.

### Simple Numerical Simulation – Random Talbot-Lau Dataset Workflow
- **Expanded geometric flexibility** in `src/Simple_Numerical_Simulation/Objects.py`:
  - Added support for center/rotation handling in core shapes used in synthetic scenes.
  - Added a richer geometry set and compositing utilities for layered synthetic phantoms.
- **New random scene generator**: introduced `RandomSimGenerator` to create random multi-object scenes with configurable object count, random positioning/orientation, material sampling, and optional insert regions.
- **Insert-aware composition (PCSim-inspired)**: added local replacement behavior for inserts when building synthetic objects, so insert regions can replace base material contribution in overlap areas.
- **Material/optics outputs for supervision**:
  - Added map accessors in `MultiMaterialComposite` (`thickness`, `phase`, `attenuation`, and **transmission**).
  - Added transmission computation via `get_transmission_map()` to support attenuation-vs-transmission training targets.
- **Physics-consistent optical scaling**: random generation path now supports physical `delta`/`beta` input with energy-based internal conversion through `energy_keV`.
- **High-level simulation helper**: added `simulate_random_tl_sample(...)` in `src/Simple_Numerical_Simulation/simulation.py` to produce, in one call:
  - synthetic scene maps (phase, gradient/DPC, laplacian, attenuation, transmission, thickness),
  - object/reference Talbot-Lau phase-stepping stacks.

### Notebook Workflow – Dataset + Reconstruction Integration
- **Notebook relocation**: moved simulation workflow notebook to `Notebooks/Notebook_Simulation.ipynb`.
- **Import portability update**: notebook import cells now append the project root dynamically so modules under `src/` resolve correctly when launched from `Notebooks/`.
- **Dataset guide added**: included an English quick guide section for random TL dataset generation and parameter usage.
- **TIFF export path integrated**: notebook saves object/reference stacks for reconstruction experiments.
- **TLRec bridge added**: new notebook cell runs `Modulation_Curve_Reconstruction` directly from generated stacks and exports DPC/Transmission/Dark-field/Phase reconstructions.

---

## [v. 1.2.0] – Quality-of-Life & Bug Fixes Round

### Keyboard Shortcuts & Documentation
- **Global keyboard shortcuts** added to main PCSim GUI:
  - `Enter` / `Ctrl+Enter` — Run simulation on active tab
  - `Ctrl+S` — Save result
  - `Ctrl+Shift+S` — Save preset (Inline or Talbot-Lau)
  - `F1` — Open Help window
  - `Ctrl+Q` — Exit application
- **Splash screen improvement**: Loading screen now skippable via click or key press for faster startup during development.
- **Documentation**: Added `docs/source/shortcuts.rst` with full keyboard shortcut reference (Sphinx documentation).
- **Help UI**: New "Shortcuts" tab added to Help window displaying all available shortcuts organized by context.

### PCSim – Critical Bug Fixes
- **Fixed AttributeError in Check Talbot-Lau tab**: Corrected incorrect variable name `self.c_grating_option` -> `self.c_grating_def` in `verify_physical_values_checkTL()` method (was causing crash every time Run button was pressed).
- **Fixed silent data corruption in Inline preset**: Removed spurious `"Period_G1"` field (Talbot-Lau variable) being saved in Inline Simulation preset dictionary.

### PCSim – Usability Improvements
- **Auto-update Talbot Distance (Check TL tab)**: Added real-time recalculation of Talbot distance field when user modifies X-ray energy, grating period, or grating definition. Previously required manual click to refresh, now uses `trace_add` callbacks on input fields.

### TLRec – Reconstruction GUI Enhancements
- **Descriptive save buttons**: Renamed all four identical `'Save Image'` buttons to:
  - `'Save DPC'` (Differential Phase Contrast)
  - `'Save Phase'` (Integrated Phase)
  - `'Save Transmission'`
  - `'Save Dark Field'`
- **Batch save button**: Added `'Save All to folder...'` button that saves all four reconstruction images (DPC, Phase, Transmission, Dark Field) as float32 TIFF files plus a `reconstruction_config.json` file to a user-selected directory in a single operation.

### TLRec Batch – Reconstruction Batch GUI Enhancements
- **Custom config support**: Added config file (.json) picker allowing users to load custom reconstruction parameters instead of always using the default config.
- **Per-file progress bar**: Added visual progress bar that advances with each acquisition processed, providing feedback during batch reconstruction.

---

## [v. 1.1.1] – Detector Post-Processing & Noise Model Improvements

### Detector Post-Processing (Inline & Talbot-Lau)
- Added full **post-processing detector model** without rerunning the simulation.
- Detector effects (PSF, downsampling and noise) can now be applied interactively to:
  - Inline simulations
  - Talbot-Lau object and reference stacks
- Raw (pre-detector) and post-processed images are displayed side-by-side for direct comparison.

### Physically-Meaningful Poisson Noise Model
- Replaced ad-hoc Poisson noise with a **photon-count–based model**.
- Introduced a configurable **photon number parameter `N0`**:
  - Intensity is scaled by `N0`
  - Poisson noise is applied in photon space
  - Output is renormalized after detection

### Talbot-Lau Post-Processing Enhancements
- Detector post-processing now affects **both object and reference stacks**.
- Stack browsing implemented via slice selection without altering window/level.
- Fixed layout and resizing issues when displaying multiple images simultaneously.

### Stability & Bug Fixes
- Fixed UI state bugs where disabled widgets were re-enabled after simulation.
- Fixed frame resizing issues causing images or colorbars to overflow or hide widgets.
- Improved thread-safe GUI updates during post-processing operations.


---
[v. 1.1.0] - Major GUI Refactor & Usability Improvements

### 1. General Architecture Improvements
- Removed all `global root` patterns throughout the codebase for safety, clarity, and better separation of concerns.
- Standardized constructors to receive `master` as parent container instead of creating or overwriting Tk roots.
- Added a shared status bar (`ttk.Label` bound to `status_var`) to all GUIs for real-time feedback.
- Added a thread-safe execution wrapper to avoid GUI freezing on long tasks.

---

## 2. TLRec – Reconstruction GUI Enhancements

### 2.1. Scrolling Support
- Implemented a custom `VerticalScrolledFrame` to handle large content on all platforms (Windows/Linux).
- Embedded the entire TLRec GUI inside the scrollable container.
- Fixed issues where large images clipped UI elements on Windows.

### 2.2. Background & Styling Fixes
- Corrected the `Canvas` background of the scroll frame (`bg="gray20"`) so unused space no longer appears white.
- Ensured all internal frames use the dark-themed `TFrame` style.

### 2.3. Window-Level Control Panels
Added per-image brightness/contrast controls for:
- Differential phase  
- Phase  
- Transmission  
- Dark-field  

Features:
- Individual sliders for **Center** and **Width**
- **Auto-level** button per image
- Real-time updating using the existing Matplotlib canvas

### 2.4. Interactive Modulation Curve
- Clicking on the reconstructed phase image automatically updates the modulation curve.

### 2.5. NaN Handling in Reconstruction and in the Uploaded Stacks
- Added `np.nan_to_num`-based fast sanitization for DPC, Dark-Field, Absorption, Transmission, Reference Stack and Object Stack.
- Prevented Wiener filter crashes due to NaNs in frequency domain.

### 2.6 Added Drag and Drop widget
- Added Drag and Drop widget to load Reference/Objects stacks.

---

## 3. PCSim – Simulation GUI Improvements

### 3.1. Added Scrollbars to All Notebook Tabs
- All simulation tabs (`Inline`, `Check TL`, `Talbot-Lau`) now use the same `VerticalScrolledFrame`.
- Prevents layout compression on small screens and allows long parameter forms.

### 3.2. Consistent Window Behavior
- The main application window now freezes to its initial size using:
  ```python
  root.update_idletasks()
  root.minsize(root.winfo_width(), root.winfo_height())
  ```
- Prevents window flickering, shrinking, or showing white margins when switching tabs.

### 3.3. Status Bar Integration
- All long-running tasks (`Inline`, `CheckTL`, `Talbot-Lau`) now call:
  ```python
  self.set_status("Running ...")
  ```
  and update on completion.

### 3.4. Result Frames Styled Consistently
- Parameter sidebars and result areas use `TFrame` styling for visual consistency.

### 3.5. Fixed Matplotlib RC Error
- Removed invalid rcParam `legend.labelcolor` for compatibility with older Matplotlib installs.

### 3.6. Added Presets
- Added new buttons to save/load JSON files with the configuration of a simulation. Now is easier to reproduce simulations.
- Simulation settings can now be exported and reloaded, greatly improving reproducibility and workflow efficiency.

### 3.7. Added Option to Export a Reproducible ZIP Package
- Implemented an automated system to generate a ZIP file containing all relevant simulation data:
  - Input parameters (JSON preset)
  - Output images and numerical results
  - Metadata (timestamp, system info)
- This feature provides complete reproducibility and facilitates sharing or archiving simulation runs.

### 3.8. Error handlind
- Implemented a window with the error when it occurs.

## 4. New Tab for Batch Reconstruction
- Added a new functionality to perform the phase stepping method to retrieve Phase Contrast Images for a lot of Acquisitions.

---
## 5. New Safety, Physics verification and Warnings

### 5.1 Physical Parameter Verification
- Added full verification for Inline, CheckTL and TL simulations.
- Prevents execution when parameters are non-physical (negative distances, invalid radius, wrong pixel size, etc.).

### 5.2 Grating Sampling Verification (through Warnings)
- G1/G2 period not sampled by an even number of pixels.
- Phase stepping does not cover a full period.
- Total stepping not aligned with G2 period.

### 5.3 Improved Talbot Distance Auto-Update
- Fixed cases where distances were not recalculated when inputs changed.

## 6. User Experience Enhancements

### 6.1 Loading Overlay for Long Calculations
- Added a semi-transparent fullscreen overlay showing:
  - "Loading..."
  - Optional progress percentage

- Overlay automatically:
  - blocks all user input
  - stays visible after minimizing/restoring
  - disappears smoothly after finishing

### 6.2 Tooltips System
- Added Tooltips to the widgets

### 7. Help, License & Citation System

### 7.1 Added Help Window
- Includes a (brief for now) user-guide

### 7.2 How to Cite Window
- Includes the citation of the work

### 7.3 License Window
- Includes the License of the work

## 8. Layout Fixes and Stability

### 8.1. Corrected White Zones During Tab Switching
- The scrollframe canvas now inherits the dark theme.

### 8.2. Grid Configuration Standardization
- Normalized `grid_rowconfigure` and `grid_columnconfigure` across tabs to:
  - `weight=1`
- Ensures all tabs expand uniformly to fill available space.

### 8.3. Removed All Root Geometry Side Effects
- No more resizing or collapsing when creating/destroying subframes.
- Notebook automatically fills the whole application area.

---

## 9. Future Work (Planned)
These items were discussed but not approved (yet) for implementation:

- History panel for reconstruction parameters  
- GPU acceleration indicators
- Hover-preview on images
- Plugin-style extension system
- Generate an executable
---

If you have any useful idea or found any bug, please contact with: vicsan05@ucm.es