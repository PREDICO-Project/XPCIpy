Frequently Asked Questions
==========================

Privacy and local settings
--------------------------

**Does XPCIpy send any data over the network?**

No. XPCIpy works entirely offline: it does not collect usage statistics and does not
contact any server.

**What does XPCIpy store on my computer, and where?**

Only GUI parameters, so that the next session starts with the values you used last:

- ``last_session.json``: parameters of the Inline, Talbot-Lau and Simple Numerical tabs.
- ``config_TLRec.json``: TLRec default parameters, written when you press *Save/Modify*.
- ``settings.json``: GUI preferences (e.g. whether parameters are remembered) and the list
  of recently used presets (*File > Recent presets*), which stores their file paths.

These files contain parameters, option names and preset paths only: no images or
credentials, and they never leave your computer. They are stored in the hidden folder
``~/.xpcipy`` of your home folder.

**How do I switch this off or delete the stored parameters?**

Use the *Settings* menu of the main window:

- *Remember parameters between sessions*: untick to stop storing parameters. Switching it
  off also deletes the stored session.
- *Open settings folder*: shows the folder in the file manager.
- *Delete saved parameters...*: deletes ``last_session.json`` and ``config_TLRec.json`` and
  clears the recent presets list, the next start uses the default values.

You can also simply delete the folder: XPCIpy recreates it only when needed.

**What is written next to the images I save, and is it safe to share?**

Every saved image or stack (TIFF or NPY) gets a ``.json`` file with the same name that
records how it was produced: all input parameters, derived values (Talbot distance, G2
period, magnification, pixel sizes, detector post-processing), the date, the XPCIpy
version and the git commit of the source code. ZIP exports contain the same information.

These files are meant to travel with your results, so they are anonymised before writing:
absolute file paths are reduced to the file name and any reference to your home folder
(which contains your user name) is replaced by ``~``. They do not include your user name,
computer name or folder structure.

Windows executable
------------------

**The program fails. Where can I find the error message?**

The Windows executable has no console. Its messages and errors are written to
``xpcipy_log.txt`` in the settings folder (``~/.xpcipy``). Send this file when you
report a problem. It may contain folder names of your computer and it is never sent
automatically. A new file is started when it is larger than 1 MB.

**What is the folder** ``AppData\Local\numba\Cache`` **?**

numba, used by the TLRec reconstruction, saves there the compiled code so the
reconstruction is faster the next time. It can be deleted at any moment.

**Windows says "Windows protected your PC" when I run the installer.**

The installer is not signed with a certificate. Click *More info* and then *Run anyway*.

Simulation
----------

**What does the "Propagation Sampling Warning" mean?**

The Fresnel propagator is only well sampled when the propagation distance is smaller
than :math:`N\,\Delta x^2/\lambda` (see :doc:`physics`). For longer distances the
image can show artifacts. Use more pixels, a larger pixel size or a shorter distance.
In polychromatic simulations the check uses the lowest energy of the spectrum.

**The phase-stepping check says that N x step is not the grating period.**

The reconstruction assumes that the ``N`` phase steps cover exactly one period of the
moving grating, with phase steps :math:`2\pi k/N`. Choose the step length so that
:math:`N \times \text{step} = \text{period}`.
