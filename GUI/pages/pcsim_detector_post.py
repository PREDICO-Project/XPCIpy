"""
Mixin class for PCSim_gui. Detector post-processing panel: apply a new detector model to the last result without simulating again.
"""

import threading
import traceback
import numpy as np
import tkinter as tk
from tkinter import ttk, messagebox
from GUI.ui.widgets import Widget as wg
import src.PCSim.detector as detector


class DetectorPostProcessing:

    def add_detector_post_panel(self, parent_frame, mode="inline", row=99):
        """Detector post-processing controls (applied to the last result without simulating again)."""
        lf = ttk.Frame(parent_frame, style="TFrame")
        lf.grid(row=row, column=0, columnspan=3, sticky="ew")

        labels = [wg.create_label_entry(lf, "Detector pixel size (µm)", 0, 0, textvariable=self.dp_pixel_det_um, padx=20)[0],
                  wg.create_label_entry(lf, "Detector FWHM (µm)", 1, 0, textvariable=self.dp_fwhm_det_um, padx=20)[0],
                  wg.create_label_combobox(lf, "Noise type", ["none", "poisson", "gaussian", "poisson+gaussian"], 2, 0, textvariable=self.dp_noise_type, padx=20)[0],
                  wg.create_label_entry(lf, "Gaussian noise sigma", 3, 0, textvariable=self.dp_gauss_sigma, padx=20)[0],
                  wg.create_label_entry(lf, "Photons per pixel, N0", 4, 0, textvariable=self.dp_poisson_N0, padx=20)[0],
                  wg.create_label_entry(lf, "Electronic noise (e⁻ RMS)", 5, 0, textvariable=self.dp_electronic_noise, padx=20)[0],
                  wg.create_label_entry(lf, "Random seed (optional)", 6, 0, textvariable=self.dp_random_seed, padx=20)[0]]
        tips = ["Detector pixel size in um. 0 = use the value of the Detector section.",
                "Detector resolution (FWHM of the PSF) in um. 0 = use the value of the Detector section. Not used by the a-Se and CsI detectors.",
                "Noise added to the image: Poisson (photon counting), Gaussian (electronic) or both. For the a-Se and CsI detectors: "
                "Poisson = X-ray quantum noise, Gaussian = conversion (Swank) and electronic noise, both = full model of Sengupta et al. (2022).",
                "Standard deviation of the Gaussian noise, relative to the flat field (= 1). Not used by the a-Se and CsI detectors.",
                "Mean number of detected photons per detector pixel in the flat field.",
                "Only for the a-Se and CsI detectors: electronic noise of the read-out in electrons RMS per pixel (5200 in Sengupta et al. 2022).",
                "Integer seed to reproduce exactly the same noise. Leave empty for a new realisation."]
        for label, tip in zip(labels, tips):
            self.add_tooltip(label, tip)
        ttk.Label(lf, text="Applied to the last result, no need to run again.\nIt uses the detector type of the last simulation.",
                  style="Hint.TLabel").grid(row=7, column=0, columnspan=2, sticky="w", padx=20)

        bt_frame = ttk.Frame(lf, style="TFrame")
        bt_frame.grid(row=8, column=0, columnspan=2, sticky="w", padx=20, pady=(6, 0))
        bt_frame.columnconfigure(0, weight=1)
        bt_frame.columnconfigure(1, weight=1)

        ttk.Button(bt_frame, text="Apply", command=lambda: self.apply_detector_post(mode)).grid(row=0, column=0, sticky="ew", padx=(0, 5))
        ttk.Button(bt_frame, text="Reset (raw)", command=lambda: self.reset_detector_post(mode)).grid(row=0, column=1, sticky="ew", padx=(5, 0))

        return lf

    def get_post_detector_params(self, mode="inline"):
        noise = self.dp_noise_type.get().strip().lower()
        if noise == "none":
            noise = None

        gauss_sigma = float(self.dp_gauss_sigma.get())
        N0_poisson = float(self.dp_poisson_N0.get())
        electronic_noise = float(self.dp_electronic_noise.get())

        if mode == "inline":
            tab_pixel_det = float(self.i_detector_pixel_size.get())
            tab_fwhm = float(self.i_FWHM_detector.get())
            base_px = float(self.i_pixel_size.get())
        else:
            tab_pixel_det = float(self.TL_detector_pixel_size.get())
            tab_fwhm = float(self.TL_resolution.get())
            base_px = float(self.TL_pixel_size.get())

        px_det = float(self.dp_pixel_det_um.get())
        fwhm = float(self.dp_fwhm_det_um.get())

        if px_det <= 0:
            px_det = tab_pixel_det
        if fwhm <= 0:
            fwhm = tab_fwhm

        seed_text = self.dp_random_seed.get().strip()
        random_seed = None
        if seed_text:
            random_seed = int(seed_text)

        return px_det, fwhm, noise, gauss_sigma, base_px, N0_poisson, random_seed, electronic_noise

    def apply_detector_post(self, mode="inline"):
        
        if mode == "inline" and self.inline_raw_intensity is None:
            messagebox.showwarning("No data", "Run an Inline simulation first.")
            return
        if mode == "tl" and (self.TL_raw_i is None or self.TL_raw_ir is None):
            messagebox.showwarning("No data", "Run a TL simulation first.")
            return
        try:
            px_det, fwhm, noise, gauss_sigma, base_px, N0_poisson, random_seed, electronic_noise = self.get_post_detector_params(mode)
        except (tk.TclError, ValueError):
            messagebox.showerror("Invalid input", "Check the detector post-processing fields: they must be numbers (the random seed must be an integer or empty).")
            return
        if N0_poisson <= 0 or electronic_noise < 0:
            messagebox.showerror("Invalid input", "Photons per pixel N0 must be > 0 and the electronic noise >= 0.")
            return
        if mode == "inline":
            cur_px = float(self.inline_raw_px_um)
            detector_options = self.inline_detector_options
            spectrum = self.inline_spectrum
        else:
            cur_px = float(self.TL_raw_px_um)
            detector_options = self.TL_detector_options
            spectrum = self.TL_spectrum
        flat_panel = detector_options is not None and detector_options["detector_type"] in ("direct", "indirect")
        if flat_panel and spectrum is None:
            messagebox.showwarning("No data", "Run a simulation first: the a-Se and CsI detectors need the spectrum of the simulation.")
            return
        post_settings = {"pixel_size_detector_um": px_det, "FWHM_detector_um": fwhm, "noise_type": noise, "gaussian_sigma": gauss_sigma, "N0": N0_poisson,
                         "random_seed": random_seed}
        if flat_panel:
            post_settings.update(detector_options)
            post_settings["electronic_noise_e"] = electronic_noise

        def worker():
            try:
                self.set_status_threadsafe("Applying detector model (post)...")
                if flat_panel:
                    # a-Se or CsI flat panel of Sengupta et al. (2022), with the detector and spectrum of the last simulation
                    det = detector.Detector("Realistic", px_det, fwhm, noise, base_px, N0=N0_poisson, random_seed=random_seed,
                                            electronic_noise=electronic_noise, **detector_options)
                    det.spectral_weights(spectrum[0], spectrum[1])
                    det.QE_spectrum = 1.0 # N0 is already the number of detected photons
                else:
                    det = detector.Detector(Image_option="Realistic", pixel_size_detector=px_det, FWHM_detector=fwhm, noise_type=noise, pixel_size=base_px,
                                            gaussian_sigma=gauss_sigma, N0=N0_poisson, random_seed=random_seed)

                if mode == "inline":
                    out = np.asarray(det.applyDetector(self.inline_raw_intensity, current_pixel_size=cur_px), dtype=np.float32)

                    def ui():
                        ''' Update the GUI with the new post-processed image.'''

                        self._record_post_detector(self.inline_metadata, post_settings)
                        self.inline_display_intensity = out # save the post 
                        # TODO: fix it to avoid replotting down the original image, it must be located in the same position.
                        self.Plot_Figure(self.inline_post_frame, self.inline_display_intensity, 0, 0, (3, 3), "Post-Processing", pixel_size_um=self._inline_display_px_um)
                        self.set_status("Detector post-processing applied (Inline).")

                    self.master.after(0, ui)

                if mode == "tl":
                    i_out = np.asarray(det.applyDetector(self.TL_raw_i, current_pixel_size=cur_px), dtype=np.float32)
                    ir_out = np.asarray(det.applyDetector(self.TL_raw_ir, current_pixel_size=cur_px), dtype=np.float32)

                    def ui():
                        ''' Update the GUI with the new post-processed image.'''
                        self.TL_i_display = i_out
                        self.TL_ir_display = ir_out
                        self._record_post_detector(self.TL_metadata, post_settings)
                        # It seems it works well, it does not go down
                        self.stack_viewer_set_stack(self.TL_canvas_post_obj, self.TL_i_display)
                        self.stack_viewer_set_stack(self.TL_canvas_post_ref, self.TL_ir_display)

                        self.set_status("Detector post-processing applied (TL).")

                    self.master.after(0, ui)

            except Exception as e:
                traceback.print_exc()
                message = "Detector post-processing failed:\n" + self.format_error(e)
                self.master.after(0, lambda: messagebox.showerror("Error", message))

        threading.Thread(target=worker, daemon=True).start()

    def _record_post_detector(self, metadata, settings):
        """Store the post-processing detector settings in the run metadata (dict or None) of the displayed images."""
        if metadata is not None:
            metadata.setdefault("derived", {})["post_detector"] = settings

    def reset_detector_post(self, mode="inline"):
        if mode == "inline":
            if self.inline_raw_intensity is None:
                messagebox.showwarning("No data", "Run an Inline simulation first.")
                return
            self.inline_display_intensity = self.inline_raw_intensity.copy()
            self.Plot_Figure(self.inline_post_frame, self.inline_display_intensity, 0, 0, (3, 3), "Post-Processing", pixel_size_um=self._inline_display_px_um)
            self.set_status("Reset to RAW (Inline).")
            return

        if mode == "tl":
            if self.TL_raw_i is None or self.TL_raw_ir is None:
                messagebox.showwarning("No data", "Run a TL simulation first.")
                return
            self.TL_i_display = self.TL_raw_i.copy()
            self.TL_ir_display = self.TL_raw_ir.copy()
            self.stack_viewer_set_stack(self.TL_canvas_post_obj, self.TL_i_display)
            self.stack_viewer_set_stack(self.TL_canvas_post_ref, self.TL_ir_display)
            self.set_status("Reset to RAW (TL).")

    def refresh_TL_results_post(self):
        self.clear_frame(self.TL_results_frame)
        self.Plot_Modulation_Curve(self.TL_results_frame, self.TL_i_display, self.TL_ir_display, 0, 0, (3, 3), "Phase Stepping Curve", columnspan=2)
        self.Plot_Figure(self.TL_results_frame, self.TL_i_display[0, :, :], 1, 0, (3, 3), "One Projection (POST)", columnspan=2, pixel_size_um=self._tl_display_px_um)
        wg.create_button(self.TL_results_frame, "Save Stack Object Images", 2, 0, command=lambda: self.save_stack_image(self.TL_i_display, self.TL_metadata))
        wg.create_button(self.TL_results_frame, "Save Stack Reference Images", 2, 1, command=lambda: self.save_stack_image(self.TL_ir_display, self.TL_metadata))
        wg.create_button(self.TL_results_frame, "Send to TLRec", 3, 0, command=lambda: self.send_to_TLREC(self.TL_i_display, self.TL_ir_display))
        self.set_status("Detector post-processing applied (TL).")
