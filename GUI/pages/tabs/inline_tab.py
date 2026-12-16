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

from GUI.ui.widgets import Widget as wg
from GUI.ui.widgets import VerticalScrolledFrame as vsf
from GUI.ui.widgets import ToggleButton
from GUI.ui.tooltips import DETECTOR_TYPE_TIP, SENSOR_TIP, CROSSTALK_TIP
from GUI.utils import resource_path, build_run_metadata, write_json
from src.PCSim.material import make_material
from src.PCSim.Retrieval import paganin_phase_retrieval


class InlineTab:

    def populate_inline_tab(self):

        parameters_frame, self.i_results_frame = self.create_tab_layout(self.inline_tab)
        self.i_results_frame.grid_rowconfigure(0, weight=1)
        self.i_results_frame.grid_columnconfigure(0, weight=1)

        self.initialize_Figure(self.i_results_frame, (3, 3), 0, 0)


        # Parameters grouped following the physical setup: grid, source, geometry, sample, detector.
        grid = self.add_section(parameters_frame, "inline.grid", "Simulation grid", 0)
        nLabel, i_n_e = wg.create_label_entry(grid, 'Grid size n (pixels)', 0, 0, textvariable=self.i_n, padx=20)
        pxLabel, i_px_e = wg.create_label_entry(grid, 'Grid pixel size (µm)', 1, 0, textvariable=self.i_pixel_size, padx=20)

        src = self.add_section(parameters_frame, "inline.source", "Source", 1)
        self.BeamShapeLabel, _ = wg.create_label_combobox(src, label_text='Beam shape', row=0, column=0, textvariable=self.i_Beam_Shape, names=self.Beam_Shape_OPTIONS, padx=20)
        self.BeamSpectrumLabel, _ = wg.create_label_combobox(src, label_text='Spectrum', row=1, column=0, textvariable=self.i_Beam_Spectrum, names=self.Beam_Spectrum_OPTIONS, padx=20)
        self.BeamEnergyL, i_energy_e = wg.create_label_entry(src, 'Energy (keV)', row=2, column=0, textvariable=self.i_beam_energy, padx=20)
        self.FWHMSouLabel, i_fwhm_src_e = wg.create_label_entry(src, 'Focal spot FWHM (µm)', 3, 0, textvariable=self.i_FWHM_source, padx=20)

        geo = self.add_section(parameters_frame, "inline.geometry", "Geometry", 2)
        self.DSOLabel, i_dso_e = wg.create_label_entry(geo, 'Source-object distance (cm)', 0, 0, textvariable=self.i_DSO, padx=20)
        DODLabel, i_dod_e = wg.create_label_entry(geo, 'Object-detector distance (cm)', 1, 0, textvariable=self.i_DOD, padx=20)
        mLabel, _ = wg.create_value_row(geo, 'Magnification', self.i_M, 2, fmt="{:.3f}")
        fresnelLabel, _ = wg.create_value_row(geo, 'Fresnel number (grid pixel)', self.i_fresnel, 3, fmt="{:.3g}")
        self.inline_schematic = self.create_setup_schematic(geo, row=4, mode="inline")

        sample = self.add_section(parameters_frame, "inline.sample", "Sample", 3)
        self.ObjectLabel = ttk.Label(sample, text='Objects')
        self.ObjectLabel.grid(row=0, column=0, padx=20, pady=5, sticky='w')
        self.ObjectSummary = ttk.Label(sample, textvariable=self.inline_objects_summary_var, wraplength=260, justify='left')
        self.ObjectSummary.grid(row=0, column=1, padx=10, pady=5, sticky='ew')
        manage = wg.create_button(sample, 'Manage objects...', 1, 0, command=self.open_params)

        det = self.add_section(parameters_frame, "inline.detector", "Detector", 4)
        self.DetectorL, _ = wg.create_label_combobox(det, label_text='Image', row=0, column=0, textvariable=self.i_image_option, names=self.Image_OPTIONS, padx=20)
        self.PixelDetectorL, i_pxdet_e = wg.create_label_entry(det, 'Detector pixel size (µm)', 1, 0, textvariable=self.i_detector_pixel_size, padx=20)
        self.ResolutionL, i_fwhm_det_e = wg.create_label_entry(det, 'Detector resolution, FWHM (µm)', 2, 0, textvariable=self.i_FWHM_detector, padx=20)
        self.DetectorTypeL, _ = wg.create_label_combobox(det, label_text='Detector type', row=3, column=0, textvariable=self.i_detector_type, names=self.Detector_TYPES, padx=20)
        self.ScintillatorL, _ = wg.create_label_combobox(det, label_text='Sensor / scintillator material', row=4, column=0, textvariable=self.i_scintillator, names=self.Scintillator_OPTIONS, padx=20)
        self.ScintThicknessL, i_scint_e = wg.create_label_entry(det, 'Sensor thickness (µm)', 5, 0, textvariable=self.i_scintillator_thickness, padx=20)
        CrosstalkBetaL, i_beta_e = wg.create_label_entry(det, 'Crosstalk, adjacent pixel β', 6, 0, textvariable=self.i_crosstalk_beta, padx=20)
        CrosstalkAlphaL, i_alpha_e = wg.create_label_entry(det, 'Crosstalk, diagonal pixel α', 7, 0, textvariable=self.i_crosstalk_alpha, padx=20)
        self.i_detector_type.trace_add("write", lambda *_: self.update_detector_fields(self.i_detector_type, self.i_scintillator, self.i_scintillator_thickness,
                                                                                       i_fwhm_det_e, [i_beta_e, i_alpha_e]))
        self.update_detector_fields(self.i_detector_type, self.i_scintillator, self.i_scintillator_thickness, i_fwhm_det_e, [i_beta_e, i_alpha_e])

        post = self.add_section(parameters_frame, "inline.post", "Detector post-processing", 5)
        self.add_detector_post_panel(post, mode="inline", row=0)

        self.RunButton = self.add_action_bar(self.inline_tab, self.RunInline, "Start the propagation-based (inline) simulation",
                                             save_preset=self.save_preset_Inline, load_preset=self.load_preset_Inline, zip_var=self.i_zip_var)

        # Derived values shown in the Geometry section (computed by src.PCSim.Geometry, not here).
        for var in (self.i_DSO, self.i_DOD, self.i_Beam_Shape, self.i_pixel_size, self.i_beam_energy):
            var.trace_add("write", lambda *_: self.update_inline_derived())
        self.update_inline_derived()

        self._watch(i_n_e, self.i_n, lambda v: v > 0)
        self._watch(i_px_e, self.i_pixel_size, lambda v: v > 0)
        self._watch(i_dod_e, self.i_DOD, lambda v: v > 0)
        self._watch(i_dso_e, self.i_DSO, lambda v: v > 0)
        self._watch(i_fwhm_src_e, self.i_FWHM_source, lambda v: v > 0)
        self._watch(i_energy_e, self.i_beam_energy, lambda v: v > 0)
        self._watch(i_pxdet_e, self.i_detector_pixel_size, lambda v: v > 0)
        self._watch(i_fwhm_det_e, self.i_FWHM_detector, lambda v: v > 0)
        self._watch(i_scint_e, self.i_scintillator_thickness, lambda v: v >= 0)
        self._watch(i_beta_e, self.i_crosstalk_beta, lambda v: 0 <= v < 0.25)
        self._watch(i_alpha_e, self.i_crosstalk_alpha, lambda v: 0 <= v < 0.25)
        self.add_tooltip(nLabel, "Number of pixels of the simulated wavefront (n x n).")
        self.add_tooltip(pxLabel, "Pixel size of the wavefront grid in micrometers. It must resolve the finest object details and fringes.")
        self.add_tooltip(DODLabel, "Distance from the object to the detector in centimeters (propagation distance).")
        self.add_tooltip(self.BeamShapeLabel, "Beam geometry: 'Plane' = parallel beam, 'Conical' = diverging cone (magnifies the image).")
        self.add_tooltip(self.BeamSpectrumLabel, "Select a spectrum file or 'Monoenergetic' for a single energy.")
        self.add_tooltip(self.DSOLabel, "Distance from the source to the object in centimeters.")
        self.add_tooltip(self.FWHMSouLabel, "Full Width at Half Maximum (FWHM) of the source focal spot in micrometers. It blurs the image by FWHM·(M − 1).")
        self.add_tooltip(self.BeamEnergyL, "Beam energy in keV for a monoenergetic beam, with a spectrum file it is only used to initialise the source.")
        self.add_tooltip(mLabel, "Geometric magnification M = (DSO + DOD) / DSO for a conical beam, 1 for a plane beam.")
        self.add_tooltip(fresnelLabel, "Fresnel number of one grid pixel at the detector distance, N_F = p² / (λ z). Values ≪ 1 mean strong edge fringes.")
        self.add_tooltip(self.ObjectLabel, "Objects in the beam. Open Manage objects to add spheres, cylinders, wedges, slits... each with its material.")
        self.add_tooltip(manage, "Add, edit or remove the objects of the sample.")
        self.add_tooltip(self.DetectorL, "Type of image to simulate: 'Ideal' (perfect detector) or 'Realistic' (with detector effects).")
        self.add_tooltip(self.PixelDetectorL, "Pixel size of the detector in micrometers.")
        self.add_tooltip(self.ResolutionL, "Detector resolution specified as Full Width at Half Maximum (FWHM) in micrometers.")
        self.add_tooltip(self.DetectorTypeL, DETECTOR_TYPE_TIP)
        self.add_tooltip(self.ScintillatorL, SENSOR_TIP)
        self.add_tooltip(self.ScintThicknessL, "Thickness of the sensor or scintillator in micrometers. Used only when a material is selected.")
        self.add_tooltip(CrosstalkBetaL, CROSSTALK_TIP)
        self.add_tooltip(CrosstalkAlphaL, CROSSTALK_TIP)

    def update_inline_derived(self):
        """Refresh the magnification, Fresnel number and setup sketch of the Inline tab."""
        try:
            dso, dod = float(self.i_DSO.get()), float(self.i_DOD.get())
            conical = self.i_Beam_Shape.get() == "Conical"
            geometry = geom.Geometry()
            self.i_M.set(geometry.calculate_magnification(dso, dso + dod, conical))
            self.i_fresnel.set(geometry.calculate_Fresnel_number(dod, float(self.i_pixel_size.get()), float(self.i_beam_energy.get())))
        except (tk.TclError, ValueError, ZeroDivisionError):
            self.i_M.set(0.0)
            self.i_fresnel.set(0.0)
            return
        if self.inline_schematic is not None:
            self.inline_schematic.update_geometry({"Source": 0.0, "Object": dso, "Detector": dso + dod}, conical)

    def RunInline(self):
        """Validate the Inline inputs and start the simulation in the background."""
        self.run_guarded(self.verify_physical_values_inline, self._start_inline_run)

    def _start_inline_run(self):
        """Collect all inputs on the main thread, then run the simulation in a worker thread."""
        
        preset = self.get_inline_preset()
        n, pixel_size = int(preset["n"]), float(preset["pixel_size"])
        DSO, DOD = float(preset["DSO"]), float(preset["DOD"])
        Beam_Shape = preset["Beam_Shape"]
        Beam_Spectrum = os.path.splitext(preset["Beam_Spectrum"])[0]
        if Beam_Spectrum == 'Monoenergetic':
            Beam_Spectrum = 'Mono'
        Sample = self._build_inline_objects(n, pixel_size)
        make_zip = bool(self.i_zip_var.get())
        progress_cb = self.make_progress_callback("Inline simulation")
        MySource = source.Source((preset["FWHM_source"], preset["FWHM_source"]), Beam_Spectrum, preset["energy"], Beam_Shape, pixel_size)
        # Object-detector propagation, the distance is divided by M for a conical beam
        M = (DSO + DOD) / DSO if Beam_Shape == "Conical" else 1.0
        self.gui_check_propagation_sampling(n, pixel_size, DOD / M, MySource.energies)
        detector_options = self.detector_options(preset)

        def _run():
            # No noise here: it is added in the Detector post-processing panel
            MyDetector = detector.Detector(preset["image_option"], preset["detector_pixel_size"], preset["FWHM_detector"], None, pixel_size, **detector_options)
            MyGeometry = geom.Geometry(DSO + DOD)
            Intensity, Intensity_raw = exp.Experiment_Inline(n, MyGeometry, MySource, MyDetector, Sample, progress_cb=progress_cb, return_raw=True, apply_detector=True)

            conical = Beam_Shape == 'Conical'
            # Magnification is measured from the first object (closest to the source).
            z_object = float(Sample[0].DSO)
            for current_object in Sample:
                z_object = min(z_object, float(current_object.DSO))
            magnification = MyGeometry.calculate_magnification(z_object, MyGeometry.DSD, conical)
            raw = np.asarray(Intensity_raw, dtype=np.float32)
            display = np.asarray(Intensity, dtype=np.float32)
            derived = {"source_detector_distance_cm": MyGeometry.DSD, "first_object_distance_cm": z_object, "magnification": magnification,
                       "raw_pixel_size_um": float(pixel_size) * magnification, "mean_energy_keV": float(MySource.mean_energy),
                       "detector_pixel_size_um": float(preset["detector_pixel_size"])}
            metadata = build_run_metadata("Inline", preset, derived)

            def update_gui():

                self.inline_raw_intensity = raw
                self.inline_display_intensity = display
                self.inline_raw_px_um = derived["raw_pixel_size_um"]
                self.inline_metadata = metadata
                # Used by the post-processing panel (the a-Se and CsI models need the spectrum)
                self.inline_detector_options = detector_options
                self.inline_spectrum = (MySource.energies, MySource.intensities)

                self.clear_frame(self.i_results_frame)
                dual = ttk.Frame(self.i_results_frame, style="TFrame")
                dual.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)

                self.i_results_frame.grid_rowconfigure(0, weight=1)
                self.i_results_frame.grid_columnconfigure(0, weight=1)

                dual.grid_rowconfigure(0, weight=1)
                dual.grid_columnconfigure(0, weight=1, uniform="dual")
                dual.grid_columnconfigure(1, weight=1, uniform="dual")

                raw_f = ttk.Frame(dual, style="TFrame")
                post_f = ttk.Frame(dual, style="TFrame")
                raw_f.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
                post_f.grid(row=0, column=1, sticky="nsew", padx=(5, 0))

                self.inline_raw_frame = raw_f
                self.inline_post_frame = post_f
    
                self.Plot_Figure(raw_f, self.inline_raw_intensity, 0, 0, (3, 3), "RAW (Pre-detector)", pixel_size_um=self.inline_raw_px_um)
                self.Plot_Figure(post_f, self.inline_display_intensity, 0, 0, (3, 3), "Post-Processing", pixel_size_um=self._inline_display_px_um)

                wg.create_button(raw_f, 'Save Raw Image', 1, 0, command=lambda: self.save_image(self.inline_raw_intensity, self._inline_metadata_for("raw")))
                wg.create_button(post_f, 'Save Post-Processed Image', 1, 0, command=lambda: self.save_image(self.inline_display_intensity, self._inline_metadata_for("post-detector")))
                paganin_button = wg.create_button(self.i_results_frame, 'Phase retrieval (Paganin)', 1, 0, command=self.open_paganin_dialog)
                self.add_tooltip(paganin_button, "Single-material phase retrieval (Paganin / TIE-Hom): recovers the projected thickness from this image.")

                if make_zip:
                    self.export_inline_zip(self.inline_display_intensity)

            self.master.after(0, update_gui)

        self.run_with_error_handling(_run, "Running Inline simulation...")

    def _inline_metadata_for(self, image_kind):
        """Copy of the Inline run metadata labelled with the kind of image being saved."""
        metadata = self.inline_metadata
        if metadata is None:
            return None
        return dict(metadata, image=image_kind)

    def get_inline_config(self):
        """Current Inline parameters (kept for backward compatibility, same as the preset)."""
        return self.get_inline_preset()

    def get_inline_preset(self):
        """
        All Inline-tab parameters as a JSON-serialisable dict (presets, last session, metadata).

        Returns:
            dict: Parameter name -> value, including the list of objects.
        """
        primary_object = self.inline_objects_data[0] if self.inline_objects_data else {}
        return {
            "type": "Inline_SIM", "n": self.i_n.get(), "pixel_size": self.i_pixel_size.get(), "FWHM_source": self.i_FWHM_source.get(),
            "Beam_Shape": self.i_Beam_Shape.get(), "Beam_Spectrum": self.i_Beam_Spectrum.get(), "energy": self.i_beam_energy.get(),
            "DSO": self.i_DSO.get(), "DOD": self.i_DOD.get(), "Object": self.i_Object.get(), "outer_radius": self.i_outer_radius.get(),
            "width": primary_object.get("width", self.i_outer_radius.get()), "thickness": primary_object.get("thickness", self.i_outer_radius.get()),
            "material": self.i_material.get(), "objects": self.inline_objects_data, "image_option": self.i_image_option.get(),
            "resolution": self.i_resolution.get(), "inner_radius": self.i_inner_radius.get(), "xshift": self.i_xshift.get(),
            "yshift": self.i_yshift.get(), "orientation": self.i_orientation.get(), "FWHM_detector": self.i_FWHM_detector.get(),
            "detector_pixel_size": self.i_detector_pixel_size.get(), "detector_type": self.i_detector_type.get(),
            "scintillator": self.i_scintillator.get(), "scintillator_thickness": self.i_scintillator_thickness.get(),
            "crosstalk_beta": self.i_crosstalk_beta.get(), "crosstalk_alpha": self.i_crosstalk_alpha.get(),
        }

    def apply_inline_preset(self, p):
        """
        Set the Inline-tab parameters from a preset dict, missing keys keep their current value.

        Args:
            p (dict): Preset as produced by ``get_inline_preset`` (older presets are accepted).
        """
        self._set_from_preset(p, "n", self.i_n)
        self._set_from_preset(p, "pixel_size", self.i_pixel_size)
        self._set_from_preset(p, "FWHM_source", self.i_FWHM_source)
        self._set_from_preset(p, "Beam_Shape", self.i_Beam_Shape)
        self._set_from_preset(p, "Beam_Spectrum", self.i_Beam_Spectrum)
        self._set_from_preset(p, "energy", self.i_beam_energy, old_key="beam_energy")
        self._set_from_preset(p, "DSO", self.i_DSO)
        self._set_from_preset(p, "DOD", self.i_DOD)
        self._set_from_preset(p, "Object", self.i_Object)
        self._set_from_preset(p, "outer_radius", self.i_outer_radius, old_key="radius")
        self._set_from_preset(p, "material", self.i_material)
        self._set_from_preset(p, "image_option", self.i_image_option)
        self._set_from_preset(p, "resolution", self.i_resolution)
        self._set_from_preset(p, "inner_radius", self.i_inner_radius)
        self._set_from_preset(p, "xshift", self.i_xshift)
        self._set_from_preset(p, "yshift", self.i_yshift)
        self._set_from_preset(p, "orientation", self.i_orientation)
        self._set_from_preset(p, "FWHM_detector", self.i_FWHM_detector)
        self._set_from_preset(p, "detector_pixel_size", self.i_detector_pixel_size)
        self._set_from_preset(p, "detector_type", self.i_detector_type)
        self._set_from_preset(p, "scintillator", self.i_scintillator)
        self._set_from_preset(p, "scintillator_thickness", self.i_scintillator_thickness)
        self._set_from_preset(p, "crosstalk_beta", self.i_crosstalk_beta)
        self._set_from_preset(p, "crosstalk_alpha", self.i_crosstalk_alpha)

        if "objects" in p:
            self.inline_objects_data = self._normalize_object_specs(p["objects"], mode="inline")
        else:
            self.inline_objects_data = self._normalize_object_specs([self._legacy_inline_object_spec()], mode="inline")
        self._sync_inline_legacy_from_objects()

    def save_preset_Inline(self):
        """Ask for a file and save the Inline parameters as a JSON preset."""
        filename = asksaveasfilename(defaultextension=".json", filetypes=[("JSON files", "*.json")])
        if filename:
            write_json(filename, self.get_inline_preset())
            self.add_recent_preset(filename)
            self.set_status("Preset saved successfully.")

    def load_preset_Inline(self):
        """Ask for a JSON preset and load it into the Inline tab."""
        filename = askopenfilename(filetypes=[("JSON files", "*.json")])
        if not filename:
            return
        try:
            with open(filename, "r") as f:
                self.apply_inline_preset(json.load(f))
        except Exception as exc:
            messagebox.showerror("Invalid preset", f"The preset could not be loaded:\n{exc}")
            return
        self.add_recent_preset(filename)
        self.set_status("Preset loaded successfully.")

    def export_inline_zip(self, intensity_array):
        """Save raw and post-detector images together with the full run metadata in a ZIP file."""
        zip_path = asksaveasfilename(defaultextension=".zip", filetypes=[("ZIP archive", "*.zip"), ("All files", "*.*")])
        if not zip_path:
            return

        metadata = self.inline_metadata or build_run_metadata("Inline", self.get_inline_preset())
        images = {"intensity.tif": intensity_array}
        if self.inline_raw_intensity is not None:
            images["intensity_raw.tif"] = self.inline_raw_intensity

        readme = ("XPCIpy Inline Simulation\n"
                  f"Timestamp: {metadata['timestamp']}\n\n"
                  "This ZIP contains:\n"
                  "- inline_config.json -> all simulation parameters and derived values\n"
                  "- intensity.tif -> post-detector intensity image\n"
                  "- intensity_raw.tif -> intensity before the detector model\n")

        with zipfile.ZipFile(zip_path, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("inline_config.json", json.dumps(metadata, indent=2))
            zf.writestr("README.txt", readme)
            for name, image in images.items():
                buffer = io.BytesIO()
                tifffile.imwrite(buffer, np.asarray(image).astype(np.float32))
                zf.writestr(name, buffer.getvalue())
        self.set_status(f"Saved {os.path.basename(zip_path)}.")

    def open_paganin_dialog(self):
        """Dialog to run single-material Paganin phase retrieval on the last Inline result."""
        if self.inline_metadata is None:
            messagebox.showwarning("No data", "Run an Inline simulation first.")
            return

        derived = self.inline_metadata["derived"]
        first_material = os.path.splitext(str(self.inline_objects_data[0].get("material", self._default_material_name())))[0] if self.inline_objects_data else "Water"
        materials = []
        for file_name in self.material_file_options:
            materials.append(os.path.splitext(file_name)[0])  # file name without '.txt'
        materials.sort()

        win = tk.Toplevel(self.master)
        win.title("Phase retrieval (Paganin)")
        win.transient(self.master)
        frame = ttk.Frame(win, padding=10, style="TFrame")
        frame.grid(row=0, column=0, sticky="nsew")

        material_var = tk.StringVar(value=first_material)
        energy_var = tk.DoubleVar(value=round(float(derived["mean_energy_keV"]), 3))
        image_var = tk.StringVar(value="Post-detector")

        material_label, _ = wg.create_label_combobox(frame, label_text="Material of the object", row=0, column=0, textvariable=material_var, names=materials)
        energy_label, _ = wg.create_label_entry(frame, "Energy (keV)", 1, 0, textvariable=energy_var, padx=10)
        image_label, _ = wg.create_label_combobox(frame, label_text="Image", row=2, column=0, textvariable=image_var, names=["Post-detector", "Raw"])
        self.add_tooltip(material_label, "Paganin assumes a single material: its delta/beta ratio sets the strength of the filter.")
        self.add_tooltip(energy_label, "Energy used for delta, beta and the wavelength. Default: mean energy of the spectrum.")
        self.add_tooltip(image_label, "Image to process. 'Raw' is the intensity before the detector model.")

        wg.create_button(frame, "Run", 3, 0, command=lambda: self._run_paganin(win, material_var.get(), energy_var, image_var.get(), derived))
        wg.create_button(frame, "Close", 3, 1, command=win.destroy)

    def _run_paganin(self, win, material, energy_var, image_choice, derived):
        """
        Run the Paganin retrieval chosen in the dialog and show the thickness map.

        Args:
            win (tk.Toplevel): The dialog (closed when the retrieval succeeds).
            material (str): Material of the object.
            energy_var (tk.DoubleVar): Energy field of the dialog (keV).
            image_choice (str): 'Raw' or 'Post-detector'.
            derived (dict): Derived values of the last Inline run (distances, magnification, pixel size).
        """
        try:
            energy = float(energy_var.get())
        except tk.TclError:
            messagebox.showerror("Invalid input", "Energy must be a number (keV).", parent=win)
            return
        if energy <= 0:
            messagebox.showerror("Invalid input", "Energy must be > 0 keV.", parent=win)
            return

        if image_choice == "Raw":
            image = self.inline_raw_intensity
            pixel_um = derived["raw_pixel_size_um"]
        else:
            image = self.inline_display_intensity
            pixel_um = self._inline_post_pixel_size_um(image)

        try:
            n_complex = make_material(material, energy)
            delta = float(n_complex.real)
            beta = float(-n_complex.imag)
            distance_cm = derived["source_detector_distance_cm"] - derived["first_object_distance_cm"]
            flat_field = np.ones_like(image)
            _, thickness = paganin_phase_retrieval(image, flat_field, pixel_size_um=pixel_um, distance_cm=distance_cm, energy_keV=energy,
                                                   delta=delta, beta=beta, magnification=derived["magnification"])
        except (ValueError, FileNotFoundError) as exc:
            messagebox.showerror("Paganin retrieval failed", str(exc), parent=win)
            return

        settings = {"material": material, "energy_keV": energy, "image": image_choice, "pixel_size_um": pixel_um}
        self._show_paganin_result(np.asarray(thickness, dtype=np.float32), settings)
        win.destroy()

    def _inline_display_px_um(self):
        """Pixel size (µm, detector plane) of the displayed post-detector image, or None if unknown."""
        try:
            return self._inline_post_pixel_size_um(self.inline_display_intensity)
        except (AttributeError, TypeError, ValueError, IndexError):
            return None

    def _inline_post_pixel_size_um(self, image):
        """Pixel size (µm) of the post-detector Inline image, from its size relative to the raw image."""
        raw = self.inline_raw_intensity
        return float(self.inline_raw_px_um) * raw.shape[1] / image.shape[1]

    def _show_paganin_result(self, thickness, settings):
        """Display a Paganin thickness map in its own window with a save button."""
        metadata = dict(self.inline_metadata, image="Paganin thickness (um)", paganin=settings)
        win = tk.Toplevel(self.master)
        win.title("Paganin retrieval: projected thickness (µm)")
        frame = ttk.Frame(win, padding=5, style="TFrame")
        frame.grid(row=0, column=0, sticky="nsew")
        win.grid_rowconfigure(0, weight=1)
        win.grid_columnconfigure(0, weight=1)
        self.Plot_Figure(frame, thickness, 0, 0, (4, 4), f"Projected thickness (µm), {settings['material']} at {settings['energy_keV']:g} keV", pixel_size_um=settings.get("pixel_size_um"))
        wg.create_button(frame, "Save thickness map", 1, 0, command=lambda: self.save_image(thickness, metadata))
        self.set_status(f"Paganin retrieval done: max thickness {float(np.max(thickness)):.3g} µm.")

    def verify_physical_values_inline(self):
        n = self.i_n.get()
        DSO = self.i_DSO.get()
        DOD = self.i_DOD.get()
        pixel_size = self.i_pixel_size.get()
        FWHM_source = self.i_FWHM_source.get()
        FWHM_detector = self.i_FWHM_detector.get()
        detector_pixel_size = self.i_detector_pixel_size.get()

        if n <= 0:
            messagebox.showerror("Invalid Parameters", "Please ensure that Number of Pixels is a positive value.")
            return False
        if DSO <= 0 or DOD <= 0:
            messagebox.showerror("Invalid Parameters", "Please ensure that DSO and DOD are positive values.")
            return False
        if pixel_size <= 0:
            messagebox.showerror("Invalid Parameters", "Please ensure that Pixel Size is a positive value.")
            return False
        if FWHM_source <= 0:
            messagebox.showerror("Invalid Parameters", "Please ensure that Source FWHM is a positive value.")
            return False
        if detector_pixel_size <= 0 or FWHM_detector <= 0:
            messagebox.showerror("Invalid Parameters", "Please ensure that Detector Pixel Size and Detector FWHM are positive values.")
            return False
        detector_error = self.check_detector_fields(self.i_detector_type, self.i_scintillator, self.i_scintillator_thickness, self.i_crosstalk_beta, self.i_crosstalk_alpha)
        if detector_error is not None:
            messagebox.showerror("Invalid Parameters", detector_error)
            return False
        try:
            self._validate_object_collection(self.inline_objects_data, mode="inline")
        except Exception as exc:
            messagebox.showerror("Invalid Object", str(exc))
            return False
        return True

    def open_params(self):
        self._open_object_manager(mode="inline")
