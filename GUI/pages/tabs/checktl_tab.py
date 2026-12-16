import os
import tkinter as tk
from tkinter import ttk, messagebox

import numpy as np
from matplotlib import rcParams
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

import src.PCSim.source as source
import src.PCSim.check_Talbot as check_Talbot
import src.PCSim.Geometry as geom

from GUI.ui.widgets import Widget as wg
from GUI.ui.styles import keep_only_last_image
from GUI.ui.widgets import VerticalScrolledFrame as vsf
from GUI.text import check_TL_text
from GUI.utils import build_run_metadata
from GUI.pages.analysis_window import enable_image_analysis


class CheckTLTab:

    def populate_checkTL_tab(self):

        parameters_frame, self.c_results_frame = self.create_tab_layout(self.check_TL_tab)
        Grating_OPTIONS = ["Custom", "Phase pi/2", "Phase pi"]
        parameters_frame.bind("<Button-1>", self.modify_TL_dist)

        self.initialize_Figure(self.c_results_frame, (3, 3), 0, 0)

        grid = self.add_section(parameters_frame, "carpet.grid", "Simulation grid", 0)
        nLabel, c_n_e = wg.create_label_entry(grid, 'Grid size n (pixels)', 0, 0, textvariable=self.c_n, padx=20)
        pxLabel, c_px_e = wg.create_label_entry(grid, 'Grid pixel size (µm)', 1, 0, textvariable=self.c_pixel_size, padx=20)

        src = self.add_section(parameters_frame, "carpet.source", "Source", 1)
        EnergyL, c_energy_e = wg.create_label_entry(src, 'Design energy (keV)', 0, 0, textvariable=self.c_energy, padx=20)
        FWHMSouLabel, c_fwhm_src_e = wg.create_label_entry(src, 'Focal spot FWHM (µm)', 1, 0, textvariable=self.c_FWHM_source, padx=20)

        grating = self.add_section(parameters_frame, "carpet.grating", "Grating", 2)
        gratigL, _ = wg.create_label_combobox(grating, label_text='Grating type', row=0, column=0, textvariable=self.c_grating_def, names=Grating_OPTIONS, padx=20)
        PeriodL, c_period_e = wg.create_label_entry(grating, 'Period (µm)', 1, 0, textvariable=self.c_period, padx=20)
        DCL, c_dc_e = wg.create_label_entry(grating, 'Duty cycle (0-1)', 2, 0, textvariable=self.c_DC, padx=20)
        materialL, _ = wg.create_label_entry(grating, 'Bar material (custom only)', 3, 0, textvariable=self.c_material, padx=20)
        barHeightL, c_barheight_e = wg.create_label_entry(grating, 'Bar height (µm, custom only)', 4, 0, textvariable=self.c_bar_height, padx=20)

        carpet = self.add_section(parameters_frame, "carpet.range", "Carpet", 3)
        multiplesL, c_multiples_e = wg.create_label_entry(carpet, 'Maximum distance (Talbot distances)', 0, 0, textvariable=self.c_multiple, padx=20)
        iterationsL, c_iter_e = wg.create_label_entry(carpet, 'Number of distances', 1, 0, textvariable=self.c_iterations, padx=20)
        talbotL, _ = wg.create_value_row(carpet, 'Talbot distance', self.c_Talbot_distance, 2, unit="cm")
        self.add_tooltip(talbotL, "Fractional Talbot distance of the selected grating type (computed by src.PCSim.Geometry).")

        self.RunButton = self.add_action_bar(self.check_TL_tab, self.RunCheckTL, "Compute the Talbot carpet behind the grating")

        self._watch(c_n_e, self.c_n, lambda v: v > 0)
        self._watch(c_px_e, self.c_pixel_size, lambda v: v > 0)
        self._watch(c_fwhm_src_e, self.c_FWHM_source, lambda v: v > 0)
        self._watch(c_energy_e, self.c_energy, lambda v: v > 0)
        self._watch(c_period_e, self.c_period, lambda v: v > 0)
        self._watch(c_dc_e, self.c_DC, lambda v: 0 < v <= 1)
        self._watch(c_barheight_e, self.c_bar_height, lambda v: self.c_grating_def.get() != "Custom" or v > 0)
        self._watch(c_multiples_e, self.c_multiple, lambda v: v > 0)
        self._watch(c_iter_e, self.c_iterations, lambda v: v > 0)
        self.add_tooltip(nLabel, "Number of pixels of the simulated wavefront (n x n).")
        self.add_tooltip(pxLabel, "Pixel size of the wavefront grid in micrometers.")
        self.add_tooltip(FWHMSouLabel, "Full Width at Half Maximum (FWHM) of the source in micrometers.")
        self.add_tooltip(EnergyL, "Design energy of the setup in keV.")
        self.add_tooltip(PeriodL, "Period of the gratings in micrometers.")
        self.add_tooltip(DCL, "Duty Cycle (DC) of the gratings, defined as the ratio between the bar width and the grating period.")
        self.add_tooltip(materialL, "Material of the grating bars (only used for 'Custom' grating type).")
        self.add_tooltip(barHeightL, "Height of the grating bars in micrometers (only used for 'Custom' grating type).")
        self.add_tooltip(gratigL, "Type of grating: 'Custom' allows user-defined parameters, 'Phase pi/2' and 'Phase pi' are standard phase gratings.")
        self.add_tooltip(multiplesL, "Largest propagation distance of the carpet, in units of the Talbot distance.")
        self.add_tooltip(iterationsL, "Number of propagation distances computed between 0 and the maximum (carpet resolution along z).")

        def _auto_update_checkTL(*_args):
            try:
                self.modify_TL_dist(None)
            except Exception:
                pass

        for _var in (self.c_energy, self.c_period, self.c_grating_def):
            try:
                _var.trace_add("write", _auto_update_checkTL)
            except Exception:
                pass

        self.modify_TL_dist(None)

        font = {
            'family': 'serif',
            'color': 'lightgray',
            'weight': 'normal',
            'size': 10,
        }
        fig_text = Figure(figsize=(5, 4))
        fig_text.set_facecolor("#333333")
        about = self.add_section(parameters_frame, "carpet.about", "About the Talbot carpet", 4)
        canvas = FigureCanvasTkAgg(fig_text, about)
        keep_only_last_image(canvas)
        canvas_widget = canvas.get_tk_widget()
        canvas_widget.grid(row=0, column=0, columnspan=3)
        fig_text.text(0.5, 0.5, check_TL_text, ha='center', va='center',
                      bbox=dict(facecolor='#333333', alpha=0.5), fontdict=font)
        canvas.figure = fig_text
        canvas.draw()


    def RunCheckTL(self):
        """Validate the Talbot-carpet inputs and start the simulation in the background."""
        self.run_guarded(self.verify_physical_values_checkTL, self._start_checkTL_run)

    def _start_checkTL_run(self):
        """Collect the inputs on the main thread, then compute the Talbot carpet in a worker."""
        # Every Tk variable is read here: Tkinter is not thread-safe.
        inputs = {"n": self.c_n.get(), "pixel_size": self.c_pixel_size.get(), "FWHM_source": self.c_FWHM_source.get(), "energy": self.c_energy.get(),
                  "period": self.c_period.get(), "DC": self.c_DC.get(), "material": self.c_material.get(), "bar_height": self.c_bar_height.get(),
                  "multiples": self.c_multiple.get(), "iterations": self.c_iterations.get(), "grating_option": self.c_grating_def.get()}
        n, pixel_size, Energy = int(inputs["n"]), float(inputs["pixel_size"]), float(inputs["energy"])
        Material, bar_height, multiples = inputs["material"], inputs["bar_height"], inputs["multiples"]
        grating_option = inputs["grating_option"]

        if grating_option == 'Phase pi':
            grating_type, bar_height, Material, title = 'phase_pi', None, None, 'pi-phase Grating'
        elif grating_option == 'Phase pi/2':
            grating_type, bar_height, Material, title = 'phase_pi_2', None, None, 'pi/2-phase Grating'
        else:
            grating_type, title = 'custom', 'Custom Grating'

        MySource = source.Source((inputs["FWHM_source"], inputs["FWHM_source"]), 'Mono', Energy, 'Plane', pixel_size)
        progress_cb = self.make_progress_callback("Talbot carpet")
        metadata = build_run_metadata("Check Talbot-Lau", inputs, {"talbot_distance_cm": self.c_Talbot_distance.get(), "grating_type": grating_type})

        def _run():
            Intensities = check_Talbot.Talbot_carpet(n, MySource, inputs["period"], inputs["DC"], multiples, inputs["iterations"], grating_type, pixel_size, Energy,
                                                     material=Material, grating_height=bar_height, progress_cb=progress_cb)
            carpet = np.asarray(Intensities, dtype=np.float32)

            def update_gui():
                self.check_tl_intensities = carpet
                self.check_tl_metadata = metadata
                self.clear_frame(self.c_results_frame)
                self.Plot_check_TL(self.c_results_frame, carpet, 0, 0, (3, 3), title, multiples, n)
                wg.create_button(self.c_results_frame, 'Save Image', 1, 0, command=lambda: self.save_image(self.check_tl_intensities, self.check_tl_metadata))

            self.master.after(0, update_gui)

        self.run_with_error_handling(_run, "Running Talbot carpet simulation...")

    def verify_physical_values_checkTL(self):
        n = self.c_n.get()
        pixel_size = self.c_pixel_size.get()
        FWHM_source = self.c_FWHM_source.get()
        Energy = self.c_energy.get()
        Period = self.c_period.get()
        DC = self.c_DC.get()
        bar_height = self.c_bar_height.get()
        multiples = self.c_multiple.get()
        iterations = self.c_iterations.get()
        grating_opt = self.c_grating_def.get()

        if n <= 0:
            messagebox.showerror("Invalid Parameters", "Please ensure that Number of Pixels is a positive value.")
            return False
        if pixel_size <= 0:
            messagebox.showerror("Invalid Parameters", "Please ensure that Pixel Size is a positive value.")
            return False
        if FWHM_source <= 0:
            messagebox.showerror("Invalid Parameters", "Please ensure that Source FWHM is a positive value.")
            return False
        if Energy <= 0:
            messagebox.showerror("Invalid Parameters", "Please ensure that Energy is a positive value.")
            return False
        if Period <= 0:
            messagebox.showerror("Invalid Parameters", "Please ensure that Grating Period is a positive value.")
            return False
        if DC <= 0 or DC > 1:
            messagebox.showerror("Invalid Parameters", "Please ensure that Duty Cycle is between 0 and 1.")
            return False
        if grating_opt == "Custom":
            if bar_height <= 0:
                messagebox.showerror("Invalid Parameter", "For a custom grating, bar height must be > 0 µm.")
                return False
        if multiples <= 0:
            messagebox.showerror("Invalid Parameters", "Please ensure that Talbot multiples is a positive value.")
            return False
        if iterations <= 0:
            messagebox.showerror("Invalid Parameters", "Please ensure that Number of calculations (iterations) is a positive value.")
            return False
        return True

    def Plot_Modulation_Curve(self, frame, image, image_reference, row, column, figsize, title, columnspan=1):
        params = {
            "text.color": "white",
            "xtick.color": "white",
            "ytick.color": "white",
            "axes.labelcolor": "white",
            "axes.grid": True,
        }
        rcParams.update(params)

        fig = Figure(figsize=figsize)
        fig.set_facecolor("#333333")
        ax = fig.add_subplot(1, 1, 1)
        ax.plot(image[:, image.shape[1] // 2, image.shape[2] // 2], color='red', label='Object')
        ax.plot(image_reference[:, image_reference.shape[1] // 2, image_reference.shape[2] // 2], color='blue', label='Reference')
        ax.legend()
        ax.set_title(title)
        ax.set_xlabel('Phase Stepping')

        canvas1 = FigureCanvasTkAgg(fig, master=frame)
        canvas1.draw()
        keep_only_last_image(canvas1)
        canvas1.get_tk_widget().grid(row=row, column=column, columnspan=columnspan, ipadx=90, ipady=20)

    def Plot_check_TL(self, frame, image, row, column, figsize, title, multiples, n):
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
        im = ax.imshow(image, "gray", interpolation='none', extent=[0, multiples, n, 0], aspect='auto')
        ax.set_title(title)
        ax.set_xlabel('Multiples of Talbot distance')
        fig.colorbar(im, ax=ax)
        fig.tight_layout()

        canvas1 = FigureCanvasTkAgg(fig, master=frame)
        canvas1.draw()
        keep_only_last_image(canvas1)
        enable_image_analysis(canvas1, self.master)
        canvas1.get_tk_widget().grid(row=row, column=column, ipadx=90, ipady=20)

    def modify_TL_dist(self, event=None):
        """Update the displayed Talbot distance (the physics lives in ``Geometry.fractional_Talbot_distance``)."""
        try:
            period, energy = self.c_period.get(), self.c_energy.get()
        except tk.TclError:
            return
        grating_types = {'Absorption': 'custom', 'Custom': 'custom', 'Phase pi': 'phase_pi', 'Phase pi/2': 'phase_pi_2'}
        grating_type = grating_types.get(self.c_grating_def.get())
        if grating_type is None or period <= 0 or energy <= 0:
            return
        self.c_Talbot_distance.set(geom.Geometry.fractional_Talbot_distance(period, energy, grating_type))
