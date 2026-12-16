"""
Mixin class for PCSim_gui. File and Settings menus: last session, shortcuts, presets, recent presets, export and save.
"""

import os
import json
import sys
import traceback
import numpy as np
import tkinter as tk
from tkinter import messagebox
from tkinter.filedialog import asksaveasfilename, askopenfilename
from GUI.utils import save_array, load_last_session, save_last_session, save_settings, clear_saved_parameters, open_folder, USER_CONFIG_DIR
from GUI.pages.help_window import HelpWindow
from GUI.pages.info_windows import LicenseWindow, CiteWindow


class FilesAndSessions:

    def toggle_remember_session(self):
        """Switch remembering of the parameters on or off (switching off deletes the stored session)."""
        remember = bool(self.remember_session_var.get())
        self.settings["remember_session"] = remember
        save_settings(self.settings)
        if remember:
            self._skip_session_save = False
            self.set_status("Parameters will be remembered between sessions.")
        else:
            clear_saved_parameters()
            self.set_status("Parameters will not be remembered. The stored session was deleted.")

    def open_settings_folder(self):
        """Show the folder where XPCIpy stores its settings."""
        try:
            open_folder(USER_CONFIG_DIR)
        except Exception as exc:
            messagebox.showinfo("Settings folder", f"XPCIpy stores its settings in:\n{USER_CONFIG_DIR}\n\n({exc})")

    def delete_saved_parameters(self):
        
        if not messagebox.askyesno("Delete saved parameters", f"Delete the parameters stored in\n{USER_CONFIG_DIR}?\n\n"
                                   "The values currently shown are kept until you close XPCIpy. The next start uses the defaults."):
            return
        removed = clear_saved_parameters()
        if self.settings.get("recent_presets"):
            self.settings["recent_presets"] = []
            save_settings(self.settings)
            removed.append("recent presets list")

        self._skip_session_save = True
        self.set_status(f"Deleted: {', '.join(removed)}." if removed else "There were no saved parameters.")

    def store_last_session(self):
        """Save the current parameters of every tab to the per-user session file."""
        if self._skip_session_save or not self.remember_session_var.get():
            return
        session = {}
        
        try:
            session["inline"] = self.get_inline_preset()
        except Exception:
            traceback.print_exc()
        try:
            session["tl"] = self.get_TL_preset()
        except Exception:
            traceback.print_exc()
        try:
            session["sns"] = self.get_SNS_preset()
        except Exception:
            traceback.print_exc()

        sections_open = {}
        for key, section in self._sections.items():
            sections_open[key] = section.is_open
        session["ui"] = {"sections": sections_open}
        save_last_session(session)

    def restore_last_session(self):
        if not self.remember_session_var.get():
            return
        session = load_last_session()

        ui = session.get("ui", {})
        if isinstance(ui, dict):
            sections_open = ui.get("sections", {})
            for key in sections_open:
                if key in self._sections:
                    self._sections[key].set_open(bool(sections_open[key]), notify=False)

        restored = False
        if "inline" in session:
            try:
                self.apply_inline_preset(session["inline"])
                restored = True
            except Exception:
                traceback.print_exc()
        if "tl" in session:
            try:
                self.apply_TL_preset(session["tl"])
                restored = True
            except Exception:
                traceback.print_exc()
        if "sns" in session:
            try:
                self.apply_SNS_preset(session["sns"])
                restored = True
            except Exception:
                traceback.print_exc()
        if restored:
            self.set_status("Restored the parameters of the last session.")

    def close_app(self):
        self.store_last_session()
        self.master.quit()
        self.master.destroy()
        sys.exit(0)

    def open_help_window(self, tab=None):
        """Open the user guide, optionally on a given tab (e.g. 'privacy')."""
        HelpWindow(self.master, initial_tab=tab)

    def open_license_window(self):
        LicenseWindow(self.master)

    def open_cite_window(self):
        CiteWindow(self.master)

    def configure_shortcuts(self):
        self.master.bind_all("<Return>", self._on_shortcut_run)
        self.master.bind_all("<KP_Enter>", self._on_shortcut_run)
        self.master.bind_all("<Control-Return>", self._on_shortcut_run)
        self.master.bind_all("<Control-s>", self._on_shortcut_save)
        self.master.bind_all("<Control-S>", self._on_shortcut_save)
        self.master.bind_all("<Control-Shift-S>", self._on_shortcut_save_preset)
        self.master.bind_all("<F1>", self._on_shortcut_help)
        self.master.bind_all("<Control-o>", self._on_shortcut_open)
        self.master.bind_all("<Control-O>", self._on_shortcut_open)
        self.master.bind_all("<Control-q>", self._on_shortcut_exit)
        self.master.bind_all("<Control-Q>", self._on_shortcut_exit)

    def _active_tab_widget(self):
        try:
            tab_id = self.tab_container.select()
            return self.master.nametowidget(tab_id)
        except Exception:
            return None

    def _on_shortcut_run(self, _event=None):
        if _event is not None:
            try:
                if _event.widget.winfo_toplevel() is not self.master:
                    return None
            except (AttributeError, tk.TclError):
                return None
        if self._ui_busy:
            return "break"
        active = self._active_tab_widget()
        if active is self.inline_tab:
            self.RunInline()
        elif active is self.sns_tab:
            self.RunSimpleNumerical()
        elif active is self.check_TL_tab:
            self.RunCheckTL()
        elif active is self.TL_tab:
            self.RunTL()
        else:
            self.set_status("No run action available for this tab.")
        return "break"

    def _on_shortcut_save(self, _event=None):
        active = self._active_tab_widget()
        if active is self.inline_tab:
            if self.inline_display_intensity is not None:
                self.save_image(self.inline_display_intensity, self.inline_metadata)
            else:
                self.set_status("Run Inline simulation first to save an image.")
        elif active is self.sns_tab:
            if self.sns_last_display is not None:
                self.save_image(self.sns_last_display, self.sns_metadata)
            else:
                self.set_status("Run Simple Numerical simulation first to save an image.")
        elif active is self.check_TL_tab:
            if self.check_tl_intensities is not None:
                self.save_image(self.check_tl_intensities, self.check_tl_metadata)
            else:
                self.set_status("Run Check Talbot-Lau first to save an image.")
        elif active is self.TL_tab:
            if self.TL_i_display is not None:
                self.save_stack_image(self.TL_i_display, self.TL_metadata)
            else:
                self.set_status("Run TL simulation first to save images.")
        else:
            self.set_status("No save action available for this tab.")
        return "break"

    def _on_shortcut_save_preset(self, _event=None):
        active = self._active_tab_widget()
        if active is self.inline_tab:
            self.save_preset_Inline()
        elif active is self.sns_tab:
            self.save_preset_SNS()
        elif active is self.TL_tab:
            self.save_preset_TL()
        else:
            self.set_status("No preset save action for this tab.")
        return "break"

    def _on_shortcut_open(self, _event=None):
        self.open_preset_dialog()
        return "break"

    def _on_shortcut_help(self, _event=None):
        self.open_help_window()
        return "break"

    def _on_shortcut_exit(self, _event=None):
        self.close_app()
        return "break"

    def _set_from_preset(self, preset, key, variable, old_key=None):

        if key in preset:
            variable.set(preset[key])
        elif old_key is not None and old_key in preset:
            variable.set(preset[old_key])

    RECENT_PRESETS_MAX = 8

    def add_recent_preset(self, path):

        path = os.path.abspath(path)
        recent = [path]  # newest first
        for old_path in self.settings.get("recent_presets", []):
            same_file = os.path.normcase(old_path) == os.path.normcase(path)
            if not same_file and len(recent) < self.RECENT_PRESETS_MAX:
                recent.append(old_path)
        self.settings["recent_presets"] = recent
        save_settings(self.settings)

    def _fill_recent_menu(self):

        self.recent_menu.delete(0, "end")
        recent = [p for p in self.settings.get("recent_presets", []) if os.path.isfile(p)]
        if not recent:
            self.recent_menu.add_command(label="(none)", state="disabled")
            return
        for path in recent:
            self.recent_menu.add_command(label=os.path.basename(path), command=lambda p=path: self.open_preset(p))
        self.recent_menu.add_separator()
        self.recent_menu.add_command(label="Clear list", command=self._clear_recent_presets)

    def _clear_recent_presets(self):
        self.settings["recent_presets"] = []
        save_settings(self.settings)

    def open_preset_dialog(self):

        filename = askopenfilename(filetypes=[("JSON presets", "*.json")])
        if filename:
            self.open_preset(filename)

    def open_preset(self, path):

        try:
            with open(path, "r", encoding="utf-8") as f:
                preset = json.load(f)
            if not isinstance(preset, dict):
                raise ValueError("the file does not contain a preset")
        except Exception as exc:
            messagebox.showerror("Invalid preset", f"The preset could not be read:\n{exc}")
            return

        preset_type = preset.get("type")
        if preset_type is None:
            active = self._active_tab_widget()
            if active is self.inline_tab:
                preset_type = "Inline_SIM"
            elif active is self.TL_tab:
                preset_type = "TL_SIM"
            elif active is self.sns_tab:
                preset_type = "SNS_SIM"

        try:
            if preset_type == "Inline_SIM":
                self.apply_inline_preset(preset)
                tab = self.inline_tab
            elif preset_type == "TL_SIM":
                self.apply_TL_preset(preset)
                tab = self.TL_tab
            elif preset_type == "SNS_SIM":
                self.apply_SNS_preset(preset)
                tab = self.sns_tab
            else:
                messagebox.showerror("Invalid preset", "This file is not an XPCIpy simulation preset. Open the Inline, Talbot-Lau or "
                                     "Simple numerical tab to load it there.")
                return
        except Exception as exc:
            messagebox.showerror("Invalid preset", f"The preset could not be loaded:\n{exc}")
            return
        self.tab_container.select(tab)
        self.add_recent_preset(path)
        self.set_status(f"Preset loaded: {os.path.basename(path)}")

    def export_active_zip(self):
        """Export the results of the active tab as a ZIP (images + all parameters)."""
        active = self._active_tab_widget()
        if active is self.inline_tab and self.inline_display_intensity is not None:
            self.export_inline_zip(self.inline_display_intensity)
        elif active is self.TL_tab and self.TL_i_display is not None:
            self.export_TL_zip(self.TL_i_display, self.TL_ir_display)
        elif active is self.sns_tab and self.sns_images is not None:
            self.export_SNS_zip()
        else:
            self.set_status("Run a simulation in the Inline, Talbot-Lau or Simple numerical tab first, then export its results.")

    IMAGE_FILETYPES = [('TIFF image (float32)', '*.tif'), ('NumPy array', '*.npy'), ('All Files', '*.*')]

    def save_image(self, data, metadata=None):
        """
        Ask for a file and save an image as TIFF or NPY.
        """
        file = asksaveasfilename(filetypes=self.IMAGE_FILETYPES, defaultextension='.tif')
        if not file:
            return
        try:
            saved = save_array(file, data, metadata)
        except Exception as exc:
            messagebox.showerror("Save failed", f"The image could not be saved:\n{exc}")
            return
        extra = " (parameters in the .json file next to it)" if metadata is not None else ""
        self.set_status(f"Saved {saved.name}{extra}.")

    def save_stack_image(self, data, metadata=None):
        self.save_image(np.stack(data, axis=0), metadata)
