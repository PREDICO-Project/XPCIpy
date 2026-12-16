import sys
from tkinter import ttk


def enable_high_dpi():
    """
    Make the process DPI-aware on Windows so that text is sharp on scaled screens (125 %, 150 %...).

    Must be called before the Tk root window is created. Without it Windows stretches a 96 DPI
    bitmap of the whole window, which looks blurry. Other systems need nothing.
    """
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)  # system DPI aware (Windows 8.1+)
        except (AttributeError, OSError):
            ctypes.windll.user32.SetProcessDPIAware()  # Windows Vista/7
    except Exception:
        pass


def ui_scale(widget):
    try:
        return max(1.0, float(widget.winfo_fpixels("1i")) / 100)
    except Exception:
        return 1.0


def matplotlib_scales_tk():
    """True if matplotlib scales Tk figures with the screen itself (matplotlib 3.5 and newer)."""
    import matplotlib
    version = matplotlib.__version__.split(".")
    return (int(version[0]), int(version[1])) >= (3, 5)


def apply_figure_scaling(widget):
    """Scale matplotlib figures with the screen so that plots keep their size relative to the text."""
    from matplotlib import rcParams
    if matplotlib_scales_tk():
        return  # matplotlib already does it
    rcParams["figure.dpi"] = 100.0 * ui_scale(widget)


def figure_pixels_per_inch(widget):
    """Screen pixels per inch of a matplotlib figure shown in Tk."""
    from matplotlib import rcParams
    if matplotlib_scales_tk():
        # Same factor that matplotlib uses.
        ratio = round(float(widget.tk.call("tk", "scaling")) / (96 / 72), 2)
        return rcParams["figure.dpi"] * ratio
    return rcParams["figure.dpi"]


def keep_only_last_image(canvas):
    """After a resize of a matplotlib Tk canvas, delete the old images (needed for matplotlib < 3.5)."""
    widget = canvas.get_tk_widget()

    def remove_old_images(event):
        # matplotlib < 3.5 creates a new image on each resize but does not delete the old one
        images = [item for item in widget.find_all() if widget.type(item) == "image"]
        for item in images[:-1]:
            widget.delete(item)

    widget.bind("<Configure>", remove_old_images, add="+")


def scaled_geometry(widget, width, height):
    """Tk geometry string 'WxH' for a size given at 100 % scaling, adapted to the current screen."""
    scale = ui_scale(widget)
    return f"{int(round(width * scale))}x{int(round(height * scale))}"


# Colours shared by the whole GUI.
ACCENT = "#4E95D9"          # XPCIpy blue (logo, splash): primary actions and section titles
ACCENT_ACTIVE = "#3b7fc0"
VALUE_FG = "#9fd3ff"         # read-only computed values
SECTION_BG = "gray25"


class Styles:

    @staticmethod
    def configure_style():

        font_type='Segoe Ui'
        font_size=10
        combobox_hover_background = "gray25"  
        combobox_hover_foreground = "black"  
        

        style = ttk.Style()
        style.theme_use("clam")
        
        style.configure("TText", background="gray12", foreground="white", font=(font_type, font_size), borderwidth=1)
        style.configure("TLabel", background="gray20", foreground="white", font=(font_type, font_size))
        style.configure("Custom.TLabelframe", background="gray20", foreground="white", bordercolor="gray20")
        style.configure("TLabelframe.Label", background="gray20", foreground="white")
        style.configure("TEntry", background="gray35", foreground="black", font=(font_type, font_size))  
        style.configure("Invalid.TEntry", fieldbackground="#4d0000", foreground="white", font=(font_type, font_size))
        style.configure("TLabelframe", background="gray20", foreground="white", font=(font_type, font_size))
        style.configure("TLabelframe.Label", background="gray20", foreground="white", font=(font_type, font_size))
        style.configure("TButton", background="gray35", foreground="white", font=(font_type, font_size))
       
        style.configure("TFrame", background="gray20")
        style.configure("TNotebook", background="gray20", borderwidth=0)
        style.configure("TNotebook.Tab", background="gray35", foreground="white", padding=[5, 2], font=(font_type, font_size))
        
        style.configure("TNotebook", background="gray20", bordercolor="gray20")
        style.map("TNotebook.Tab", background=[("selected", "gray20")], expand=[("selected", [1, 1, 1, 0])])

        style.map("TButton",
                  background=[("active", combobox_hover_background)])

        style.map("TCombobox",
                  fieldbackground=[("active", combobox_hover_background), ("disabled", "gray30")],
                  foreground=[("active", combobox_hover_foreground)],
                  background=[("active", combobox_hover_background), ("disabled", '#737373')])
        style.configure("Dark.Horizontal.TScale", background="gray20", troughcolor="gray35")
        
        # Off is neutral (red looked like an error), on is green with a check mark (see ToggleButton).
        style.configure("ToggleOn.TButton", background="#2e7d32", foreground="white")
        style.map("ToggleOn.TButton", background=[("disabled", "gray30"), ("active", "#1b5e20")], foreground=[("disabled", "gray60")])

        style.configure("ToggleOff.TButton", background="gray35", foreground="gray85")
        style.map("ToggleOff.TButton", background=[("disabled", "gray30"), ("active", "gray45")], foreground=[("disabled", "gray60")])

        # Primary action (Run): stands out from the other buttons.
        style.configure("Accent.TButton", background=ACCENT, foreground="white", font=(font_type, font_size + 1, "bold"), padding=(18, 6))
        style.map("Accent.TButton", background=[("disabled", "gray30"), ("active", ACCENT_ACTIVE)], foreground=[("disabled", "gray60")])

        # Read-only computed values and their panel.
        style.configure("Value.TLabel", background="gray20", foreground=VALUE_FG, font=(font_type, font_size, "bold"))
        style.configure("Hint.TLabel", background="gray20", foreground="gray65", font=(font_type, font_size - 1))
        style.configure("ActionBar.TFrame", background=SECTION_BG)

        # Disabled fields keep the dark theme instead of turning white.
        style.map("TEntry", fieldbackground=[("disabled", "gray30"), ("readonly", "gray30")], foreground=[("disabled", "gray70")])