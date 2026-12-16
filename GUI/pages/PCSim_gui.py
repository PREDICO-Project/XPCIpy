import os
import json
import threading
import traceback

import numpy as np
import tifffile
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk

from matplotlib import rcParams
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from GUI.ui.styles import Styles as stl, ui_scale, keep_only_last_image
from GUI.ui.widgets import VerticalScrolledFrame as vsf
from GUI.ui.widgets import ToggleButton, CollapsibleSection
from GUI.ui.tooltips import ToolTip
from GUI.utils import resource_path, load_settings
from src.PCSim.utils import SimulationCancelled

from GUI.pages.analysis_window import enable_image_analysis
import src.PCSim.propagation as prop
from src.PCSim.material import list_available_materials
from GUI.pages.tabs.inline_tab import InlineTab
from GUI.pages.tabs.checktl_tab import CheckTLTab
from GUI.pages.tabs.tl_tab import TLTab
from GUI.pages.tabs.sns_tab import SNSTab
from GUI.pages.tabs.tlrec_tab import TLRecTab
from GUI.pages.pcsim_files import FilesAndSessions
from GUI.pages.pcsim_objects import ObjectManager
from GUI.pages.pcsim_detector_post import DetectorPostProcessing

class PCSim_gui(InlineTab, TLTab, CheckTLTab, SNSTab, TLRecTab, FilesAndSessions, ObjectManager, DetectorPostProcessing):

    def __init__(self, master):

        self.master = master

        stl.configure_style()

        self.master.grid_rowconfigure(0, weight=1)
        self.master.grid_rowconfigure(1, weight=0)
        self.master.grid_columnconfigure(0, weight=1)

        # --- STATUS BAR ---
        self.status_var = tk.StringVar(value="Ready")
        status_bar = ttk.Label(self.master, textvariable=self.status_var, relief="sunken", anchor="w")
        status_bar.grid(row=1, column=0, sticky="ew")

        self.progress_var = tk.DoubleVar(value=0.0)
        self.progress_bar = ttk.Progressbar(self.master, variable=self.progress_var, maximum=100,
            mode="determinate")
        
        self.master.grid_rowconfigure(2, weight=0)
        self.progress_bar.grid(row=2, column=0, sticky="ew")

        # OVERLAY
        self.overlay = None
        self.overlay_label = None
        self.overlay_progress = None
        self.overlay_progress_var = None
        self.overlay_cancel_button = None

        #NOTEBOOK
        self.tab_container = ttk.Notebook(self.master)
        self.tab_container.grid(row=0, column=0, sticky="nsew")

        # FILE MENU
        menubar = tk.Menu(self.master)
        self.master.config(menu=menubar)
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Open preset...", command=self.open_preset_dialog, accelerator="Ctrl+O")
        file_menu.add_command(label="Save preset...", command=self._on_shortcut_save_preset, accelerator="Ctrl+Shift+S")
        self.recent_menu = tk.Menu(file_menu, tearoff=0, postcommand=self._fill_recent_menu)
        file_menu.add_cascade(label="Recent presets", menu=self.recent_menu)
        file_menu.add_separator()
        file_menu.add_command(label="Save result...", command=self._on_shortcut_save, accelerator="Ctrl+S")
        file_menu.add_command(label="Export results as ZIP...", command=self.export_active_zip)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.close_app, accelerator="Ctrl+Q")
        menubar.add_cascade(label="File", menu=file_menu)

        #HELP MENU
        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="Help / User Guide", command=self.open_help_window, accelerator="F1")
        help_menu.add_command(label="Privacy and local data", command=lambda: self.open_help_window("privacy"))
        help_menu.add_separator()
        help_menu.add_command(label="How to cite XPCIpy", command=self.open_cite_window)
        help_menu.add_command(label="License", command=self.open_license_window)
        self._help_menu = help_menu

        # SETTINGS MENU
        self.settings = load_settings()
        self.remember_session_var = tk.BooleanVar(value=bool(self.settings.get("remember_session", True)))
        self._skip_session_save = False
        settings_menu = tk.Menu(menubar, tearoff=0)
        settings_menu.add_checkbutton(label="Remember parameters between sessions", variable=self.remember_session_var, command=self.toggle_remember_session)
        settings_menu.add_command(label="Open settings folder", command=self.open_settings_folder)
        settings_menu.add_command(label="Delete saved parameters...", command=self.delete_saved_parameters)
        menubar.add_cascade(label="Settings", menu=settings_menu)
        menubar.add_cascade(label="Help", menu=help_menu)

        #LISTS
        spectra_path = resource_path("Resources/Spectra")
        self.Beam_Spectrum_OPTIONS = sorted([
            f for f in os.listdir(spectra_path)
            if os.path.isfile(os.path.join(spectra_path, f))])
        
        self.Beam_Spectrum_OPTIONS.append("Monoenergetic")
        self.Beam_Shape_OPTIONS = ["Plane", "Conical"]
        self.Object_OPTIONS = [
            "Sphere", "Cylinder", "Wedge", "Disk", "DoubleSlit", "KnifeEdge", "CT_phantom"
        ]
        self.Image_OPTIONS = ["Ideal", "Realistic"]
        self.Detector_TYPES = ["Photon counting", "Energy integrating", "Direct conversion (a-Se)", "Indirect conversion (CsI)"]
        self.Scintillator_OPTIONS = ["None"] + sorted(list_available_materials(None), key=str.lower)
        materials_path = resource_path("Resources/complex_refractive_index")
        self.material_file_options = sorted([
            f for f in os.listdir(materials_path)
            if os.path.isfile(os.path.join(materials_path, f))
        ])

        self._ui_busy = False
        self._cancel_event = threading.Event()
        self._sections = {}
        self.keep_enabled_when_busy = [] # widgets that stay active during a run (Cancel button)

        # Results of the last run of each tab, None before the first run
        self.inline_raw_intensity = None
        self.inline_display_intensity = None
        self.inline_raw_px_um = None
        self.inline_metadata = None
        self.inline_detector_options = None
        self.inline_spectrum = None
        self.TL_raw_i = None
        self.TL_raw_ir = None
        self.TL_i_display = None
        self.TL_ir_display = None
        self.TL_raw_px_um = None
        self.TL_metadata = None
        self.TL_detector_options = None
        self.TL_spectrum = None
        self.sns_images = None
        self.sns_last_display = None
        self.sns_metadata = None
        self.check_tl_intensities = None
        self.check_tl_metadata = None
        # Widgets made by the tabs
        self.inline_schematic = None
        self.TL_schematic = None
        self.tlrec_gui = None

        self.initialize_vars()
        self.create_tabs()
        self.restore_last_session()
        self.configure_shortcuts()
        self.master.protocol("WM_DELETE_WINDOW", self.close_app)

    def create_tabs(self):
        self.TLRec_tab = ttk.Frame(self.tab_container, style="TFrame")
        self.inline_tab = ttk.Frame(self.tab_container, style="TFrame")
        self.sns_tab = ttk.Frame(self.tab_container, style="TFrame")
        self.check_TL_tab = ttk.Frame(self.tab_container, style="TFrame")
        self.TL_tab = ttk.Frame(self.tab_container, style="TFrame")
        self.TL_batch_tab = ttk.Frame(self.tab_container, style="TFrame")

        for tab, text in ((self.TLRec_tab, "TLRec"), (self.TL_batch_tab, "TLRec batch (beta)"), (self.inline_tab, "Inline (PBI)"),
                          (self.check_TL_tab, "Talbot carpet"), (self.TL_tab, "Talbot-Lau"), (self.sns_tab, "Simple numerical")):
            self.tab_container.add(tab, text=f"  {text}  ")

        self.populate_TLRec_tab()
        self.populate_inline_tab()
        self.populate_sns_tab()
        self.populate_checkTL_tab()
        self.populate_TL_tab()
        self.populate_TLRec_batch_tab()

    def initialize_vars(self):

        config_path = resource_path("GUI/config/config_inline.json")

        # Inline
        self.i_n = tk.IntVar()
        self.i_pixel_size = tk.DoubleVar()
        self.i_DSO = tk.DoubleVar()
        self.i_DOD = tk.DoubleVar()
        self.i_M = tk.DoubleVar()
        self.i_fresnel = tk.DoubleVar()
        self.i_FWHM_source = tk.DoubleVar()
        self.i_Beam_Shape = tk.StringVar()
        self.i_Beam_Spectrum = tk.StringVar()
        self.i_beam_energy = tk.DoubleVar()
        self.i_Object = tk.StringVar()
        self.i_image_option = tk.StringVar()
        self.i_resolution = tk.IntVar()
        self.i_outer_radius = tk.DoubleVar()
        self.i_inner_radius = tk.DoubleVar()
        self.i_xshift = tk.IntVar()
        self.i_yshift = tk.IntVar()
        self.i_material = tk.StringVar()
        self.i_orientation = tk.StringVar()
        self.i_FWHM_detector = tk.DoubleVar()
        self.i_detector_pixel_size = tk.DoubleVar()
        self.i_detector_type = tk.StringVar()
        self.i_scintillator = tk.StringVar()
        self.i_scintillator_thickness = tk.DoubleVar()
        self.i_crosstalk_beta = tk.DoubleVar()
        self.i_crosstalk_alpha = tk.DoubleVar()
        self.i_zip_var = tk.BooleanVar(value=False)
        self.inline_objects_summary_var = tk.StringVar(value="No objects configured.")

        with open(config_path) as json_path:
            default_inline_conf = json.load(json_path)
            self.i_n.set(default_inline_conf['n'])
            self.i_pixel_size.set(default_inline_conf['pixel_size'])
            self.i_DSO.set(default_inline_conf['DSO'])
            self.i_DOD.set(default_inline_conf['DOD'])
            self.i_FWHM_source.set(default_inline_conf['FWHM_source'])
            self.i_Beam_Shape.set(default_inline_conf['Beam_Shape'])
            self.i_Beam_Spectrum.set(default_inline_conf['Beam_Spectrum'])
            self.i_beam_energy.set(default_inline_conf['energy'])
            self.i_Object.set(default_inline_conf['Object'])
            self.i_outer_radius.set(default_inline_conf['outer_radius'])
            self.i_inner_radius.set(default_inline_conf['inner_radius'])
            self.i_xshift.set(default_inline_conf['xshift'])
            self.i_yshift.set(default_inline_conf['yshift'])
            self.i_material.set(default_inline_conf['material'])
            self.i_image_option.set(default_inline_conf['image_option'])
            self.i_orientation.set(default_inline_conf['orientation'])
            self.i_resolution.set(default_inline_conf['resolution'])
            self.i_FWHM_detector.set(default_inline_conf['FWHM_detector'])
            self.i_detector_pixel_size.set(default_inline_conf['detector_pixel_size'])
            self.i_detector_type.set(default_inline_conf.get('detector_type', 'Photon counting'))
            self.i_scintillator.set(default_inline_conf.get('scintillator', 'None'))
            self.i_scintillator_thickness.set(default_inline_conf.get('scintillator_thickness', 0.0))
            self.i_crosstalk_beta.set(default_inline_conf.get('crosstalk_beta', 0.0))
            self.i_crosstalk_alpha.set(default_inline_conf.get('crosstalk_alpha', 0.0))

        self.inline_objects_data = self._normalize_object_specs([
            self._legacy_inline_object_spec()
        ], mode="inline")
        self._sync_inline_legacy_from_objects()

        # Simple Numerical Simulation
        self.sns_n = tk.IntVar(value=512)
        self.sns_pixel_size = tk.DoubleVar(value=1.0)
        self.sns_delta = tk.DoubleVar(value=1e-2)
        self.sns_beta = tk.DoubleVar(value=1e-6)
        self.sns_energy = tk.DoubleVar(value=20.0)
        self.sns_phase_steps = tk.IntVar(value=20)
        self.sns_noise_mean = tk.DoubleVar(value=0.0)
        self.sns_error_steps_mean = tk.DoubleVar(value=0.0)
        self.sns_error_dose_mean = tk.DoubleVar(value=0.0)
        self.sns_moire = tk.BooleanVar(value=False)
        self.sns_moire_fringes = tk.IntVar(value=10)
        self.sns_moire_profile = tk.StringVar(value='linear')
        self.sns_moire_direction = tk.StringVar(value='x')
        self.sns_moire_phase_scale = tk.DoubleVar(value=1.0)
        self.sns_moire_phase_offset = tk.DoubleVar(value=0.0)
        self.sns_axis = tk.IntVar(value=1)
        self.sns_df_strength = tk.DoubleVar(value=0.15)
        self.sns_geometry_type = tk.StringVar(value='sphere')
        self.sns_geometry_params = tk.StringVar(value='{"radius": 120.0}')
        self.sns_scene_json_path = tk.StringVar(value='')
        self.sns_zip_var = tk.BooleanVar(value=False)
        self.sns_layer_type = tk.StringVar(value='sphere')
        self.sns_layer_mode = tk.StringVar(value='add')
        self.sns_layer_shift_x = tk.DoubleVar(value=0.0)
        self.sns_layer_shift_y = tk.DoubleVar(value=0.0)
        self.sns_layer_angle = tk.DoubleVar(value=0.0)
        self.sns_layer_params = tk.StringVar(value='{"radius": 120.0}')
        self.sns_layer_optics_mode = tk.StringVar(value='global')
        self.sns_layer_material = tk.StringVar(value='Water')
        self.sns_layer_delta = tk.DoubleVar(value=1e-2)
        self.sns_layer_beta = tk.DoubleVar(value=1e-6)
        self.sns_material_options = sorted(list_available_materials(None))
        if self.sns_material_options and self.sns_layer_material.get() not in self.sns_material_options:
            self.sns_layer_material.set(self.sns_material_options[0])
        self.sns_layers_data = []
        self.sns_selected_layer_index = None

        # Check TL
        self.c_n = tk.IntVar()
        self.c_pixel_size = tk.DoubleVar()
        self.c_FWHM_source = tk.DoubleVar()
        self.c_energy = tk.DoubleVar()
        self.c_period = tk.DoubleVar()
        self.c_DC = tk.DoubleVar()
        self.c_material = tk.StringVar()
        self.c_bar_height = tk.DoubleVar()
        self.c_multiple = tk.IntVar()
        self.c_iterations = tk.IntVar()
        self.c_grating_def = tk.StringVar()
        self.c_Talbot_distance = tk.DoubleVar()
        self.c_zip_var = tk.BooleanVar(value=False)

        config_path_checkTL = resource_path("GUI/config/config_checkTL.json")
        with open(config_path_checkTL) as json_path:
            default_checkTL_conf = json.load(json_path)
            self.c_n.set(default_checkTL_conf['n'])
            self.c_pixel_size.set(default_checkTL_conf['pixel_size'])
            self.c_FWHM_source.set(10.)
            self.c_energy.set(default_checkTL_conf['energy'])
            self.c_period.set(default_checkTL_conf['period'])
            self.c_DC.set(default_checkTL_conf['DC'])
            self.c_material.set(default_checkTL_conf['material'])
            self.c_bar_height.set(default_checkTL_conf['bar_height'])
            self.c_multiple.set(default_checkTL_conf['multiples'])
            self.c_iterations.set(default_checkTL_conf['iterations'])
            self.c_grating_def.set(default_checkTL_conf['grating_option'])

        # Talbot Lau
        self.TL_n = tk.IntVar()
        self.TL_pixel_size = tk.DoubleVar()
        self.TL_FWHM_source = tk.DoubleVar()
        self.TL_BeamShape = tk.StringVar()
        self.TL_Beam_Spectrum = tk.StringVar()
        self.TL_beam_energy = tk.DoubleVar()
        self.TL_DSO = tk.DoubleVar()
        self.TL_DOG1 = tk.DoubleVar()
        self.TL_DOD = tk.DoubleVar()
        self.TL_Talbot_distance = tk.DoubleVar()
        self.TL_M = tk.DoubleVar()
        self.TL_TLmultiple = tk.IntVar()
        self.TL_Object = tk.StringVar()
        self.TL_radius = tk.DoubleVar()
        self.TL_inner_radius = tk.DoubleVar()
        self.TL_material = tk.StringVar()
        self.TL_xshift = tk.IntVar()
        self.TL_yshift = tk.IntVar()
        self.TL_orientation = tk.StringVar()
        self.TL_Period_G1 = tk.DoubleVar()
        self.TL_Period_G2 = tk.DoubleVar()
        self.TL_ThicknessG1 = tk.DoubleVar()
        self.TL_ThicknessG2 = tk.DoubleVar()
        self.TL_G1_Phase = tk.StringVar()
        self.TL_MovableGrating = tk.StringVar()
        self.TL_steps = tk.IntVar()
        self.TL_step_length = tk.DoubleVar()
        self.TL_resolution = tk.DoubleVar()
        self.TL_detector_pixel_size = tk.DoubleVar()
        self.TL_image_option = tk.StringVar()
        self.TL_detector_type = tk.StringVar()
        self.TL_scintillator = tk.StringVar()
        self.TL_scintillator_thickness = tk.DoubleVar()
        self.TL_crosstalk_beta = tk.DoubleVar()
        self.TL_crosstalk_alpha = tk.DoubleVar()
        self.TL_zip_var = tk.BooleanVar(value=False)
        self.tl_objects_summary_var = tk.StringVar(value="No objects configured.")

        config_path_TLSim = resource_path("GUI/config/config_TLSim.json")
        with open(config_path_TLSim) as json_path:
            default_TL_conf = json.load(json_path)
            self.TL_n.set(default_TL_conf['n'])
            self.TL_FWHM_source.set(10.)
            self.TL_pixel_size.set(default_TL_conf['pixel_size'])
            self.TL_BeamShape.set(default_TL_conf['Beam_Shape'])
            self.TL_Beam_Spectrum.set(default_TL_conf['Beam_Spectrum'])
            self.TL_beam_energy.set(default_TL_conf['energy'])
            self.TL_DSO.set(default_TL_conf['DSG1'])
            self.TL_DOG1.set(default_TL_conf['DOG1'])
            self.TL_TLmultiple.set(default_TL_conf['TLmultiple'])
            self.TL_Object.set(default_TL_conf['Object'])
            self.TL_radius.set(default_TL_conf['radius'])
            self.TL_inner_radius.set(0.)
            self.TL_material.set(default_TL_conf['material'])
            self.TL_xshift.set(default_TL_conf['xshift'])
            self.TL_yshift.set(default_TL_conf['yshift'])
            self.TL_orientation.set(default_TL_conf['orientation'])
            self.TL_Period_G1.set(default_TL_conf['period_G1'])
            self.TL_ThicknessG1.set(default_TL_conf['thickness_G1'])
            self.TL_ThicknessG2.set(default_TL_conf['thickness_G2'])
            self.TL_G1_Phase.set(default_TL_conf['G1_Phase'])
            self.TL_MovableGrating.set(default_TL_conf['MovableGrating'])
            self.TL_steps.set(default_TL_conf['steps'])
            self.TL_step_length.set(default_TL_conf['step_length'])
            self.TL_image_option.set(default_TL_conf['image_option'])
            self.TL_resolution.set(default_TL_conf['resolution'])
            self.TL_detector_pixel_size.set(default_TL_conf['detector_pixel_size'])
            self.TL_detector_type.set(default_TL_conf.get('detector_type', 'Photon counting'))
            self.TL_scintillator.set(default_TL_conf.get('scintillator', 'None'))
            self.TL_scintillator_thickness.set(default_TL_conf.get('scintillator_thickness', 0.0))
            self.TL_crosstalk_beta.set(default_TL_conf.get('crosstalk_beta', 0.0))
            self.TL_crosstalk_alpha.set(default_TL_conf.get('crosstalk_alpha', 0.0))

        self.tl_objects_data = self._normalize_object_specs([
            self._legacy_tl_object_spec()
        ], mode="tl")
        self._sync_tl_legacy_from_objects()

        # Detector post-processing (shared by inline + TL tabs)
        self.dp_pixel_det_um = tk.DoubleVar(value=0.0)
        self.dp_fwhm_det_um = tk.DoubleVar(value=0.0)
        self.dp_noise_type = tk.StringVar(value="gaussian")
        self.dp_gauss_sigma = tk.DoubleVar(value=0.0)
        self.dp_poisson_N0 = tk.DoubleVar(value=1e5)
        self.dp_electronic_noise = tk.DoubleVar(value=5200.0)
        self.dp_random_seed = tk.StringVar(value="")


    def initialize_Figure(self, frame, figsize, row, column, columnspan=1):
        fig = Figure(figsize=figsize)
        canvas = FigureCanvasTkAgg(fig, master=frame)
        fig.set_facecolor("#333333")
        # To no be in blank
        fig.text(0.5, 0.5, "Results will appear here.\nSet the parameters and press Run.", ha="center", va="center", color="gray", fontsize=11)
        canvas.draw()
        keep_only_last_image(canvas)
        w = canvas.get_tk_widget()
        w.grid(row=row, column=column, columnspan=columnspan, padx=5, pady=5, sticky='nsew')
        frame.grid_rowconfigure(row, weight=1)
        frame.grid_columnconfigure(column, weight=1)

    def Plot_Figure(self, frame, image, row, column, figsize, title, columnspan=1, pixel_size_um=None):
        for w in frame.winfo_children():
            if isinstance(w, tk.Canvas):
                w.destroy()

        params = {
            "text.color": "white",
            "xtick.color": "white",
            "ytick.color": "white",
            "axes.grid": False,
            "axes.labelcolor": "white",
        }
        rcParams.update(params)

        fig = Figure(figsize=figsize)
        fig.set_facecolor("#333333")
        ax = fig.add_subplot(1, 1, 1)
        im = ax.imshow(image, "gray")
        ax.set_title(title)
        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
        fig.tight_layout()

        canvas1 = FigureCanvasTkAgg(fig, master=frame)
        canvas1.draw()
        enable_image_analysis(canvas1, self.master, pixel_size_um)
        keep_only_last_image(canvas1)
        w = canvas1.get_tk_widget()
        w.grid(row=row, column=column, columnspan=columnspan, padx=5, pady=5, sticky="nsew")

        frame.grid_rowconfigure(row, weight=1)
        frame.grid_columnconfigure(column, weight=1)
        frame.update_idletasks()

        def _redraw(evt=None):
            try:
                canvas1.draw_idle()
            except Exception:
                pass

        frame.update_idletasks()
        frame.after_idle(_redraw)

        if not getattr(frame, "_mpl_cfg_bound", False):
            frame.bind("<Configure>", _redraw)
            frame._mpl_cfg_bound = True

    def create_tab_layout(self, tab):
        """
        Standard layout of a simulation tab: parameters on the left, results on the right.
        """
        tab.grid_rowconfigure(0, weight=1)
        tab.grid_columnconfigure(0, weight=0)
        tab.grid_columnconfigure(1, weight=1)
        params_scroll = vsf(tab)
        params_scroll.grid(row=0, column=0, sticky="nsw")
        params = ttk.Frame(params_scroll.interior, style="TFrame")
        params.grid(row=0, column=0, sticky="nsew")
        
        params.bind("<Configure>", lambda _e: params_scroll.canvas.configure(width=params.winfo_reqwidth()), add="+")

        results_scroll = vsf(tab)
        results_scroll.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        results = ttk.Frame(results_scroll.interior, style="TFrame", padding=(4, 6))
        results.grid(row=0, column=0, sticky="nsew")
        results_scroll.interior.grid_columnconfigure(0, weight=1)
        return params, results

    def add_section(self, parent, key, title, row, opened=True):

        section = CollapsibleSection(parent, title, opened=opened)
        section.grid(row=row, column=0, columnspan=3, sticky="ew", padx=(6, 10))
       
        section.body.grid_columnconfigure(0, minsize=int(310 * ui_scale(self.master)))
        self._sections[key] = section
        return section.body

    def create_setup_schematic(self, parent, row, mode):
        """Sketch of the beam line under the geometry fields (see GUI/ui/schematic.py)."""
        from GUI.ui.schematic import SetupSchematic

        schematic = SetupSchematic(parent)
        schematic.grid(row=row, column=0, columnspan=3, sticky="ew", padx=(20, 10), pady=(6, 4))
        return schematic

    def add_action_bar(self, tab, run_command, run_tooltip, save_preset=None, load_preset=None, zip_var=None, columnspan=2):

        bar = ttk.Frame(tab, style="ActionBar.TFrame", padding=(10, 6))
        bar.grid(row=1, column=0, columnspan=columnspan, sticky="ew")
        tab.grid_rowconfigure(1, weight=0)
        run = ttk.Button(bar, text="\u25b6  Run", style="Accent.TButton", command=run_command)
        run.pack(side="left")
        self.add_tooltip(run, run_tooltip + " (Enter)")
        if save_preset is not None:
            button = ttk.Button(bar, text="Save preset...", command=save_preset)
            button.pack(side="left", padx=(16, 4))
            self.add_tooltip(button, "Save all the parameters of this tab to a JSON file (Ctrl+Shift+S).")
        if load_preset is not None:
            button = ttk.Button(bar, text="Load preset...", command=load_preset)
            button.pack(side="left", padx=4)
            self.add_tooltip(button, "Load parameters from a JSON preset (Ctrl+O). Missing values keep their current setting.")
        if zip_var is not None:
            toggle = ToggleButton(bar, text="Export ZIP after run", variable=zip_var)
            toggle.pack(side="left", padx=(16, 4))
            self.add_tooltip(toggle, "Green: after each run, ask where to save a ZIP with the images and all the parameters.")
        return run


    def detector_type_key(self, name):
        """Name used by src.PCSim.detector for a detector type of the GUI."""
        keys = {"Photon counting": "counting", "Energy integrating": "integrating",
                "Direct conversion (a-Se)": "direct", "Indirect conversion (CsI)": "indirect"}
        return keys.get(name, "counting")

    def detector_options(self, preset):
        """Detector type, sensor and crosstalk of a preset, as keyword arguments of src.PCSim.detector.Detector."""
        scintillator = None if preset["scintillator"] == "None" else preset["scintillator"]
        return {"detector_type": self.detector_type_key(preset["detector_type"]), "scintillator_material": scintillator,
                "scintillator_thickness": float(preset["scintillator_thickness"]), "crosstalk_alpha": float(preset.get("crosstalk_alpha", 0.0)),
                "crosstalk_beta": float(preset.get("crosstalk_beta", 0.0))}

    def update_detector_fields(self, type_var, material_var, thickness_var, fwhm_entry, crosstalk_entries):
        """Default sensor of the a-Se and CsI detectors, and enable only the fields used by the detector type."""
        key = self.detector_type_key(type_var.get())
        # Sensor of Sengupta et al. (2022): 200 um of a-Se or 250 um of CsI
        if key == "direct" and material_var.get() in ("None", "CsI"):
            material_var.set("aSe")
            thickness_var.set(200.0)
        if key == "indirect" and material_var.get() in ("None", "aSe"):
            material_var.set("CsI")
            thickness_var.set(250.0)
        if key in ("direct", "indirect"):
            fwhm_entry.configure(state="disabled") # the spread comes from the detector model
        else:
            fwhm_entry.configure(state="normal")
        for entry in crosstalk_entries:
            if key == "direct":
                entry.configure(state="normal")
            else:
                entry.configure(state="disabled")

    def check_detector_fields(self, type_var, material_var, thickness_var, beta_var, alpha_var):
        """Error message for wrong detector fields, or None if they are valid."""
        key = self.detector_type_key(type_var.get())
        if key in ("direct", "indirect") and material_var.get() == "None":
            return "The a-Se and CsI detectors need a sensor material (for example aSe or CsI) and its thickness."
        if material_var.get() != "None" and thickness_var.get() <= 0:
            return "Please set a positive Scintillator thickness, or choose 'None' as scintillator material."
        beta, alpha = beta_var.get(), alpha_var.get()
        if beta < 0 or alpha < 0 or 4*(beta + alpha) >= 1:
            return "The crosstalk fractions must be >= 0 and 4·(β + α) < 1 (the central pixel keeps 1 − 4·(β + α))."
        return None

    def gui_check_propagation_sampling(self, n, pixel_size, distance, energies):
        """Show a dialog if the Fresnel propagator is aliased at the lowest energy of the spectrum (distance in cm, divided by M)."""
        messages = prop.check_propagation_sampling(n, pixel_size, distance, float(np.min(energies)))
        if messages:
            messagebox.showwarning("Propagation Sampling Warning", "\n".join(messages))

    def _tl_display_px_um(self):
        """Pixel size (um, detector plane) of the displayed post-detector TL projection"""
        try:
            return float(self.TL_metadata["derived"]["raw_pixel_size_um"]) * self.TL_raw_i.shape[-1] / self.TL_i_display.shape[-1]
        except (AttributeError, KeyError, TypeError, IndexError, ZeroDivisionError):
            return None

    def set_status(self, text):
        self.status_var.set(text)
        self.master.update_idletasks()

    def set_status_threadsafe(self, text):
        self.master.after(0, self.set_status, text)

    def set_progress(self, value):
        self.progress_var.set(value)
        self.master.update_idletasks()

    def set_progress_threadsafe(self, value):
        self.master.after(0, lambda: self.set_progress(value))

    def reset_progress(self):
        self.set_progress(0.0)

    def reset_progress_threadsafe(self):
        self.master.after(0, self.reset_progress)

    def make_progress_callback(self, prefix):

        def cb(fraction):
            if self._cancel_event.is_set():
                raise SimulationCancelled()
            try:
                frac = float(fraction)
            except Exception:
                frac = 0.0
            frac = max(0.0, min(1.0, frac))
            percent = frac * 100.0

            def _update():
                self.set_progress(percent)
                self.update_loading_overlay(percent, prefix=prefix)
                self.set_status(f"{prefix}... {int(percent)} %")

            self.master.after(0, _update)

        return cb

    def check_cancelled(self):
        if self._cancel_event.is_set():
            raise SimulationCancelled()

    def run_with_error_handling(self, func, status_text, on_success=None):

        self._cancel_event.clear()

        def worker():
            try:
                self.set_status_threadsafe(status_text)
                self.reset_progress_threadsafe()
                base_text = status_text.replace("...", "")
                self.update_loading_overlay_threadsafe(0.0, prefix=base_text or "Loading")

                func()
                self.set_progress_threadsafe(100.0)
                self.update_loading_overlay_threadsafe(100.0, prefix=base_text or "Loading")
                self.set_status_threadsafe(status_text.replace("...", " finished!"))
                self.master.after(0, self.store_last_session)
                if on_success is not None:
                    self.master.after(0, on_success)
            except SimulationCancelled:
                self.set_status_threadsafe("Cancelled. Previous results were kept.")
                self.reset_progress_threadsafe()
            except Exception as e:
                traceback.print_exc()
                self.set_status_threadsafe("Error.")
                self.reset_progress_threadsafe()
                self.show_error_threadsafe(e)
            finally:
                self.set_ui_busy_threadsafe(False)
                self.hide_loading_overlay_threadsafe()

        self.set_ui_busy(True)
        base_text = status_text.replace("...", "")
        self.show_loading_overlay_threadsafe(base_text if base_text else "Loading")
        threading.Thread(target=worker, daemon=True).start()

    def request_cancel(self):
        self._cancel_event.set()
        self.set_status("Cancelling... (the run stops at its next progress step)")
        if self.overlay_cancel_button is not None:
            try:
                self.overlay_cancel_button.state(["disabled"])
            except tk.TclError:
                pass

    def format_error(self, e):

        if isinstance(e, (ValueError, FileNotFoundError)):
            return str(e)
        return f"Unexpected error: {type(e).__name__}: {e}\n\n(Technical details were printed in the console.)"

    def show_error_threadsafe(self, e):
        def _show():
            messagebox.showerror("Error", self.format_error(e))
        self.master.after(0, _show)

    def run_guarded(self, verify, run):

        try:
            ok = verify()
        except tk.TclError:
            messagebox.showerror("Invalid input", "A numeric field contains text or is empty. Please correct the fields highlighted in red and try again.")
            return False
        if not ok:
            return False
        try:
            run()
        except tk.TclError:
            messagebox.showerror("Invalid input", "A numeric field contains text or is empty. Please correct the fields highlighted in red and try again.")
            return False
        except ValueError as exc:
            messagebox.showerror("Invalid parameters", str(exc))
            return False
        return True

    def clear_frame(self, frame):
        for widget in frame.winfo_children():
            widget.destroy()

    def set_ui_busy(self, busy: bool):
        self._ui_busy = bool(busy)

        INTERACTIVE_TYPES = (
            tk.Button, ttk.Button,
            tk.Entry, ttk.Entry,
            ttk.Combobox,
            tk.Checkbutton, ttk.Checkbutton,
            tk.Radiobutton, ttk.Radiobutton,
            tk.Spinbox,
            ToggleButton,
        )

        def get_state(w):
            if hasattr(w, "instate") and hasattr(w, "state"):
                st = w.state()
                return "disabled" if "disabled" in st else "normal"
            try:
                return str(w.cget("state"))
            except Exception:
                return "normal"

        def set_state(w, s):
            if hasattr(w, "instate") and hasattr(w, "state"):
                if s == "disabled":
                    w.state(["disabled"])
                else:
                    w.state(["!disabled"])
                return
            try:
                w.configure(state=s)
            except Exception:
                pass

        def recurse(widget):
            for child in widget.winfo_children():
                if child in self.keep_enabled_when_busy:
                    continue
                if isinstance(child, INTERACTIVE_TYPES):
                    if busy:
                        if not hasattr(child, "_pre_busy_state"):
                            child._pre_busy_state = get_state(child)
                        set_state(child, "disabled")
                    else:
                        prev = getattr(child, "_pre_busy_state", "normal")
                        set_state(child, prev)
                        if hasattr(child, "_pre_busy_state"):
                            delattr(child, "_pre_busy_state")
                recurse(child)

        recurse(self.master)

        try:
            self.master.configure(cursor="watch" if busy else "")
        except tk.TclError:
            pass

    def set_ui_busy_threadsafe(self, busy: bool):
        self.master.after(0, lambda: self.set_ui_busy(busy))

    def _sync_overlay_to_master(self, event=None):
        if self.overlay is None:
            return
        try:
            self.overlay.deiconify()
            self.overlay.lift(self.master)
        except tk.TclError:
            return
        self.master.update_idletasks()
        w = self.master.winfo_width()
        h = self.master.winfo_height()
        if w <= 1 or h <= 1:
            return
        x = self.master.winfo_rootx()
        y = self.master.winfo_rooty()
        self.overlay.geometry(f"{w}x{h}+{x}+{y}")

    def show_loading_overlay(self, message="Loading"):
        if self.overlay is not None and self.overlay.winfo_exists():
            try:
                self.overlay.lift(self.master)
            except tk.TclError:
                pass
            return

        self.master.update_idletasks()
        x = self.master.winfo_rootx()
        y = self.master.winfo_rooty()
        w = self.master.winfo_width()
        h = self.master.winfo_height()

        overlay = tk.Toplevel(self.master)
        overlay.overrideredirect(True)
        overlay.attributes("-alpha", 0.75)
        overlay.configure(background="#000000")
        overlay.geometry(f"{w}x{h}+{x}+{y}")
        overlay.lift(self.master)
        overlay.transient(self.master)

        frame = tk.Frame(overlay, bg="#000000")
        frame.pack(expand=True, fill="both")

        label = tk.Label(
            frame,
            text=message,
            fg="white",
            bg="#000000",
            font=("Segoe UI", 16, "bold")
        )
        label.pack(pady=10)

        pb_var = tk.DoubleVar(value=0.0)
        pb = ttk.Progressbar(
            frame,
            variable=pb_var,
            maximum=100,
            mode="determinate",
            length=250
        )
        pb.pack(pady=10)

        cancel_button = ttk.Button(frame, text="Cancel", command=self.request_cancel)
        cancel_button.pack(pady=10)
        self.keep_enabled_when_busy = [cancel_button]

        self.overlay = overlay
        self.overlay_cancel_button = cancel_button
        self.overlay_label = label
        self.overlay_progress = pb
        self.overlay_progress_var = pb_var

        overlay.update_idletasks()

    def show_loading_overlay_threadsafe(self, message="Loading"):
        self.master.after(0, lambda: self.show_loading_overlay(message))

    def update_loading_overlay(self, percent, prefix="Loading"):
        if self.overlay is None or not self.overlay.winfo_exists():
            self.show_loading_overlay(prefix)
        try:
            if self.overlay_label is not None:
                self.overlay_label.config(text=f"{prefix}... {int(percent)} %")
            if self.overlay_progress_var is not None:
                self.overlay_progress_var.set(percent)
            self.overlay.lift(self.master)
        except tk.TclError:
            pass

    def update_loading_overlay_threadsafe(self, percent, prefix="Loading"):
        self.master.after(0, lambda: self.update_loading_overlay(percent, prefix))

    def hide_loading_overlay(self):
        if self.overlay is not None:
            try:
                self.overlay.destroy()
            except tk.TclError:
                pass
        self.overlay = None
        self.overlay_label = None
        self.overlay_progress = None
        self.overlay_progress_var = None
        self.overlay_cancel_button = None
        self.keep_enabled_when_busy = []

    def hide_loading_overlay_threadsafe(self):
        self.master.after(0, self.hide_loading_overlay)


    def _watch(self, entry_widget, tk_var, condition):
        def _check(*_):
            try:
                val = tk_var.get()
                valid = bool(condition(val))
            except (tk.TclError, ValueError):
                valid = False
            entry_widget.configure(style="Invalid.TEntry" if not valid else "TEntry")
        tk_var.trace_add("write", _check)
        _check()

    def add_tooltip(self, widget, text):
        ToolTip(widget, text)

    def update_canvas(self, canvas, image):
        width, height = canvas.winfo_width(), canvas.winfo_height()

        arr = np.asarray(image, dtype=float)
        finite = np.isfinite(arr)
        if not finite.any():
            arr = np.zeros_like(arr, dtype=float)
            vmin, vmax = 0.0, 1.0
        else:
            vals = arr[finite]
            p1, p99 = np.percentile(vals, [1, 99])
            if p1 == p99:
                vmin, vmax = vals.min(), vals.max()
                if vmin == vmax:
                    vmin, vmax = 0.0, 1.0
            else:
                vmin, vmax = p1, p99

        arr_clipped = np.clip(arr, vmin, vmax)
        norm = (arr_clipped - vmin) / (vmax - vmin + 1e-9)
        norm = (norm * 255.0).astype(np.uint8)

        image_pil = Image.fromarray(norm)
        h_img, w_img = norm.shape
        scale = min(width / w_img, height / h_img)
        new_w = int(w_img * scale)
        new_h = int(h_img * scale)
        resized_image = image_pil.resize((new_w, new_h), Image.BILINEAR)
        photo = ImageTk.PhotoImage(resized_image)

        canvas.image = photo
        canvas.delete("all")
        x0 = (width - new_w) // 2
        y0 = (height - new_h) // 2
        canvas.create_image(x0, y0, anchor=tk.NW, image=canvas.image)

    def make_stack_viewer(self, parent, title="Stack"):
        box = ttk.LabelFrame(parent, text=title, padding=(6, 6))
        box.grid_rowconfigure(0, weight=1)
        box.grid_columnconfigure(0, weight=1)

        canvas = tk.Canvas(box, highlightthickness=0, bg="#333333")
        canvas.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)

        ctrl = ttk.Frame(box)
        ctrl.grid(row=1, column=0, sticky="ew", padx=5, pady=(0, 5))
        ctrl.grid_columnconfigure(1, weight=1)

        lbl = ttk.Label(ctrl, text="Slice: 0")
        lbl.grid(row=0, column=0, sticky="w")

        slider = ttk.Scale(ctrl, from_=0, to=0, orient="horizontal")
        slider.grid(row=0, column=1, sticky="ew", padx=(8, 0))

        canvas._stack = None
        canvas._idx = tk.IntVar(value=0)
        canvas._lbl = lbl
        canvas._slider = slider

        def _on_slide(v):
            i = int(float(v))
            canvas._idx.set(i)
            canvas._lbl.config(text=f"Slice: {i}")
            self.stack_viewer_redraw(canvas)

        slider.configure(command=_on_slide)

        if not getattr(canvas, "_cfg_bound", False):
            canvas.bind("<Configure>", lambda e: self.stack_viewer_redraw(canvas))
            canvas._cfg_bound = True

        return box, canvas

    def stack_viewer_set_stack(self, canvas, stack):
        arr = np.asarray(stack, dtype=np.float32)
        if arr.ndim == 2:
            arr = arr[np.newaxis, ...]
        canvas._stack = arr
        canvas._idx.set(0)
        n = arr.shape[0]
        canvas._slider.configure(from_=0, to=max(0, n - 1))
        canvas._lbl.config(text="Slice: 0")
        self.stack_viewer_redraw(canvas)

    def stack_viewer_redraw(self, canvas):
        if getattr(canvas, "_stack", None) is None:
            return
        arr = canvas._stack
        i = int(canvas._idx.get())
        i = max(0, min(i, arr.shape[0] - 1))
        self.update_canvas(canvas, arr[i, :, :])