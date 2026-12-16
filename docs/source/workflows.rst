Typical Workflows
=================

XPCIpy can be used through two complementary interfaces:

- An interactive graphical user interface (GUI)
- Jupyter notebooks for coding based workflows (more suitable for developers)

Both approaches rely on the same underlying simulation and reconstruction
modules, but are intended for different use cases.

This section describes the typical workflows and when each interface is most
appropriate.

GUI-Centered Workflow (Recommended)
-----------------------------------

The graphical user interface is the recommended entry point for most users.
It provides an integrated environment for simulation, visualization,
post-processing, and reconstruction.

Typical GUI workflow:

1. Run a simulation:

   - Inline phase-contrast simulation, or
   - Talbot-Lau phase-stepping simulation

2. Inspect intermediate results interactively.
3. Apply detector post-processing:

   - Modify detector resolution
   - Change detector pixel size
   - Add Gaussian or Poisson noise
   - All without rerunning the simulation

4. Export images or reproducible ZIP packages.
5. (Talbot-Lau only) Send data directly to the TLRec module for phase retrieval.

The GUI is particularly suitable for:

- Exploratory studies
- Parameter tuning
- Teaching and demonstrations
- Rapid detector and algorithm sensitivity tests

Notebook-Based Workflow
-----------------------

Jupyter notebooks provide a scripting-oriented interface to XPCIpy.

They are mainly intended for:

- Method development
- Prototyping new algorithms
- Custom parameter sweeps
- Integration into larger Python workflows

Notebooks are available in the ``Notebooks/`` directory and cover:

- Inline phase-contrast simulations
- Talbot-Lau simulations
- Phase-stepping reconstruction
- Moiré artifact simulation

Notebook workflows typically involve:

1. Explicit definition of parameters in code
2. Manual execution of simulation and reconstruction steps
3. Custom visualization and post-processing

While more flexible, this approach requires a deeper understanding of the
internal API.

Hybrid Workflow
---------------

A common and effective approach is to combine both interfaces:

- Use the GUI for:

  - Geometry definition
  - Detector modeling
  - Visual inspection
  - Batch processing

- Export results (images or ZIP packages)
- Use notebooks or external scripts for:

  - Custom analysis
  - Statistical studies
  - Figure generation for publications

This hybrid workflow leverages the strengths of both interfaces.

Batch Processing Workflow
-------------------------

For large experimental datasets, XPCIpy provides a batch reconstruction mode
through the GUI.

In this workflow:

1. Acquisitions are organized into a predefined folder structure.
2. The batch reconstruction tool processes all datasets automatically.
3. Reconstructed images are saved to disk without user interaction.

This mode is particularly useful for:

- Large experimental campaigns
- Repeated scans
- Long-term reproducibility

Choosing the Right Interface
----------------------------

As a general guideline:

- Use the **GUI** if you want:

  - Immediate visual feedback
  - Fast iteration
  - Minimal coding

- Use **notebooks** if you need:

  - Full scripting control
  - Algorithm development
  - Integration with other Python tools

Both interfaces are actively maintained and fully compatible.

