Installation
============

There are two ways to install XPCIpy: the Windows installer, to use the GUI
without Python, and the source code, to use the GUI, the notebooks and the
Python modules on any operating system.

Windows Installer (GUI only)
----------------------------

1. Download ``XPCIpy-<version>-setup.exe`` from the
   `Releases page <https://github.com/PREDICO-Project/XPCIpy/releases>`_ of the repository.
2. Run it. If Windows shows *Windows protected your PC*, click *More info* and
   then *Run anyway* (the installer is not signed with a certificate).
3. Follow the wizard. Administrator rights are not needed: XPCIpy is installed
   for the current user only.
4. Open XPCIpy from the Start menu or the desktop shortcut.

The first start after the installation can take some seconds. To uninstall it, use
*Settings > Apps > Installed apps > XPCIpy*. Your settings in ``~/.xpcipy`` are kept.

From the Source Code
--------------------

XPCIpy is tested with Python 3.9. The minimum versions of the packages are in
``requirements.txt``.

.. code-block:: bash

   git clone https://github.com/PREDICO-Project/XPCIpy.git
   cd XPCIpy
   python -m venv venv
   venv\Scripts\activate            # Linux / macOS: source venv/bin/activate
   pip install -r requirements.txt
   python gui.py

Optionally, install XPCIpy in editable mode, so ``import src.PCSim`` and
``import src.TLRec`` work from any folder (scripts and notebooks outside the
repository). It needs pip 21.3 or newer:

.. code-block:: bash

   pip install -U pip
   pip install -e .

The example datasets for TLRec are available on
`Zenodo <https://doi.org/10.5281/zenodo.16944391>`_. Place the images in the
``Data/`` folder to use them with ``Notebooks/TLRec.ipynb``.

GPU Support (optional)
----------------------

The Step Correction reconstruction can run on an NVIDIA GPU with
`CuPy <https://docs.cupy.dev/en/stable/install.html>`_. Install the CuPy wheel
that matches your CUDA version, for example ``pip install cupy-cuda12x``.
Without CuPy, or without a CUDA device, everything runs on the CPU.

Building the Windows Installer
------------------------------

This is only needed to publish a new version. Install
`Inno Setup <https://jrsoftware.org/isinfo.php>`_ (free) and run
``installer\build_installer.bat`` (double click). It:

1. creates a clean environment in ``build\venv`` with only ``requirements.txt``
   and PyInstaller (other installed packages would make the program bigger),
2. builds the program with ``pyinstaller XPCIpy.spec`` in ``dist\XPCIpy``,
3. builds ``dist\XPCIpy-<version>-setup.exe`` with ``installer\XPCIpy.iss``.

Before a new version, update the version number in ``GUI/__init__.py``,
``pyproject.toml``, ``installer/XPCIpy.iss``, ``CITATION.cff`` and
``docs/source/conf.py``, the test ``tests/test_version.py`` checks that they are
the same. Then run the tests with ``pytest tests``.
