API Reference
=============

The modules can be used from Python scripts and Jupyter notebooks. Run them from
the repository folder, or install XPCIpy in editable mode (``pip install -e .``,
see :doc:`../installation`) to import them from anywhere.

A minimal inline simulation:

.. code-block:: python

   import src.PCSim.Objects as obj
   import src.PCSim.source as source
   import src.PCSim.detector as detector
   import src.PCSim.Geometry as geom
   import src.PCSim.experiments as exp

   n, pixel_size = 1024, 1.0                      # pixels, um
   DSO, DOD = 20.0, 50.0                           # cm
   sphere = obj.Sphere(n, 0, 200, pixel_size, 'H2O', DSO)
   MySource = source.Source((10, 10), 'Mono', 25, 'Conical', pixel_size)   # FWHM (um), spectrum, keV, beam
   MyDetector = detector.Detector('Ideal', 10.0, 0.0, None, pixel_size)    # detector pixel 10 um
   intensity = exp.Experiment_Inline(n, geom.Geometry(DSO + DOD), MySource, MyDetector, [sphere])

Units: lengths of objects and pixels in um, distances in cm, energies in keV
(see :doc:`../physics`). More examples are in the ``Notebooks/`` folder.

.. toctree::
   :maxdepth: 2

   pcsim
   tlrec
   sns
