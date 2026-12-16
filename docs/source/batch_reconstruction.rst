Batch Reconstruction (in development)
=====================================

XPCIpy provides a batch reconstruction mode to process large numbers of
Talbot-Lau acquisitions automatically. This is particularly useful for
experimental datasets consisting of many repeated measurements or scans.

The batch mode operates directly on folders containing phase-stepping image
stacks and does not require loading data manually through the GUI.

Overview
--------

The batch reconstruction workflow:

- Processes multiple acquisitions sequentially
- Supports both local and global reference stacks
- Applies the same reconstruction algorithm to all datasets
- Saves the reconstructed images automatically

This mode is available in the **TLRec batch** tab of the GUI.

Folder Structure
----------------

Batch reconstruction expects a specific directory organization.

Case 1: Local Reference per Acquisition
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Each acquisition contains its own object and reference stacks:

.. code-block:: text

   Acquisitions/
   |-- Acquisition_01/
   |   |-- Object/
   |   |   |-- object_stack.tif
   |   |-- Reference/
   |   |   |-- reference_stack.tif
   |   |-- Retrieved/
   |-- Acquisition_02/
   |   |-- Object/
   |   |-- Reference/
   |   |-- Retrieved/

In this case, the local reference stack is used automatically.

Case 2: Global Reference
~~~~~~~~~~~~~~~~~~~~~~~~

A single reference stack is shared across all acquisitions:

.. code-block:: text

   Acquisitions/
   |-- Reference/
   |   |-- reference_stack.tif
   |-- Acquisition_01/
   |   |-- Object/
   |   |   |-- object_stack.tif
   |   |-- Retrieved/
   |-- Acquisition_02/
   |   |-- Object/
   |   |-- Retrieved/

If no local reference is found inside an acquisition folder, the global
reference is used instead.

Reference Selection Logic
-------------------------

For each acquisition, XPCIpy applies the following logic:

1. If a local ``Reference`` folder exists and contains a valid TIFF stack,
   it is used.
2. Otherwise, a global ``Reference`` folder at the root level is used.
3. If no valid reference is found, the acquisition is skipped.

This behavior allows flexible dataset organization without manual intervention.

Running a Batch Reconstruction
------------------------------

1. Open the **TLRec batch** tab.
2. Click **Browse** and select the root ``Acquisitions`` folder.
3. Choose the reconstruction algorithm:

   - FFT
   - Fast FFT
   - Least Squares
   - Fast Least Squares
   - Step Correction

4. Click **Run batch**.

Progress and status messages are displayed in the log panel.

Output
------

For each processed acquisition, a ``Retrieved`` folder is created containing:

- ``Transmission.tif``
- ``DPC.tif``
- ``Phase.tif``
- ``DarkField.tif``

All images are saved in floating-point TIFF format.

Notes and Recommendations
-------------------------

- Each ``Object`` or ``Reference`` folder should contain a single multi-page
  TIFF stack.
- All acquisitions must be compatible in terms of phase-stepping parameters.
- Detector post-processing is **not** applied during batch reconstruction,
  the retrieval operates directly on the input stacks.
- For large datasets, it is recommended to test the reconstruction on a
  single acquisition first.

Limitations
-----------

- Mixed phase-stepping configurations within the same batch are not supported.
- Error handling is conservative: invalid acquisitions are skipped rather
  than stopping the batch process.
- GPU acceleration is not used in batch mode.
- The batch reconstruction feature is currently in development and may be
  subject to changes in future releases.

