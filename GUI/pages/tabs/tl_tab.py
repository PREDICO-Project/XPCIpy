import os
import json
import io
import zipfile
import datetime
import numpy as np
import tifffile
import tkinter as tk
from tkinter import ttk, messagebox
from tkinter.filedialog import asksaveasfilename, askopenfilename

import src.PCSim.Objects as obj
import src.PCSim.Geometry as geom
import src.PCSim.experiments as exp
import src.PCSim.source as source
import src.PCSim.detector as detector
import src.PCSim.check_Talbot as check_Talbot
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from GUI.ui.styles import keep_only_last_image
from src.PCSim.TL_conf import TL_CONFIG
import src.PCSim.utils as pcsim_utils

from GUI.ui.widgets import Widget as wg
from GUI.ui.widgets import VerticalScrolledFrame as vsf
from GUI.ui.widgets import ToggleButton
from GUI.ui.tooltips import DETECTOR_TYPE_TIP, SENSOR_TIP, CROSSTALK_TIP
from GUI.utils import resource_path, build_run_metadata, write_json

class TLTab:

    def populate_TL_tab(self):

        Grating_OPTIONS = ["Phase pi/2", "Phase pi"]
        Movable_OPTIONS = ["G1", "G2"]

        parameters_frame, self.TL_results_frame = self.create_tab_layout(self.TL_tab)
        self.TL_results_frame.grid_rowconfigure(0, weight=1)
        self.TL_results_frame.grid_columnconfigure(0, weight=1)

        self.initialize_Figure(self.TL_results_frame, (5, 5), 0, 0)

        # Parameters grouped following the physical setup.
        grid = self.add_section(parameters_frame, "tl.grid", "Simulation grid", 0)
        nLabel, tl_n_e = wg.create_label_entry(grid, 'Grid size n (pixels)', 0, 0, textvariable=self.TL_n, padx=20)
        pxLabel, tl_px_e = wg.create_label_entry(grid, 'Grid pixel size (µm)', 1, 0, textvariable=self.TL_pixel_size, padx=20)

        src = self.add_section(parameters_frame, "tl.source", "Source", 1)
        beamShapeLabel, _ = wg.create_label_combobox(src, label_text='Beam shape', row=0, column=0, textvariable=self.TL_BeamShape, names=self.Beam_Shape_OPTIONS, padx=20)
        spectrumLabel, _ = wg.create_label_combobox(src, label_text='Spectrum', row=1, column=0, textvariable=self.TL_Beam_Spectrum, names=self.Beam_Spectrum_OPTIONS, padx=20)
        energyLabel, tl_energy_e = wg.create_label_entry(src, 'Design energy (keV)', row=2, column=0, textvariable=self.TL_beam_energy, padx=20)
        sourceLabel, tl_fwhm_src_e = wg.create_label_entry(src, 'Focal spot FWHM (µm)', 3, 0, textvariable=self.TL_FWHM_source, padx=20)

        gratings = self.add_section(parameters_frame, "tl.gratings", "Interferometer", 2)
        G1PeriodLabel, tl_g1period_e = wg.create_label_entry(gratings, 'G1 period (µm)', 0, 0, textvariable=self.TL_Period_G1, padx=20)
        G1PhaseLabel, _ = wg.create_label_combobox(gratings, label_text='G1 phase shift', row=1, column=0, textvariable=self.TL_G1_Phase, names=Grating_OPTIONS, padx=20)
        multiplesLabel, tl_multiples_e = wg.create_label_entry(gratings, 'Talbot order (multiple)', 2, 0, textvariable=self.TL_TLmultiple, padx=20)
        DSG1Label, tl_dsg1_e = wg.create_label_entry(gratings, 'Source-G1 distance (cm)', 3, 0, textvariable=self.TL_DSO, padx=20)
        DOG1Label, tl_dog1_e = wg.create_label_entry(gratings, 'Object-G1 distance (cm)', 4, 0, textvariable=self.TL_DOG1, padx=20)

        derived = self.add_section(parameters_frame, "tl.derived", "Computed from your setup", 3)
        TalbotDistanceLabel, _ = wg.create_value_row(derived, 'Talbot distance', self.TL_Talbot_distance, 0, unit="cm")
        DG1G1Label, _ = wg.create_value_row(derived, 'G1-G2 distance', self.TL_DOD, 1, unit="cm")
        Magnification, _ = wg.create_value_row(derived, 'Magnification at G2', self.TL_M, 2, fmt="{:.4f}")
        G2PeriodLabel, _ = wg.create_value_row(derived, 'G2 period', self.TL_Period_G2, 3, unit="µm")
        visibility_button = wg.create_button(derived, 'Visibility vs energy...', 4, 0, command=self.RunVisibilityTL)
        self.TL_schematic = self.create_setup_schematic(derived, row=5, mode="tl")

        stepping = self.add_section(parameters_frame, "tl.stepping", "Phase stepping", 4)
        MovableLabel, _ = wg.create_label_combobox(stepping, label_text='Moving grating', row=0, column=0, textvariable=self.TL_MovableGrating, names=Movable_OPTIONS, padx=20)
        NumberStepsLabel, tl_steps_e = wg.create_label_entry(stepping, 'Number of steps', 1, 0, textvariable=self.TL_steps, padx=20)
        StepLenghtLabel, tl_steplength_e = wg.create_label_entry(stepping, 'Step length (µm)', 2, 0, textvariable=self.TL_step_length, padx=20)

        sample = self.add_section(parameters_frame, "tl.sample", "Sample", 5)
        ObjectLabel = ttk.Label(sample, text='Objects')
        ObjectLabel.grid(row=0, column=0, padx=20, pady=5, sticky='w')
        self.TLObjectSummary = ttk.Label(sample, textvariable=self.tl_objects_summary_var, wraplength=260, justify='left')
        self.TLObjectSummary.grid(row=0, column=1, padx=10, pady=5, sticky='ew')
        wg.create_button(sample, 'Manage objects...', 1, 0, command=self.open_params_TL)

        det = self.add_section(parameters_frame, "tl.detector", "Detector", 6)
        ImageOptionLabel, _ = wg.create_label_combobox(det, label_text='Image', row=0, column=0, textvariable=self.TL_image_option, names=self.Image_OPTIONS, padx=20)
        DetectorPXLabel, tl_pxdet_e = wg.create_label_entry(det, 'Detector pixel size (µm)', 1, 0, textvariable=self.TL_detector_pixel_size, padx=20)
        DetectorResolutionLabel, tl_res_e = wg.create_label_entry(det, 'Detector resolution, FWHM (µm)', 2, 0, textvariable=self.TL_resolution, padx=20)
        DetectorTypeLabel, _ = wg.create_label_combobox(det, label_text='Detector type', row=3, column=0, textvariable=self.TL_detector_type, names=self.Detector_TYPES, padx=20)
        ScintillatorLabel, _ = wg.create_label_combobox(det, label_text='Sensor / scintillator material', row=4, column=0, textvariable=self.TL_scintillator, names=self.Scintillator_OPTIONS, padx=20)
        ScintThicknessLabel, tl_scint_e = wg.create_label_entry(det, 'Sensor thickness (µm)', 5, 0, textvariable=self.TL_scintillator_thickness, padx=20)
        CrosstalkBetaLabel, tl_beta_e = wg.create_label_entry(det, 'Crosstalk, adjacent pixel β', 6, 0, textvariable=self.TL_crosstalk_beta, padx=20)
        CrosstalkAlphaLabel, tl_alpha_e = wg.create_label_entry(det, 'Crosstalk, diagonal pixel α', 7, 0, textvariable=self.TL_crosstalk_alpha, padx=20)
        self.TL_detector_type.trace_add("write", lambda *_: self.update_detector_fields(self.TL_detector_type, self.TL_scintillator, self.TL_scintillator_thickness,
                                                                                        tl_res_e, [tl_beta_e, tl_alpha_e]))
        self.update_detector_fields(self.TL_detector_type, self.TL_scintillator, self.TL_scintillator_thickness, tl_res_e, [tl_beta_e, tl_alpha_e])

        post = self.add_section(parameters_frame, "tl.post", "Detector post-processing", 7)
        self.add_detector_post_panel(post, mode="tl", row=0)

        RunBtton = self.add_action_bar(self.TL_tab, self.RunTL, "Start the Talbot-Lau phase-stepping simulation",
                                       save_preset=self.save_preset_TL, load_preset=self.load_preset_TL, zip_var=self.TL_zip_var)

        self._watch(tl_n_e, self.TL_n, lambda v: v > 0)
        self._watch(tl_px_e, self.TL_pixel_size, lambda v: v > 0)
        self._watch(tl_fwhm_src_e, self.TL_FWHM_source, lambda v: v > 0)
        self._watch(tl_energy_e, self.TL_beam_energy, lambda v: v > 0)
        self._watch(tl_dsg1_e, self.TL_DSO, lambda v: v > 0)
        self._watch(tl_dog1_e, self.TL_DOG1, lambda v: v > 0)
        self._watch(tl_multiples_e, self.TL_TLmultiple, lambda v: v > 0)
        self._watch(tl_g1period_e, self.TL_Period_G1, lambda v: v > 0)
        self._watch(tl_steps_e, self.TL_steps, lambda v: v > 0)
        self._watch(tl_steplength_e, self.TL_step_length, lambda v: v > 0)
        self._watch(tl_pxdet_e, self.TL_detector_pixel_size, lambda v: v > 0)
        self._watch(tl_res_e, self.TL_resolution, lambda v: v > 0)
        self._watch(tl_scint_e, self.TL_scintillator_thickness, lambda v: v >= 0)
        self._watch(tl_beta_e, self.TL_crosstalk_beta, lambda v: 0 <= v < 0.25)
        self._watch(tl_alpha_e, self.TL_crosstalk_alpha, lambda v: 0 <= v < 0.25)
        self.add_tooltip(nLabel, "Number of pixels of the simulated wavefront (n x n).")
        self.add_tooltip(pxLabel, "Pixel size of the wavefront grid in micrometers.")
        self.add_tooltip(sourceLabel, "Full Width at Half Maximum (FWHM) of the X-ray source in micrometers.")
        self.add_tooltip(visibility_button, "Simulate the reference scan (no object) for each energy of the spectrum and plot the visibility of the "
                                            "interferometer, with the detector pixel size and spectral response of the Detector section.")
        self.add_tooltip(beamShapeLabel, "Beam geometry: 'Plane' = parallel beam, 'Conical' = diverging cone.")
        self.add_tooltip(spectrumLabel, "Select a spectrum file or 'Monoenergetic' for a single energy.")
        self.add_tooltip(energyLabel, "Design energy of the setup in keV. Used for Talbot distance calculation.")
        self.add_tooltip(DSG1Label, "Distance from the source to the first grating (G1) in centimeters.")
        self.add_tooltip(DOG1Label, "Distance from the object to the first grating (G1) in centimeters.")
        self.add_tooltip(multiplesLabel, "Fractional Talbot distance used for G2 (1 = first fractional Talbot distance, 3 = third...).")
        self.add_tooltip(TalbotDistanceLabel, "Talbot distance (auto-calculated from energy and G1 period). Read-only.")
        self.add_tooltip(Magnification, "Geometric magnification of the G1 pattern at G2, (DSG1 + DG1G2) / DSG1 for a conical beam.")
        self.add_tooltip(DG1G1Label, "Distance between G1 and G2 gratings in centimeters (auto-calculated). Read-only.")
        self.add_tooltip(G1PeriodLabel, "Period of the first grating (G1) in micrometers.")
        self.add_tooltip(G2PeriodLabel, "Period of the second grating (G2) in micrometers (auto-calculated). Read-only.")
        self.add_tooltip(G1PhaseLabel, "Phase shift introduced by the first grating (G1).")
        self.add_tooltip(MovableLabel, "Grating moved during phase stepping. Number of steps x step length should equal its period.")
        self.add_tooltip(NumberStepsLabel, "Number of discrete steps in the phase stepping process.")
        self.add_tooltip(StepLenghtLabel, "Length of each step in micrometers.")
        self.add_tooltip(ObjectLabel, "Open the object manager to define one or more objects, each with its own geometry, material and Object-G1 distance.")
        self.add_tooltip(ImageOptionLabel, "Type of image to simulate: 'Ideal' (perfect detector) or 'Realistic' (with detector effects).")
        self.add_tooltip(DetectorPXLabel, "Pixel size of the detector in micrometers.")
        self.add_tooltip(DetectorResolutionLabel, "Detector resolution specified as Full Width at Half Maximum (FWHM) of the PSF in micrometers.")
        self.add_tooltip(DetectorTypeLabel, DETECTOR_TYPE_TIP)
        self.add_tooltip(ScintillatorLabel, SENSOR_TIP)
        self.add_tooltip(ScintThicknessLabel, "Thickness of the sensor or scintillator in micrometers. Used only when a material is selected.")
        self.add_tooltip(CrosstalkBetaLabel, CROSSTALK_TIP)
        self.add_tooltip(CrosstalkAlphaLabel, CROSSTALK_TIP)

        def _auto_update_TL(*args):
            self.modify_DOD()

        self.TL_DOG1.trace_add("write", lambda *_: self.update_TL_schematic())
        for var in (
            self.TL_DSO,
            self.TL_TLmultiple,
            self.TL_Period_G1,
            self.TL_beam_energy,
            self.TL_BeamShape,
            self.TL_Beam_Spectrum,
            self.TL_G1_Phase,
        ):
            try:
                var.trace_add("write", _auto_update_TL)
            except Exception:
                pass

        self.modify_DOD()

    def RunTL(self):
        """Validate the Talbot-Lau inputs and start the simulation in the background."""
        self.run_guarded(self.verify_physical_values_TL, self._start_TL_run)

    def _build_TL_interferometer(self, preset):
        """
        Source, configuration, geometry and Talbot design of the Talbot-Lau tab (gratings are made later).

        Args:
            preset (dict): parameters of the tab (get_TL_preset).

        Returns:
            tuple: (Source, TL_CONFIG, Geometry with DSD = source-G2 distance, design dict of Geometry.Talbot_design).
        """
        pixel_size = float(preset["pixel_size"])
        Beam_Spectrum = os.path.splitext(preset["Beam_Spectrum"])[0]
        if Beam_Spectrum == 'Monoenergetic':
            Beam_Spectrum = 'Mono'
        design_energy = float(preset["energy"])
        DSG1 = float(preset["DSO"])
        G1_type = {'Phase pi/2': 'phase_pi_2', 'Phase pi': 'phase_pi'}.get(preset["G1_Phase"])
        if G1_type is None:
            raise ValueError(f"Unsupported G1 phase: {preset['G1_Phase']}")

        MySource = source.Source((preset["FWHM_source"], preset["FWHM_source"]), Beam_Spectrum, design_energy, preset["Beam_Shape"], pixel_size)
        configuration = TL_CONFIG(Design_energy=design_energy, G1_Period=float(preset["Period_G1"]), DSG1=DSG1, Movable_Grating=preset["MovableGrating"],
                                  G1_type=G1_type, TL_multiple=preset["TLmultiple"], Number_steps=int(preset["steps"]), Step_length=float(preset["step_length"]),
                                  pixel_size=pixel_size, angle=0, resolution=preset["resolution"], pixel_detector=preset["detector_pixel_size"])
        geometry = geom.Geometry()
        design = geometry.Talbot_design(MySource, configuration)
        geometry.DSD = DSG1 + design["distance"]
        configuration.G2_Period = design["G2_period"]
        return MySource, configuration, geometry, design

    def _make_TL_gratings(self, n, configuration, design):
        """G1 (Si phase grating) and G2 (Au absorption grating, 40 um) of the Talbot-Lau tab."""
        pixel_size, DSG1, design_energy = configuration.pixel_size, configuration.DSG1, design["design_energy"]
        G1 = obj.Grating(n, configuration.G1_Period, 0.5, pixel_size, 'Si', DSG1, grating_type=configuration.G1_type, design_energy=design_energy)
        G2 = obj.Grating(n, design["G2_period"], 0.5, pixel_size, 'Au', DSG1 + design["distance"], 40, grating_type='custom', design_energy=design_energy)
        return G1, G2

    def _start_TL_run(self):
        """Collect inputs and design the interferometer on the main thread, then simulate in a worker."""
        # Every Tk variable is read here: Tkinter is not thread-safe.
        preset = self.get_TL_preset()
        n, pixel_size = int(preset["n"]), float(preset["pixel_size"])
        Beam_Shape = preset["Beam_Shape"]
        MySource, configuration, geometry, design = self._build_TL_interferometer(preset)
        DSG1, Period_G1, G1_type = configuration.DSG1, configuration.G1_Period, configuration.G1_type
        steps, step_length = configuration.Number_steps, configuration.Step_length
        distance, G2Period = design["distance"], design["G2_period"]
        Objects = self._build_tl_objects(n, pixel_size, DSG1)
        earliest_object_dso = float(Objects[0].DSO)
        for current_object in Objects:
            earliest_object_dso = min(earliest_object_dso, float(current_object.DSO))

        # Objects must be between the source and G2, not at G1
        for current_object in Objects:
            dso = float(current_object.DSO)
            if dso <= 0 or dso >= geometry.DSD or abs(dso - DSG1) < 1e-9:
                messagebox.showerror("Invalid Object", "Every object must be between the source and G1 or between G1 and G2, "
                                     "and not in the G1 plane. Check the distances in Manage objects.")
                return

        # Sampling warnings are shown before the (long) run starts.
        self.gui_check_grating_sampling(Period_G1 / pixel_size)
        self.gui_check_grating_sampling(G2Period / pixel_size)
        self.gui_check_phase_stepping(steps, G2Period / pixel_size, step_length / pixel_size)
        # G1-G2 propagation, the distance is divided by M for a conical beam
        M_G1G2 = (DSG1 + distance) / DSG1 if Beam_Shape == "Conical" else 1.0
        self.gui_check_propagation_sampling(n, pixel_size, distance / M_G1G2, MySource.energies)

        G1, G2 = self._make_TL_gratings(n, configuration, design)
        # No noise here: it is added in the Detector post-processing panel
        detector_options = self.detector_options(preset)
        MyDetector = detector.Detector(preset["image_option"], preset["detector_pixel_size"], preset["resolution"], None, pixel_size, **detector_options)
        make_zip = bool(self.TL_zip_var.get())
        progress_cb = self.make_progress_callback("TL simulation")

        conical = Beam_Shape == 'Conical'
        raw_px_um = pixel_size * geometry.calculate_magnification(min(float(G1.DSO), earliest_object_dso), geometry.DSD, conical)
        derived = {"talbot_distance_cm": design["talbot_distance"], "G1_G2_distance_cm": distance, "G2_period_um": G2Period, "magnification_G1_G2": design["M"],
                   "design_energy_keV": design["design_energy"], "source_detector_distance_cm": geometry.DSD, "G1": {"material": "Si", "duty_cycle": 0.5, "type": G1_type,
                   "line_height_um": G1.thickness}, "G2": {"material": "Au", "duty_cycle": 0.5, "line_height_um": 40.0}, "raw_pixel_size_um": raw_px_um,
                   "mean_energy_keV": float(MySource.mean_energy)}
        metadata = build_run_metadata("Talbot-Lau", preset, derived)

        def _run():
            i, ir, i_raw, ir_raw = exp.Experiment_Phase_Stepping(n, MyDetector, MySource, geometry, Objects, G1, G2, configuration, padding=0, progress_cb=progress_cb,
                                                                 return_raw=True, apply_detector=True)
            results = {"raw_i": np.asarray(i_raw, dtype=np.float32), "raw_ir": np.asarray(ir_raw, dtype=np.float32), "i": np.asarray(i, dtype=np.float32),
                       "ir": np.asarray(ir, dtype=np.float32)}

            def update_gui():
                # Results are stored only now, so a cancelled or failed run keeps the previous ones.
                self.TL_raw_i, self.TL_raw_ir = results["raw_i"], results["raw_ir"]
                self.TL_i_display, self.TL_ir_display = results["i"], results["ir"]
                self.TL_raw_px_um = raw_px_um
                self.TL_metadata = metadata
                # Used by the post-processing panel (the a-Se and CsI models need the spectrum)
                self.TL_detector_options = detector_options
                self.TL_spectrum = (MySource.energies, MySource.intensities)
                self._show_TL_results(make_zip)

            self.master.after(0, update_gui)

        self.run_with_error_handling(_run, "Running Talbot-Lau simulation...")

    def RunVisibilityTL(self):
        """Validate the Talbot-Lau inputs and compute the visibility of the interferometer for each energy."""
        self.run_guarded(self.verify_physical_values_TL, self._start_visibility_run)

    def _start_visibility_run(self):
        """Build the interferometer on the main thread and compute the visibility vs energy in a worker."""
        preset = self.get_TL_preset()
        n = int(preset["n"])
        MySource, configuration, geometry, design = self._build_TL_interferometer(preset)
        if float(preset["detector_pixel_size"]) < design["G2_period"]:
            messagebox.showwarning("Visibility vs energy", f"The detector pixel ({preset['detector_pixel_size']:g} µm) is smaller than the G2 period "
                                   f"({design['G2_period']:.3g} µm). Each pixel must contain at least one G2 period to measure the visibility.")
            return
        G1, G2 = self._make_TL_gratings(n, configuration, design)
        MyDetector = detector.Detector("Ideal", preset["detector_pixel_size"], preset["resolution"], None, float(preset["pixel_size"]),
                                       **self.detector_options(preset))
        progress_cb = self.make_progress_callback("Visibility")

        def _run():
            result = check_Talbot.visibility_vs_energy(n, MySource, geometry, G1, G2, configuration, MyDetector, progress_cb=progress_cb)
            self.master.after(0, lambda: self.show_visibility_window(result, design["design_energy"]))

        self.run_with_error_handling(_run, "Computing the visibility for each energy...")

    def show_visibility_window(self, result, design_energy):
        """Window with the visibility of the interferometer for each energy, over the detected spectrum."""
        win = tk.Toplevel(self.master)
        win.title("Interferometer visibility vs energy")
        fig = Figure(figsize=(6.5, 4.2))
        ax = fig.add_subplot(111)
        energies, weights = result["energies"], result["weights"]
        spectrum_axis = ax.twinx()
        spectrum_axis.fill_between(energies, weights / weights.max(), color="gray", alpha=0.25, label="Detected spectrum")
        spectrum_axis.set_ylim(0, 1.05)
        spectrum_axis.set_ylabel("Detected spectrum (normalized)")
        ax.plot(energies, result["visibility"], "o-", color="tab:blue", label="Visibility (one energy)")
        ax.axvline(design_energy, color="tab:red", linestyle="--", label=f"Design energy {design_energy:g} keV")
        ax.set_xlabel("Energy (keV)")
        ax.set_ylabel("Visibility")
        ax.set_ylim(0, 1.05)
        ax.set_zorder(spectrum_axis.get_zorder() + 1) # curve over the spectrum
        ax.patch.set_visible(False)
        ax.legend(loc="lower left", fontsize=8)
        ax.set_title(f"Mean visibility {result['mean_visibility']:.3f}, full spectrum {result['polychromatic_visibility']:.3f}", fontsize=10)
        fig.tight_layout()
        canvas = FigureCanvasTkAgg(fig, master=win)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)
        keep_only_last_image(canvas)
        self.set_status(f"Visibility: mean {result['mean_visibility']:.3f}, full spectrum {result['polychromatic_visibility']:.3f}.")

    def _TL_metadata_for(self, image_kind):
        """Copy of the Talbot-Lau run metadata labelled with the kind of stack being saved."""
        metadata = self.TL_metadata
        if metadata is None:
            return None
        return dict(metadata, image=image_kind)

    def _show_TL_results(self, make_zip=False):
        """Draw the Talbot-Lau results (curve, raw and post-detector stacks, save buttons)."""
        self.clear_frame(self.TL_results_frame)
        curve_f = ttk.Frame(self.TL_results_frame, style="TFrame")
        curve_f.grid(row=0, column=0, columnspan=2, sticky="nsew")
        self.Plot_Modulation_Curve(curve_f, self.TL_i_display, self.TL_ir_display, 0, 0, (3, 3), "Phase Stepping Curve")

        dual = ttk.Frame(self.TL_results_frame, style="TFrame")
        dual.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=5, pady=5)
        dual.grid_rowconfigure(0, weight=1)
        dual.grid_columnconfigure(0, weight=1, uniform="dual")
        dual.grid_columnconfigure(1, weight=1, uniform="dual")

        raw_f = ttk.Frame(dual, style="TFrame")
        post_f = ttk.Frame(dual, style="TFrame")
        raw_f.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
        post_f.grid(row=0, column=1, sticky="nsew", padx=(5, 0))

        raw_f.grid_rowconfigure((0, 1), weight=1)
        raw_f.grid_columnconfigure(0, weight=1)
        post_f.grid_rowconfigure((0, 1), weight=1)
        post_f.grid_columnconfigure(0, weight=1)

        b, self.TL_canvas_raw_obj = self.make_stack_viewer(raw_f, "RAW Object")
        b.grid(row=0, column=0, sticky="nsew")
        b, self.TL_canvas_raw_ref = self.make_stack_viewer(raw_f, "RAW Reference")
        b.grid(row=1, column=0, sticky="nsew")
        b, self.TL_canvas_post_obj = self.make_stack_viewer(post_f, "POST Object")
        b.grid(row=0, column=0, sticky="nsew")
        b, self.TL_canvas_post_ref = self.make_stack_viewer(post_f, "POST Reference")
        b.grid(row=1, column=0, sticky="nsew")

        self.stack_viewer_set_stack(self.TL_canvas_raw_obj, self.TL_raw_i)
        self.stack_viewer_set_stack(self.TL_canvas_raw_ref, self.TL_raw_ir)
        self.stack_viewer_set_stack(self.TL_canvas_post_obj, self.TL_i_display)
        self.stack_viewer_set_stack(self.TL_canvas_post_ref, self.TL_ir_display)

        wg.create_button(raw_f, 'Save Raw Object Stack', 2, 0, command=lambda: self.save_stack_image(self.TL_raw_i, self._TL_metadata_for("raw object stack")))
        wg.create_button(raw_f, 'Save Raw Reference Stack', 3, 0, command=lambda: self.save_stack_image(self.TL_raw_ir, self._TL_metadata_for("raw reference stack")))
        wg.create_button(post_f, 'Save Display Object Stack', 3, 0, command=lambda: self.save_stack_image(self.TL_i_display, self._TL_metadata_for("post-detector object stack")))
        wg.create_button(post_f, 'Save Display Reference Stack', 2, 0, command=lambda: self.save_stack_image(self.TL_ir_display, self._TL_metadata_for("post-detector reference stack")))
        wg.create_button(self.TL_results_frame, 'Send to TLRec', 4, 0, command=lambda: self.send_to_TLREC(self.TL_i_display, self.TL_ir_display))

        if make_zip:
            self.export_TL_zip(self.TL_i_display, self.TL_ir_display)

    def get_TL_config(self):
        """Current Talbot-Lau parameters (kept for backward compatibility, same as the preset)."""
        return self.get_TL_preset()

    def get_TL_preset(self):
        """
        All Talbot-Lau parameters as a JSON-serialisable dict (presets, last session, metadata).

        Returns:
            dict: Parameter name -> value, including the list of objects.
        """
        return {
            "type": "TL_SIM", "n": self.TL_n.get(), "pixel_size": self.TL_pixel_size.get(), "FWHM_source": self.TL_FWHM_source.get(),
            "Beam_Shape": self.TL_BeamShape.get(), "Beam_Spectrum": self.TL_Beam_Spectrum.get(), "energy": self.TL_beam_energy.get(),
            "DSO": self.TL_DSO.get(), "DOG1": self.TL_DOG1.get(), "Period_G1": self.TL_Period_G1.get(), "G1_Phase": self.TL_G1_Phase.get(),
            "TLmultiple": self.TL_TLmultiple.get(), "MovableGrating": self.TL_MovableGrating.get(), "steps": self.TL_steps.get(),
            "step_length": self.TL_step_length.get(), "Object": self.TL_Object.get(), "radius": self.TL_radius.get(),
            "inner_radius": self.TL_inner_radius.get(), "xshift": self.TL_xshift.get(), "yshift": self.TL_yshift.get(), "material": self.TL_material.get(),
            "objects": self.tl_objects_data, "image_option": self.TL_image_option.get(), "detector_pixel_size": self.TL_detector_pixel_size.get(),
            "resolution": self.TL_resolution.get(), "detector_type": self.TL_detector_type.get(), "scintillator": self.TL_scintillator.get(),
            "scintillator_thickness": self.TL_scintillator_thickness.get(), "crosstalk_beta": self.TL_crosstalk_beta.get(),
            "crosstalk_alpha": self.TL_crosstalk_alpha.get(),
        }

    def apply_TL_preset(self, p):
        """
        Set the Talbot-Lau parameters from a preset dict, missing keys keep their current value.

        Args:
            p (dict): Preset as produced by ``get_TL_preset`` (older presets are accepted).
        """
        self._set_from_preset(p, "n", self.TL_n)
        self._set_from_preset(p, "pixel_size", self.TL_pixel_size)
        self._set_from_preset(p, "FWHM_source", self.TL_FWHM_source)
        self._set_from_preset(p, "Beam_Shape", self.TL_BeamShape)
        self._set_from_preset(p, "Beam_Spectrum", self.TL_Beam_Spectrum)
        self._set_from_preset(p, "energy", self.TL_beam_energy, old_key="beam_energy")
        self._set_from_preset(p, "DSO", self.TL_DSO)
        self._set_from_preset(p, "DOG1", self.TL_DOG1)
        self._set_from_preset(p, "Period_G1", self.TL_Period_G1)
        self._set_from_preset(p, "G1_Phase", self.TL_G1_Phase)
        self._set_from_preset(p, "TLmultiple", self.TL_TLmultiple)
        self._set_from_preset(p, "MovableGrating", self.TL_MovableGrating)
        self._set_from_preset(p, "steps", self.TL_steps)
        self._set_from_preset(p, "step_length", self.TL_step_length)
        self._set_from_preset(p, "Object", self.TL_Object)
        self._set_from_preset(p, "radius", self.TL_radius)
        self._set_from_preset(p, "inner_radius", self.TL_inner_radius)
        self._set_from_preset(p, "xshift", self.TL_xshift)
        self._set_from_preset(p, "yshift", self.TL_yshift)
        self._set_from_preset(p, "material", self.TL_material)
        self._set_from_preset(p, "image_option", self.TL_image_option)
        self._set_from_preset(p, "detector_pixel_size", self.TL_detector_pixel_size)
        self._set_from_preset(p, "resolution", self.TL_resolution)
        self._set_from_preset(p, "detector_type", self.TL_detector_type)
        self._set_from_preset(p, "scintillator", self.TL_scintillator)
        self._set_from_preset(p, "scintillator_thickness", self.TL_scintillator_thickness)
        self._set_from_preset(p, "crosstalk_beta", self.TL_crosstalk_beta)
        self._set_from_preset(p, "crosstalk_alpha", self.TL_crosstalk_alpha)

        if "objects" in p:
            self.tl_objects_data = self._normalize_object_specs(p["objects"], mode="tl")
        else:
            self.tl_objects_data = self._normalize_object_specs([self._legacy_tl_object_spec()], mode="tl")
        self._sync_tl_legacy_from_objects()
        self.modify_DOD()

    def save_preset_TL(self):
        """Ask for a file and save the Talbot-Lau parameters as a JSON preset."""
        filename = asksaveasfilename(defaultextension=".json", filetypes=[("JSON files", "*.json")])
        if filename:
            write_json(filename, self.get_TL_preset())
            self.add_recent_preset(filename)
            self.set_status("Preset saved successfully.")

    def load_preset_TL(self):
        """Ask for a JSON preset and load it into the Talbot-Lau tab."""
        filename = askopenfilename(filetypes=[("JSON files", "*.json")])
        if not filename:
            return
        try:
            with open(filename, "r") as f:
                self.apply_TL_preset(json.load(f))
            self.add_recent_preset(filename)
        except Exception as exc:
            messagebox.showerror("Invalid preset", f"The preset could not be loaded:\n{exc}")
            return
        self.set_status("Preset loaded successfully.")

    def export_TL_zip(self, i_stack, ir_stack):
        """Save the object and reference stacks with the full run metadata in a ZIP file."""
        zip_path = asksaveasfilename(defaultextension=".zip", filetypes=[("ZIP archive", "*.zip"), ("All files", "*.*")])
        if not zip_path:
            return

        metadata = self.TL_metadata or build_run_metadata("Talbot-Lau", self.get_TL_preset())

        i_arr = np.asarray(i_stack)
        ir_arr = np.asarray(ir_stack)
        if i_arr.ndim == 2:
            i_arr = i_arr[np.newaxis, ...]
        if ir_arr.ndim == 2:
            ir_arr = ir_arr[np.newaxis, ...]

        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("TL_config.json", json.dumps(metadata, indent=2))

            buf_obj = io.BytesIO()
            tifffile.imwrite(buf_obj, i_arr.astype(np.float32), photometric="minisblack")
            zf.writestr("object_stack.tif", buf_obj.getvalue())

            buf_ref = io.BytesIO()
            tifffile.imwrite(buf_ref, ir_arr.astype(np.float32), photometric="minisblack")
            zf.writestr("reference_stack.tif", buf_ref.getvalue())

            readme_text = ("Talbot-Lau phase-contrast simulation results\n"
                           f"Timestamp: {metadata['timestamp']}\n\n"
                           "Files:\n"
                           "  - TL_config.json: all simulation parameters and derived values (Talbot distance, G2 period, ...)\n"
                           "  - object_stack.tif: phase-stepping stack with object\n"
                           "  - reference_stack.tif: phase-stepping stack without object\n")
            zf.writestr("README.txt", readme_text)
        self.set_status(f"Saved {os.path.basename(zip_path)}.")

    def verify_physical_values_TL(self):
        Period_G1 = self.TL_Period_G1.get()
        Talbot_multiple = self.TL_TLmultiple.get()
        FWHM_source = self.TL_FWHM_source.get()
        energy = self.TL_beam_energy.get()
        n = self.TL_n.get()
        pixel_size = self.TL_pixel_size.get()
        DSG1 = self.TL_DSO.get()
        FWHM_detector = self.TL_resolution.get()
        detector_pixel_size = self.TL_detector_pixel_size.get()

        if Period_G1 <= 0 or energy <= 0 or Talbot_multiple <= 0:
            messagebox.showerror("Invalid Parameters", "Please ensure that Period G1, Energy and Talbot Multiple are positive values.")
            return False
        if FWHM_source <= 0:
            messagebox.showerror("Invalid Parameters", "Please ensure that Source FWHM is a positive value.")
            return False
        if n <= 0:
            messagebox.showerror("Invalid Parameters", "Please ensure that Number of Pixels is a positive value.")
            return False
        if detector_pixel_size <= 0 or FWHM_detector <= 0:
            messagebox.showerror("Invalid Parameters", "Please ensure that Detector Pixel Size and Detector FWHM are positive values.")
            return False
        if pixel_size <= 0:
            messagebox.showerror("Invalid Parameters", "Please ensure that Pixel Size is a positive value.")
            return False
        detector_error = self.check_detector_fields(self.TL_detector_type, self.TL_scintillator, self.TL_scintillator_thickness, self.TL_crosstalk_beta, self.TL_crosstalk_alpha)
        if detector_error is not None:
            messagebox.showerror("Invalid Parameters", detector_error)
            return False
        try:
            self._validate_object_collection(self.tl_objects_data, mode="tl")
        except Exception as exc:
            messagebox.showerror("Invalid Object", str(exc))
            return False
        return True

    def modify_DOD(self, event=None):
        DSO = self.TL_DSO.get()
        Period_G1 = self.TL_Period_G1.get()
        Talbot_multiple = self.TL_TLmultiple.get()
        FWHM_source = self.TL_FWHM_source.get()
        Spectrum = os.path.splitext(self.TL_Beam_Spectrum.get())[0]
        energy = self.TL_beam_energy.get()
        pixel_size = self.TL_pixel_size.get()
        G1_Phase = self.TL_G1_Phase.get()
        Beam_Shape = self.TL_BeamShape.get()

        if Period_G1 <= 0 or energy <= 0 or DSO <= 0 or Talbot_multiple <= 0:
            return

        if Spectrum == 'Monoenergetic':
            Spectrum = 'Mono'

        G1_types = {'Phase pi': 'phase_pi', 'Phase pi/2': 'phase_pi_2'}
        if G1_Phase not in G1_types or Beam_Shape not in ('Conical', 'Plane'):
            return

        # The physics lives in Geometry.Talbot_design, the GUI only displays it.
        Source = source.Source((FWHM_source, FWHM_source), Spectrum, energy, Beam_Shape, pixel_size)
        configuration = TL_CONFIG(Design_energy=energy, G1_Period=Period_G1, DSG1=DSO, G1_type=G1_types[G1_Phase], TL_multiple=Talbot_multiple)
        try:
            design = geom.Geometry().Talbot_design(Source, configuration)
        except ValueError as exc:
            self.TL_Talbot_distance.set(0.0)
            self.TL_Period_G2.set(0.0)
            self.TL_DOD.set(0.0)
            self.TL_M.set(0.0)
            self.set_status(f"Talbot configuration not physically valid: {exc}")
            return

        self.TL_Talbot_distance.set(design['talbot_distance'])
        self.TL_Period_G2.set(design['G2_period'])
        self.TL_DOD.set(design['distance'])
        self.TL_M.set(design['M'])
        self.update_TL_schematic()

    def update_TL_schematic(self):
        """Redraw the sketch of the Talbot-Lau setup from the current (computed) distances."""
        if self.TL_schematic is None:
            return
        try:
            dsg1, dg1g2 = float(self.TL_DSO.get()), float(self.TL_DOD.get())
        except (tk.TclError, ValueError):
            return
        positions = {"Source": 0.0, "G1": dsg1, "G2 + detector": dsg1 + dg1g2}
        # All the objects, before or after G1
        for index, spec in enumerate(self.tl_objects_data):
            dso = self._tl_object_dso(spec, dsg1)
            if 0 < dso < dsg1 + dg1g2:
                name = "Object" if index == 0 else f"Object {index + 1}"
                positions[name] = dso
        self.TL_schematic.update_geometry(positions, self.TL_BeamShape.get() == "Conical")

    def open_params_TL(self):
        self._open_object_manager(mode="tl")


    def gui_check_grating_sampling(self, period_px):
        """Show a dialog with the grating-sampling warnings, if any."""
        messages = pcsim_utils.check_grating_sampling(period_px)
        if messages:
            messagebox.showwarning("Grating Sampling Warning", "\n".join(messages))

    def gui_check_phase_stepping(self, steps, period_px, step_size_px):
        """Show a dialog with the phase-stepping warnings, if any."""
        messages = pcsim_utils.check_phase_stepping(steps, period_px, step_size_px)
        if messages:
            messagebox.showwarning("Phase Stepping Warning", "\n".join(messages))


    def send_to_TLREC(self, i_stack, ir_stack):
        if self.tlrec_gui is None:
            self.set_status("TLRec GUI is not available.")
            return
        self.tab_container.select(self.TLRec_tab)
        self.tlrec_gui.load_from_arrays(i_stack, ir_stack, label="Simulation")
