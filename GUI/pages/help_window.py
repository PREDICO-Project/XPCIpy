"""Help / User Guide window of the XPCIpy GUI."""

import tkinter as tk
from tkinter import ttk

from GUI.ui.styles import scaled_geometry
from GUI.utils import USER_CONFIG_DIR


class HelpWindow:
    """
    Toplevel window with the user guide, organised in tabs.

    Parameters
    ----------
    master : tk.Misc
        Parent widget.
    initial_tab : str or None
        Key of the tab to show first ('start', 'sim', 'rec', 'batch', 'results', 'shortcuts',
        'privacy' or 'about'). Defaults to the first tab.
    """

    def __init__(self, master, initial_tab=None):
        self.master = master
        self.build_window(initial_tab)

    def build_window(self, initial_tab=None):
        """Create the window and fill every tab, select ``initial_tab`` if given."""
        self.win = tk.Toplevel(self.master)
        self.win.title("XPCIpy - Help / User Guide")
        self.win.geometry(scaled_geometry(self.win, 860, 640))
        self.win.bind("<Escape>", lambda _e: self.win.destroy())

        self.notebook = ttk.Notebook(self.win)
        self.notebook.pack(fill="both", expand=True)

        # One tab per topic
        self.frames = {}
        self._populate_getting_started(self._add_tab("start", "Getting Started"))
        self._populate_simulation_guide(self._add_tab("sim", "Simulation Guide"))
        self._populate_reconstruction_guide(self._add_tab("rec", "Reconstruction Guide"))
        self._populate_reconstruction_batch(self._add_tab("batch", "Batch Reconstruction"))
        self._populate_results_tab(self._add_tab("results", "Results & Reproducibility"))
        self._populate_shortcuts_tab(self._add_tab("shortcuts", "Shortcuts"))
        self._populate_privacy_tab(self._add_tab("privacy", "Privacy & Settings"))
        self._populate_about_tab(self._add_tab("about", "About"))

        if initial_tab in self.frames:
            self.notebook.select(self.frames[initial_tab])

    def _add_tab(self, key, title):
        """Add an empty tab to the notebook and return its frame."""
        frame = ttk.Frame(self.notebook)
        self.notebook.add(frame, text=title)
        self.frames[key] = frame
        return frame

    def _make_text_widget(self, parent):
        """Read-only styled text area with a scrollbar."""
        container = ttk.Frame(parent)
        container.pack(fill="both", expand=True, padx=10, pady=10)
        text = tk.Text(container, wrap="word", bg="#222222", fg="white", relief="flat", padx=8, pady=6, font=("Arial", 10))
        scrollbar = ttk.Scrollbar(container, orient="vertical", command=text.yview)
        text.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        text.pack(side="left", fill="both", expand=True)

        text.tag_configure("title", font=("Arial", 14, "bold"), foreground="#ffd966", spacing3=4)
        text.tag_configure("subtitle", font=("Arial", 12, "bold"), foreground="#ffffff", spacing1=8, spacing3=2)
        text.tag_configure("bullet", lmargin1=25, lmargin2=40)
        text.tag_configure("subbullet", lmargin1=45, lmargin2=60)
        text.tag_configure("bold", font=("Arial", 10, "bold"))
        text.tag_configure("code", font=("Consolas", 10), foreground="#9fd3ff")
        text.tag_configure("note", foreground="#bbbbbb", font=("Arial", 10, "italic"))
        return text

    def _bullet(self, text, label, description="", tag="bullet"):
        """Insert ' - label: description' with the label in bold."""
        text.insert("end", " - ", tag)
        text.insert("end", label, (tag, "bold"))
        text.insert("end", (": " + description if description else "") + "\n", tag)

    # ------------------------------------------------------------------ tabs

    def _populate_getting_started(self, parent):
        text = self._make_text_widget(parent)
        text.insert("end", "Getting Started\n", "title")
        text.insert("end", "XPCIpy simulates X-ray phase-contrast images (propagation-based and Talbot-Lau) and reconstructs "
                    "Talbot-Lau phase-stepping data. Every field starts with a valid default, so you can press Run "
                    "without changing anything and then adapt the parameters to your setup.\n")

        text.insert("end", "\nMain tabs\n", "subtitle")
        text.insert("end", "Reconstruction comes first, then the simulations:\n")
        self._bullet(text, "TLRec", "reconstruct transmission, differential phase (DPC), phase and dark-field images from phase-stepping stacks.")
        self._bullet(text, "TLRec batch (beta)", "reconstruct many acquisitions at once (in development).")
        self._bullet(text, "Inline (PBI)", "propagation-based phase-contrast imaging, with optional Paganin phase retrieval.")
        self._bullet(text, "Talbot carpet", "intensity behind a grating versus distance, to choose the G1-G2 distance.")
        self._bullet(text, "Talbot-Lau", "full wave-optics simulation of a Talbot-Lau interferometer with phase stepping.")
        self._bullet(text, "Simple numerical", "fast analytic phase-stepping stacks with noise, step/dose errors and Moiré artifacts, useful to test reconstructions.")

        text.insert("end", "\nLayout of the simulation tabs\n", "subtitle")
        self._bullet(text, "Parameters (left)", "grouped in sections that follow the setup: grid, source, geometry or interferometer, "
                     "sample, detector. Click a section title to fold or unfold it, XPCIpy remembers which ones you keep open.")
        self._bullet(text, "Computed values", "quantities derived from your inputs (magnification, Fresnel number, Talbot distance, G1-G2 "
                     "distance, G2 period) are shown in blue, with a live sketch of the setup and its distances.")
        self._bullet(text, "Results (right)", "always in view while you scroll the parameters.")
        self._bullet(text, "Action bar (bottom)", "Run, Save/Load preset and 'Export ZIP after run' (green with a ✓ when on).")

        text.insert("end", "\nTypical workflow\n", "subtitle")
        text.insert("end", " 1. Set the parameters (hover a label to see a tooltip with its meaning and units).\n", "bullet")
        text.insert("end", " 2. Press Run (or Enter). A progress bar is shown, press Cancel to stop a long run.\n", "bullet")
        text.insert("end", " 3. Inspect the results (double-click an image to measure profiles and CNR/SNR), adjust the detector post-processing and save the images.\n", "bullet")
        text.insert("end", " 4. Save a preset to reuse the configuration, or send a Talbot-Lau stack to TLRec.\n", "bullet")

        text.insert("end", "\nGood to know\n", "subtitle")
        self._bullet(text, "Invalid values", "fields with wrong values are highlighted in red and a message explains what to fix.")
        self._bullet(text, "Warnings", "before a Talbot-Lau run, XPCIpy checks that the gratings are sampled with enough pixels and that "
                     "the phase steps cover one grating period, and warns you otherwise.")
        self._bullet(text, "Last session", "the parameters you used last are restored on the next start (can be switched off, see Privacy & Settings).")
        text.config(state="disabled")

    def _populate_simulation_guide(self, parent):
        text = self._make_text_widget(parent)
        text.insert("end", "Simulation Modules\n", "title")

        text.insert("end", "\nInline Simulation (PBI)\n", "subtitle")
        text.insert("end", "Free-space propagation of the wavefield through the objects to the detector (Fresnel formalism). "
                    "With a conical beam the Fresnel scaling theorem is used, so the image is magnified by M = (DSO + DOD) / DSO.\n")
        self._bullet(text, "Grid", "n (pixels) and grid pixel size (µm). The pixel size must resolve the finest object details and fringes.")
        self._bullet(text, "Geometry", "source-object (DSO) and object-detector (DOD) distances (cm), plane or conical beam.")
        self._bullet(text, "Source", "focal spot FWHM (µm), which blurs the image by FWHM·(M − 1), and the spectrum (monoenergetic or a spectrum file).")
        self._bullet(text, "Objects", "use Manage objects to add spheres, cylinders, wedges, disks, slits, knife edges or a CT phantom, each with its material.")
        self._bullet(text, "Detector", "detector pixel size (µm) and resolution (FWHM, µm), 'Ideal' skips the detector response.")
        self._bullet(text, "Phase retrieval (Paganin)", "after a run, retrieves the projected thickness of a single-material object "
                     "from the raw or post-detector image (TIE-Hom method). Choose the material and energy in the dialog.")

        text.insert("end", "\nSimple Numerical Simulation\n", "subtitle")
        text.insert("end", "Builds phase-stepping stacks directly from analytic projections, without wave propagation. "
                    "It is fast and gives a controlled ground truth to test reconstruction algorithms.\n")
        self._bullet(text, "Geometry Layer Manager", "add, edit, reorder or remove geometric layers, or import them from a scene JSON file.")
        self._bullet(text, "Errors", "intensity noise, phase-step errors (rad) and dose fluctuations, optional Moiré artifacts (profile, direction, scale) and dark-field strength.")
        self._bullet(text, "Outputs", "DPC, attenuation and dark-field maps plus the object and reference stacks.")

        text.insert("end", "\nTalbot carpet\n", "subtitle")
        text.insert("end", "Computes the Talbot carpet (intensity versus propagation distance) behind a grating. "
                    "The fractional Talbot distance for the chosen grating type is suggested automatically: "
                    "p²/(8λ) for a π grating, p²/(2λ) for a π/2 grating and 2p²/λ for an absorption grating.\n")

        text.insert("end", "\nTalbot-Lau\n", "subtitle")
        text.insert("end", "Wave-optics simulation of a Talbot-Lau interferometer. A grating is moved in N steps over one period "
                    "(N · step length = period) to produce the object and reference stacks.\n")
        self._bullet(text, "Interferometer", "G1 period and phase shift (π or π/2), Talbot order, source-G1 and object-G1 distances (cm). "
                     "The Talbot distance, G1-G2 distance, magnification and G2 period are computed for you and shown "
                     "in 'Computed from your setup', with a sketch of the setup.")
        self._bullet(text, "Phase stepping", "moving grating (G1 or G2), number of steps and step length (µm).")
        self._bullet(text, "Source and detector", "as in the Inline tab. The source blur at G2 reduces the fringe visibility as in a real setup.")
        self._bullet(text, "Dark field", "each object can have a small-angle scattering (µrad²/µm) in Manage objects. It reduces the "
                     "visibility behind the object, like an unresolved microstructure. 0 = no dark field.")
        self._bullet(text, "Visibility vs energy", "plots the visibility of the interferometer (no object) for each energy of the spectrum.")
        self._bullet(text, "Send to TLRec", "loads the simulated stacks into the TLRec tab for reconstruction.")

        text.insert("end", "\nDetector post-processing\n", "subtitle")
        text.insert("end", "After a run you can change the detector response without simulating again: detector pixel size and FWHM "
                    "(0 = use the value of the tab), noise type (Poisson, Gaussian or both), photons per pixel N0, Gaussian sigma "
                    "and a random seed to make the noise reproducible.\n")
        text.config(state="disabled")

    def _populate_reconstruction_guide(self, parent):
        text = self._make_text_widget(parent)
        text.insert("end", "Talbot-Lau Reconstruction (TLRec)\n", "title")

        text.insert("end", "\nPhase-stepping retrieval workflow\n", "subtitle")
        text.insert("end", "TLRec fits the intensity modulation curve of each pixel, measured over the phase steps, to recover the object signals.\n")
        self._bullet(text, "Load the stacks", "drag and drop (or browse) the reference and object TIFF stacks. The phase steps must cover exactly one period.")
        self._bullet(text, "Choose an algorithm")
        self._bullet(text, "FFT / Fast FFT", "first Fourier harmonic of the curve, fast, requires equally spaced steps over one period.", "subbullet")
        self._bullet(text, "Least Squares / Fast Least Squares", "sinusoidal fit of each pixel, more robust to noise.", "subbullet")
        self._bullet(text, "Step Correction", "estimates the real phase-step positions to reduce Moiré artifacts. The estimated error of each "
                     "step (in degrees, relative to the first step) is shown below the reconstruction settings and saved with the results.", "subbullet")
        self._bullet(text, "Use GPU", "accelerates the reconstruction when CuPy and a compatible GPU are available.")
        self._bullet(text, "Modify Default Parameters", "geometry, energy and Wiener filter defaults, 'Save/Modify' stores them for the next sessions.")

        text.insert("end", "\nRetrieved images\n", "subtitle")
        self._bullet(text, "Transmission", "standard absorption image.")
        self._bullet(text, "Differential Phase Contrast (DPC)", "angular deflection of the beam caused by the object.")
        self._bullet(text, "Phase", "integrated DPC, regularised with a Wiener filter whose parameters can be changed and re-applied.")
        self._bullet(text, "Dark Field", "loss of visibility due to sub-pixel scattering by unresolved microstructures.")

        text.insert("end", "\nInteractive tools and diagnostics\n", "subtitle")
        self._bullet(text, "Visibility", "median visibility of each stack, shown below its preview when the stacks are loaded. The reference "
                     "value is a quick check of the interferometer quality, the object value is lower where the object scatters or absorbs.")
        self._bullet(text, "Modulation curve", "click an image (or enter the X/Y coordinates) to plot intensity versus phase step for that pixel, "
                     "and compare the object and reference curves to check signal quality.")
        self._bullet(text, "Window/Level", "adjust contrast and brightness of the displayed image, 'Auto' picks a sensible range.")
        self._bullet(text, "Save", "save each image individually (TIFF or NPY), or all of them as TIFF to a folder.")
        text.config(state="disabled")

    def _populate_reconstruction_batch(self, parent):
        text = self._make_text_widget(parent)
        text.insert("end", "Batch Reconstruction Tool\n", "title")
        text.insert("end", "Processes many acquisitions automatically, without loading them one by one in TLRec. "
                    "It is useful for large datasets, repeated measurements or scans. This tool is still in development.\n")

        text.insert("end", "\nRequired folder structure\n", "subtitle")
        text.insert("end", "Inside the selected Acquisitions folder:\n")
        self._bullet(text, "Acquisitions/AcquisitionX/Object/", "object TIFF stack.")
        self._bullet(text, "Acquisitions/AcquisitionX/Reference/", "optional local reference stack.")
        self._bullet(text, "Acquisitions/Reference/", "optional global reference, used when an acquisition has no local reference.")

        text.insert("end", "\nWhat the tool does\n", "subtitle")
        text.insert("end", "For each acquisition folder:\n")
        text.insert("end", " - Loads the first TIFF stack (alphabetically) inside Object/.\n", "bullet")
        text.insert("end", " - Uses the local reference if available, otherwise the global one.\n", "bullet")
        text.insert("end", " - Runs the selected algorithm with the TLRec parameters (or a configuration file you choose).\n", "bullet")
        text.insert("end", " - Applies the Wiener filter to obtain the phase.\n", "bullet")
        text.insert("end", " - Saves DPC.tif, Phase.tif, Transmission.tif and DarkField.tif in AcquisitionX/Retrieved/.\n", "bullet")

        text.insert("end", "\nHow to use it\n", "subtitle")
        text.insert("end", " 1. Select the Acquisitions folder.\n 2. Choose a reconstruction algorithm.\n 3. Click Run batch.\n", "bullet")
        text.insert("end", "The log reports the acquisitions found, the reference used and the output folder of each dataset.\n")

        text.insert("end", "\nNotes\n", "subtitle")
        text.insert("end", " - Only multi-page TIFF stacks are supported.\n", "bullet")
        text.insert("end", " - Original data is never modified, results are written to Retrieved/.\n", "bullet")
        text.insert("end", " - Acquisitions without an Object/ folder are skipped.\n", "bullet")
        text.config(state="disabled")

    def _populate_results_tab(self, parent):
        text = self._make_text_widget(parent)
        text.insert("end", "Results & Reproducibility\n", "title")
        text.insert("end", "Every result can be traced back to the exact parameters that produced it.\n")

        text.insert("end", "\nSaving images\n", "subtitle")
        self._bullet(text, "Formats", "choose .tif (32-bit float, opens in ImageJ/Fiji) or .npy (NumPy, full precision) in the save dialog.")
        self._bullet(text, "Metadata file", "next to every saved image or stack a .json file with the same name is written. It records all "
                     "input parameters, derived values (Talbot distance, G2 period, magnification, pixel sizes, detector "
                     "post-processing, random seed), the date, the XPCIpy version and the source-code commit.")
        self._bullet(text, "ZIP export", "switch on 'Export ZIP after run' in the action bar, or use File > Export results as ZIP, "
                     "to get the images and the same metadata in a single file.")

        text.insert("end", "\nImage analysis (double-click an image)\n", "subtitle")
        text.insert("end", "Double-click any result image (simulations, Talbot carpet or TLRec reconstructions) to open it in the analysis window. "
                    "Use the toolbar to zoom or pan, deselect it to draw again.\n")
        self._bullet(text, "Line profile", "drag a line to plot the values along it, the profile follows the mouse while you drag. "
                     "Drag the round ends to adjust the line or its middle to move it, and hold Shift for horizontal, vertical or 45° lines. "
                     "The panel shows length, minimum, maximum, mean and contrast, 'Export profile (CSV)' saves the curve.")
        self._bullet(text, "Line width", "averages several parallel lines (1 px apart, shown as a dashed band) to reduce noise "
                     "without blurring along the profile.")
        self._bullet(text, "CNR / SNR", "drag a rectangle on the signal region and another on a uniform background region. "
                     "CNR = |mean signal - mean background| / std background and SNR = mean signal / std background.")
        self._bullet(text, "Pixel size", "distances are shown in µm when the pixel size is known (filled in automatically for Inline, "
                     "Talbot-Lau and Simple Numerical results, at the detector plane), otherwise in pixels. You can type it.")
        self._bullet(text, "Copy results", "copies the numbers to the clipboard, e.g. to paste them in a spreadsheet or lab notebook.")

        text.insert("end", "\nPresets\n", "subtitle")
        text.insert("end", "'Save preset' stores all the parameters of a tab (including objects) in a JSON file, 'Load preset' restores them. "
                    "File > Open preset (Ctrl+O) opens a preset in the tab it belongs to, and File > Recent presets lists the "
                    "last ones you used. Presets from older versions load too: missing values keep their current setting.\n")

        text.insert("end", "\nReproducible noise\n", "subtitle")
        text.insert("end", "Set a random seed in the detector post-processing to obtain exactly the same noise realisation again.\n")
        text.config(state="disabled")

    def _populate_shortcuts_tab(self, parent):
        text = self._make_text_widget(parent)
        text.insert("end", "Keyboard Shortcuts\n", "title")

        text.insert("end", "\nGlobal\n", "subtitle")
        self._bullet(text, "Enter / Numpad Enter / Ctrl+Enter", "run the active simulation tab.")
        self._bullet(text, "Ctrl+S", "save the current result of the active tab.")
        self._bullet(text, "Ctrl+O", "open a preset (it is loaded into the tab it belongs to).")
        self._bullet(text, "Ctrl+Shift+S", "save a preset of the active simulation tab.")
        self._bullet(text, "F1", "open this Help window.")
        self._bullet(text, "Esc", "close this Help window or the image analysis window.")
        self._bullet(text, "Double-click on an image", "open the image analysis window (line profile, CNR/SNR).")
        self._bullet(text, "Ctrl+Q", "exit the application (the parameters are remembered if enabled).")

        text.insert("end", "\nBy tab\n", "subtitle")
        self._bullet(text, "Inline (PBI)", "Enter runs the simulation, Ctrl+S saves the post-processed image.")
        self._bullet(text, "Talbot carpet", "Enter runs the Talbot carpet, Ctrl+S saves the carpet.")
        self._bullet(text, "Talbot-Lau", "Enter runs the simulation, Ctrl+S saves the object stack.")
        self._bullet(text, "Simple numerical", "Enter runs the simulation, Ctrl+S saves the displayed image.")

        text.insert("end", "\nNotes\n", "subtitle")
        text.insert("end", " - Run shortcuts are ignored while a simulation is running and inside dialog windows (e.g. Manage Objects).\n", "bullet")
        text.insert("end", " - If there is no result yet, the status bar tells you what to run first.\n", "bullet")
        text.config(state="disabled")

    def _populate_privacy_tab(self, parent):
        text = self._make_text_widget(parent)
        text.insert("end", "Privacy & Settings\n", "title")

        text.insert("end", "\nNo data leaves your computer\n", "subtitle")
        text.insert("end", "XPCIpy works entirely offline. It does not collect usage statistics, does not contact any server and "
                    "never uploads your images or parameters.\n")

        text.insert("end", "\nWhat is stored locally\n", "subtitle")
        text.insert("end", "Only GUI parameters, so that the next session starts with the values you used last:\n")
        self._bullet(text, "last_session.json", "parameters of the Inline, Talbot-Lau and Simple Numerical tabs.")
        self._bullet(text, "config_TLRec.json", "TLRec default parameters, written when you press Save/Modify.")
        self._bullet(text, "settings.json", "GUI preferences, such as whether parameters are remembered, and the list of "
                     "recently used presets (File > Recent presets), which stores their file paths.")
        text.insert("end", "These files contain parameters, option names and preset paths only: no images or credentials. They never "
                    "leave this computer, 'Delete saved parameters...' also clears the recent presets list.\n")
        text.insert("end", "Only with the Windows executable (installer):\n")
        self._bullet(text, "xpcipy_log.txt", "error messages of the program. If something fails, you can send this file when you report "
                     "the problem. It may contain folder names of your computer, it is never sent automatically.")
        text.insert("end", "numba (used by the TLRec reconstruction) also saves compiled code in AppData\\Local\\numba\\Cache, "
                    "so the reconstruction is faster the next time. It can be deleted.\n")

        text.insert("end", "\nWhere\n", "subtitle")
        text.insert("end", "On this computer the settings folder is:\n")
        text.insert("end", f"   {USER_CONFIG_DIR}\n", "code")
        text.insert("end", "(the hidden folder .xpcipy in your home folder, on every operating system).\n", "note")

        text.insert("end", "\nControl it from the Settings menu\n", "subtitle")
        self._bullet(text, "Remember parameters between sessions", "untick to stop storing parameters, this also deletes the stored session.")
        self._bullet(text, "Open settings folder", "shows the folder in the file manager.")
        self._bullet(text, "Delete saved parameters...", "deletes the stored session and TLRec defaults, the next start uses the default values.")
        text.insert("end", "You can also simply delete the folder: XPCIpy recreates it only when needed.\n")

        text.insert("end", "\nSharing your results\n", "subtitle")
        text.insert("end", "The .json metadata files saved with your images and inside ZIP exports are meant to travel with your "
                    "results, so they are anonymised: absolute file paths are reduced to the file name and any reference to your "
                    "home folder (which contains your user name) is replaced by '~'. They do not include your user name, "
                    "computer name or folder structure.\n")
        text.config(state="disabled")

    def _populate_about_tab(self, parent):
        from GUI import __version__

        text = self._make_text_widget(parent)
        text.insert("end", "About XPCIpy\n", "title")
        text.insert("end", f"Version {__version__}\n", "note")
        text.insert("end", "\nXPCIpy is a toolkit for X-ray phase-contrast imaging simulation and Talbot-Lau reconstruction.\n"
                    "More information: https://doi.org/10.1364/OE.573918 (see Help > How to cite XPCIpy).\n")

        text.insert("end", "\nModules\n", "subtitle")
        self._bullet(text, "PCSim", "propagation-based and Talbot-Lau simulations.")
        self._bullet(text, "Simple Numerical Simulation", "fast analytic phase-stepping data.")
        self._bullet(text, "TLRec", "Talbot-Lau phase retrieval with several algorithms.")

        text.insert("end", "\nAuthor\n", "subtitle")
        text.insert("end", "  Víctor Sánchez Lara\n  Email: vicsan05@ucm.es\n")

        text.insert("end", "\nProject\n", "subtitle")
        text.insert("end", "  This work is part of the PREDICO project, funded by the Spanish Ministry of Science and Innovation (PID2021-123390OB-C22).\n")
        text.config(state="disabled")
