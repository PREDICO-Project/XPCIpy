import tkinter as tk
import os
import sys
import datetime

# The Windows executable has no console: stdout/stderr are None and tqdm or tracebacks fail.
# Then the messages go to a log file in the settings folder, so the user can send it when there is a problem.
no_console = sys.stdout is None or sys.stderr is None
if no_console:
    os.environ["TQDM_DISABLE"] = "1"  # no progress bars in the log file (read when tqdm is imported)

from GUI.utils import USER_CONFIG_DIR

if no_console:
    log_file = USER_CONFIG_DIR / "xpcipy_log.txt"
    try:
        USER_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        # Start a new file when it is larger than 1 MB
        mode = "w" if log_file.exists() and log_file.stat().st_size > 1e6 else "a"
        log = open(log_file, mode, encoding="utf-8", buffering=1)
    except OSError:
        log = open(os.devnull, "w")
    if sys.stdout is None:
        sys.stdout = log
    if sys.stderr is None:
        sys.stderr = log
    print(f"--- XPCIpy started {datetime.datetime.now():%Y-%m-%d %H:%M}")

from GUI.ui.styles import Styles as stl, enable_high_dpi, apply_figure_scaling
from GUI.pages.PCSim_gui import PCSim_gui
from GUI.utils import resource_path
from GUI.pages.loading_window import LoadingScreen
from tkinterdnd2  import TkinterDnD
from GUI.__init__ import __version__

def create_main_menu():

    enable_high_dpi()
    root = TkinterDnD.Tk()
    root.withdraw()
    apply_figure_scaling(root)

    root.title("XPCIpy Environment - v"+__version__)
    logo_ico = resource_path("GUI/assets/logo.ico")
    try:
        root.iconbitmap(logo_ico)
    except Exception:
        pass

    stl.configure_style()

    root.grid_rowconfigure(0, weight=1)
    root.grid_rowconfigure(1, weight=0)
    root.grid_columnconfigure(0, weight=1)

    def show_main_gui():
        PCSim_gui(root)

        root.deiconify()

        root.update_idletasks()
        w = root.winfo_width()
        h = root.winfo_height()
        root.minsize(w, h)

        try:
            root.state('zoomed')
        except tk.TclError:
            pass


    LoadingScreen(root, duration=400, on_finish=show_main_gui)

    def on_close():
        root.quit()
        root.destroy()
        sys.exit(0)

    root.protocol("WM_DELETE_WINDOW", on_close)

    root.mainloop()


if __name__ == "__main__":
    create_main_menu()
