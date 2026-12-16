"""Image analysis window: line profiles and CNR/SNR from regions drawn with the mouse."""

import csv
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

from GUI.ui.styles import scaled_geometry, keep_only_last_image
from GUI.ui.tooltips import ToolTip
from GUI.ui.widgets import Widget as wg
from src.PCSim.utils import cnr, line_profile, roi_from_corners, roi_statistics, snr

_FIG_BG = "#333333"
_LINE_COLOR = "#ff5252"
_ROI_COLORS = {"signal": "#ffd966", "background": "#4fc3f7"}
_HANDLE_PICK_PX = 10    # distance (screen pixels) to grab an end of the line
_LINE_PICK_PX = 7       # distance (screen pixels) to grab the line and move it
_MAX_LINE_WIDTH = 51


def _style_axes(ax):
    """Dark-theme colours for an axes (white text and ticks)."""
    ax.set_facecolor(_FIG_BG)
    ax.tick_params(colors="white")
    for spine in ax.spines.values():
        spine.set_color("white")
    ax.title.set_color("white")
    ax.xaxis.label.set_color("white")
    ax.yaxis.label.set_color("white")


def _distance_to_segment(point, a, b):
    """Distance from ``point`` to the segment a-b (2D points (x, y), same units)."""
    px, py = float(point[0]), float(point[1])
    ax, ay = float(a[0]), float(a[1])
    bx, by = float(b[0]), float(b[1])
    seg_x, seg_y = bx - ax, by - ay
    seg_length2 = max(seg_x ** 2 + seg_y ** 2, 1e-12)
    # Position of the closest point along the segment: 0 at a, 1 at b.
    t = ((px - ax) * seg_x + (py - ay) * seg_y) / seg_length2
    t = min(max(t, 0.0), 1.0)
    closest_x = ax + t * seg_x
    closest_y = ay + t * seg_y
    return float(np.hypot(px - closest_x, py - closest_y))


def _distance(p, q):
    """Distance between two 2D points (x, y)."""
    return float(np.hypot(q[0] - p[0], q[1] - p[1]))


def _snap_45(anchor, point):
    """Move ``point`` so that the line anchor-point is horizontal, vertical or diagonal (keeps its length)."""
    dx = point[0] - anchor[0]
    dy = point[1] - anchor[1]
    length = np.hypot(dx, dy)
    angle = np.arctan2(dy, dx)
    angle = np.round(angle / (np.pi / 4)) * (np.pi / 4)  # nearest multiple of 45 degrees
    return anchor[0] + length * np.cos(angle), anchor[1] + length * np.sin(angle)


def enable_image_analysis(canvas, master, pixel_size_um=None):
    """
    Open the analysis window when the user double-clicks an image of a matplotlib canvas.

    Works for any figure: the image under the cursor (first image of the clicked axes) and the
    axes title are used. Single clicks keep their existing behaviour.

    Args:
        canvas (FigureCanvasTkAgg): Canvas whose images can be analysed.
        master (tk.Misc): Parent of the analysis window.
        pixel_size_um (float, callable or None): Pixel size of the displayed images (µm), or a function returning it, None shows pixels.
    """
    def on_press(event):
        if not event.dblclick or event.inaxes is None or not event.inaxes.images:
            return
        image = np.asarray(event.inaxes.images[0].get_array(), dtype=float)
        if image.ndim != 2:
            return
        try:
            if callable(pixel_size_um):
                size = pixel_size_um()  # a function that returns the current pixel size
            else:
                size = pixel_size_um
        except Exception:
            size = None
        ImageAnalysisWindow(master, image, event.inaxes.get_title() or "Image", pixel_size_um=size)

    canvas.mpl_connect("button_press_event", on_press)


class ImageAnalysisWindow:
    """
    Toplevel window to measure line profiles and CNR/SNR on a 2D image.

    While dragging, only the line (or rectangle) and the profile are redrawn (matplotlib
    blitting), so the interaction stays fluid even for large images.

    Args:
        master (tk.Misc): Parent widget.
        image (np.ndarray): 2D image to analyse (a copy is kept).
        title (str): Name of the image, shown in the window title.
        pixel_size_um (float or None): Pixel size (µm) used to express distances, None or 0 shows distances in pixels.
    """

    def __init__(self, master, image, title="Image", pixel_size_um=None):
        self.image = np.array(image, dtype=float)
        self.title = title
        self.profile = None        # (distance_px, values) of the current line
        self.line_points = None    # ((x0, y0), (x1, y1)) in pixel coordinates
        self.rois = {"signal": None, "background": None}
        self._roi_patches = {}
        # Mouse drag: kind is None, 'new', 'p0', 'p1', 'move' (line) or 'rect' (CNR/SNR region).
        self._drag_kind = None
        self._drag_start = None
        self._drag_line_before = None
        self._drag_end = None
        self._background = None    # saved canvas pixels for blitting
        self._animated = []

        finite = self.image[np.isfinite(self.image)]
        if finite.size > 0:
            self._value_range = (float(finite.min()), float(finite.max()))
        else:
            self._value_range = (0.0, 1.0)

        self.win = tk.Toplevel(master)
        self.win.title(f"XPCIpy - Image analysis: {title}")
        self.win.geometry(scaled_geometry(self.win, 1100, 720))
        self.win.configure(bg="gray20")
        self.win.bind("<Escape>", lambda _e: self.win.destroy())

        self.mode_var = tk.StringVar(value="profile")
        self.roi_target_var = tk.StringVar(value="signal")
        self.pixel_size_var = tk.StringVar(value=f"{pixel_size_um:g}" if pixel_size_um else "")
        self.width_var = tk.IntVar(value=1)
        self.status_var = tk.StringVar()

        self._build_controls()
        self._build_figures()
        self._set_mode()


    def _build_controls(self):
        """Right-hand panel: mode, pixel size, tool options, results and actions."""
        panel = ttk.Frame(self.win, padding=8)
        panel.pack(side="right", fill="y")

        mode_frame = ttk.LabelFrame(panel, text="Tool", padding=6)
        mode_frame.pack(fill="x", pady=4)
        for text, value in (("Line profile", "profile"), ("CNR / SNR (regions)", "roi")):
            tk.Radiobutton(mode_frame, text=text, value=value, variable=self.mode_var, command=self._set_mode, bg="gray20", fg="white",
                           selectcolor="gray35", activebackground="gray20", activeforeground="white").pack(anchor="w")

        self.px_frame = ttk.Frame(panel)
        self.px_frame.pack(fill="x", pady=4)
        px_label = ttk.Label(self.px_frame, text="Pixel size (µm)")
        px_label.pack(side="left")
        px_entry = ttk.Entry(self.px_frame, textvariable=self.pixel_size_var, width=10)
        px_entry.pack(side="left", padx=6)
        px_entry.bind("<Return>", lambda _e: self._refresh_results())
        px_entry.bind("<FocusOut>", lambda _e: self._refresh_results())
        ToolTip(px_label, "Pixel size of this image, used to show distances in µm. Leave empty to use pixels.")

        self.profile_frame = ttk.LabelFrame(panel, text="Line", padding=6)
        width_label = ttk.Label(self.profile_frame, text="Line width (px)")
        width_label.pack(side="left")
        width_box = tk.Spinbox(self.profile_frame, from_=1, to=_MAX_LINE_WIDTH, increment=2, width=5, textvariable=self.width_var, command=self._on_width_change,
                               bg="gray35", fg="white", buttonbackground="gray35", insertbackground="white")
        width_box.pack(side="left", padx=6)
        width_box.bind("<Return>", lambda _e: self._on_width_change())
        width_box.bind("<FocusOut>", lambda _e: self._on_width_change())
        ToolTip(width_label, "Average this many parallel lines (1 px apart) across the line. Larger widths reduce noise "
                             "without blurring along the profile, use 1 for a single-pixel profile.")

        self.roi_frame = ttk.LabelFrame(panel, text="Region to draw", padding=6)
        for text, value in (("Signal", "signal"), ("Background", "background")):
            tk.Radiobutton(self.roi_frame, text=text, value=value, variable=self.roi_target_var, bg="gray20", fg=_ROI_COLORS[value],
                           selectcolor="gray35", activebackground="gray20", activeforeground="white").pack(anchor="w")

        results_frame = ttk.LabelFrame(panel, text="Results", padding=6)
        results_frame.pack(fill="both", expand=True, pady=4)
        self.results_text = tk.Text(results_frame, width=34, height=14, bg="gray12", fg="white", relief="flat", font=("Consolas", 10))
        self.results_text.pack(fill="both", expand=True)
        self.results_text.config(state="disabled")

        actions = ttk.Frame(panel)
        actions.pack(fill="x", pady=4)
        self.export_button = wg.create_button(actions, "Export profile (CSV)", 0, 0, command=self.export_profile)
        wg.create_button(actions, "Copy results", 1, 0, command=self.copy_results)
        wg.create_button(actions, "Clear", 2, 0, command=self.clear)
        wg.create_button(actions, "Close", 3, 0, command=self.win.destroy)

        ttk.Label(panel, textvariable=self.status_var, wraplength=260, justify="left").pack(fill="x", pady=(8, 0))

    def _build_figures(self):
        """Left-hand side: image (with zoom/pan toolbar) above the profile plot."""
        left = ttk.Frame(self.win)
        left.pack(side="left", fill="both", expand=True)

        self.fig = Figure(figsize=(6, 6.6))
        self.fig.set_facecolor(_FIG_BG)
        self.ax_img = self.fig.add_axes([0.08, 0.36, 0.84, 0.60])
        self.ax_prof = self.fig.add_axes([0.10, 0.07, 0.86, 0.22])
        self.ax_img.imshow(self.image, cmap="gray")
        self.ax_img.set_title(self.title)
        self.ax_img.set_autoscale_on(False)  # drawing a line must never change the view
        for ax in (self.ax_img, self.ax_prof):
            _style_axes(ax)

        self._line_artist, = self.ax_img.plot([], [], color=_LINE_COLOR, lw=1.5)
        self._band_artist, = self.ax_img.plot([], [], color=_LINE_COLOR, lw=0.8, ls="--", alpha=0.8)
        self._handles_artist, = self.ax_img.plot([], [], "o", ms=7, mfc="none", mec=_LINE_COLOR, mew=1.5)
        self._rect_preview = Rectangle((0, 0), 0, 0, fill=False, lw=1.5, ls="--", visible=False)
        self.ax_img.add_patch(self._rect_preview)
        self._prof_artist, = self.ax_prof.plot([], [], color=_LINE_COLOR, lw=1.2)
        self._placeholder = self.ax_prof.text(0.5, 0.5, "Drag a line on the image", color="gray", ha="center", va="center", transform=self.ax_prof.transAxes)
        self.ax_prof.set_ylabel("Value")

        self.canvas = FigureCanvasTkAgg(self.fig, master=left)
        keep_only_last_image(self.canvas)
        self.toolbar = NavigationToolbar2Tk(self.canvas, left, pack_toolbar=False)
        self.toolbar.update()
        self.toolbar.pack(side="bottom", fill="x")
        self.canvas.get_tk_widget().pack(side="top", fill="both", expand=True)

        self.canvas.mpl_connect("button_press_event", self._on_press)
        self.canvas.mpl_connect("motion_notify_event", self._on_motion)
        self.canvas.mpl_connect("button_release_event", self._on_release)
        self._draw_profile()

    def _pixel_size(self):
        """Pixel size in µm, or None when empty or invalid."""
        try:
            value = float(self.pixel_size_var.get().replace(",", "."))
            return value if value > 0 else None
        except ValueError:
            return None

    def _line_width(self):
        """Line width in pixels, as an integer in [1, _MAX_LINE_WIDTH] (1 if the field is invalid)."""
        try:
            return int(np.clip(int(self.width_var.get()), 1, _MAX_LINE_WIDTH))
        except (tk.TclError, ValueError):
            return 1

    def _set_mode(self):
        """Show the controls of the selected tool and explain how to use it."""
        if self.mode_var.get() == "roi":
            self.profile_frame.pack_forget()
            self.roi_frame.pack(fill="x", pady=4, after=self.px_frame)
            self.export_button.state(["disabled"])
            self.status_var.set("Drag a rectangle on the signal region, then on a uniform background region. "
                                "CNR = |mean signal - mean background| / std background, SNR = mean signal / std background.")
        else:
            self.roi_frame.pack_forget()
            self.profile_frame.pack(fill="x", pady=4, after=self.px_frame)
            self.export_button.state(["!disabled"] if self.profile is not None else ["disabled"])
            self.status_var.set("Drag on the image to draw a line. Drag its ends to adjust it, or its middle to move it. "
                                "Hold Shift for horizontal, vertical or 45° lines. Use the toolbar to zoom, deselect it to draw again.")
        self._refresh_results()

    def _toolbar_busy(self):
        """True while zoom or pan is active, so drawing does not interfere with navigation."""
        return bool(self.toolbar.mode)  # empty when no toolbar tool is selected

    def _write_results(self, lines):
        self.results_text.config(state="normal")
        self.results_text.delete("1.0", "end")
        self.results_text.insert("end", "\n".join(lines))
        self.results_text.config(state="disabled")

    def _clamp(self, x, y):
        """Keep a point inside the image (pixel centres span -0.5 ... n - 0.5)."""
        rows, cols = self.image.shape
        return float(np.clip(x, -0.5, cols - 0.5)), float(np.clip(y, -0.5, rows - 0.5))

    def _to_screen(self, point):
        return self.ax_img.transData.transform(point)

    def _hit_test(self, event):
        """What the press grabs: an end of the current line, the line itself, or nothing."""
        if self.line_points is None:
            return None
        # Compare in screen pixels, so the grab distance does not depend on the zoom.
        mouse = (event.x, event.y)
        p0 = self._to_screen(self.line_points[0])
        p1 = self._to_screen(self.line_points[1])
        if _distance(mouse, p0) <= _HANDLE_PICK_PX:
            return "p0"
        if _distance(mouse, p1) <= _HANDLE_PICK_PX:
            return "p1"
        if _distance_to_segment(mouse, p0, p1) <= _LINE_PICK_PX:
            return "move"
        return None

    def _update_line_artists(self, start, end):
        """Place the line, its end handles and (for width > 1) the outline of the averaged band."""
        x0, y0 = start
        x1, y1 = end
        self._line_artist.set_data([x0, x1], [y0, y1])
        self._handles_artist.set_data([x0, x1], [y0, y1])
        width = self._line_width()
        length = np.hypot(x1 - x0, y1 - y0)
        if width > 1 and length > 0:
            # Half-width vector perpendicular to the line: the band is the rectangle around it.
            nx = -(y1 - y0) / length * width / 2.0
            ny = (x1 - x0) / length * width / 2.0
            band_x = [x0 + nx, x1 + nx, x1 - nx, x0 - nx, x0 + nx]
            band_y = [y0 + ny, y1 + ny, y1 - ny, y0 - ny, y0 + ny]
            self._band_artist.set_data(band_x, band_y)
        else:
            self._band_artist.set_data([], [])

    def _start_blit(self, artists):
        """Mark ``artists`` as animated and save the static background once."""
        self._animated = artists
        for artist in artists:
            artist.set_animated(True)
        if self._prof_artist in artists:
            # Fixed limits while dragging: the full image diagonal and value range.
            scale = self._pixel_size()
            if scale is None:
                scale = 1.0
            lo, hi = self._value_range
            if hi > lo:
                margin = 0.05 * (hi - lo)
            else:
                margin = 0.05
            rows, cols = self.image.shape
            self.ax_prof.set_xlim(0, np.hypot(rows, cols) * scale)
            self.ax_prof.set_ylim(lo - margin, hi + margin)
            self._placeholder.set_visible(False)
        self.canvas.draw()
        self._background = self.canvas.copy_from_bbox(self.fig.bbox)

    def _blit(self):
        self.canvas.restore_region(self._background)
        for artist in self._animated:
            artist.axes.draw_artist(artist)
        self.canvas.blit(self.fig.bbox)

    def _stop_blit(self):
        for artist in self._animated:
            artist.set_animated(False)
        self._animated = []
        self._background = None
        
    def _on_press(self, event):
        if event.inaxes is not self.ax_img or event.button != 1 or self._toolbar_busy() or event.xdata is None or event.dblclick:
            return
        point = self._clamp(event.xdata, event.ydata)
        self._drag_start = point
        self._drag_line_before = self.line_points
        self._drag_end = None

        if self.mode_var.get() == "profile":
            grabbed = self._hit_test(event)
            if grabbed is None:
                self._drag_kind = "new"  # start a new line at this point
                self._update_line_artists(point, point)
            else:
                self._drag_kind = grabbed  # 'p0', 'p1' or 'move'
            self._start_blit([self._line_artist, self._band_artist, self._handles_artist, self._prof_artist])
        else:
            self._drag_kind = "rect"
            self._rect_preview.set_edgecolor(_ROI_COLORS[self.roi_target_var.get()])
            self._rect_preview.set_bounds(point[0], point[1], 0, 0)
            self._rect_preview.set_visible(True)
            self._start_blit([self._rect_preview])
        self._blit()

    def _dragged_line(self, event):
        """New end points (start, end) of the line for the current drag and mouse position."""
        point = self._clamp(event.xdata, event.ydata)
        shift_pressed = event.key is not None and "shift" in event.key

        if self._drag_kind == "new":
            start = self._drag_start
            end = point
            if shift_pressed:
                end = self._clamp(*_snap_45(start, point))
            return start, end

        p0, p1 = self._drag_line_before
        if self._drag_kind == "p0":
            new_p0 = point
            if shift_pressed:
                new_p0 = self._clamp(*_snap_45(p1, point))
            return new_p0, p1
        if self._drag_kind == "p1":
            new_p1 = point
            if shift_pressed:
                new_p1 = self._clamp(*_snap_45(p0, point))
            return p0, new_p1

        # 'move': shift both ends by the mouse displacement.
        dx = point[0] - self._drag_start[0]
        dy = point[1] - self._drag_start[1]
        return self._clamp(p0[0] + dx, p0[1] + dy), self._clamp(p1[0] + dx, p1[1] + dy)

    def _on_motion(self, event):
        if self._drag_kind is None:
            self._update_cursor(event)
            return
        if event.inaxes is not self.ax_img or event.xdata is None:
            return

        if self._drag_kind == "rect":
            x0, y0 = self._drag_start
            x1, y1 = self._clamp(event.xdata, event.ydata)
            self._rect_preview.set_bounds(min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0))
            self._drag_end = (x1, y1)
        else:
            start, end = self._dragged_line(event)
            self._drag_end = (start, end)
            self._update_line_artists(start, end)
            if _distance(start, end) >= 1.0:
                # Live profile while dragging.
                distance, values = line_profile(self.image, start, end, width=self._line_width())
                scale = self._pixel_size()
                if scale is None:
                    scale = 1.0
                self._prof_artist.set_data(distance * scale, values)
        self._blit()

    def _on_release(self, event):
        if self._drag_kind is None:
            return
        # Use the release position as the final one.
        if event.inaxes is self.ax_img and event.xdata is not None:
            if self._drag_kind == "rect":
                self._drag_end = self._clamp(event.xdata, event.ydata)
            else:
                self._drag_end = self._dragged_line(event)

        kind = self._drag_kind
        self._drag_kind = None
        self._stop_blit()

        if kind == "rect":
            self._rect_preview.set_visible(False)
            corner = self._drag_end
            if corner is None:
                corner = self._drag_start
            self.set_roi(self.roi_target_var.get(), self._drag_start, corner)
            return

        if self._drag_end is None or _distance(self._drag_end[0], self._drag_end[1]) < 1.0:
            # A click without dragging: keep the previous line.
            if kind == "new":
                self.line_points = self._drag_line_before
                self.status_var.set("Click and drag to draw a line (it must be at least one pixel long).")
            self._sync_line()
            return
        self.set_line(self._drag_end[0], self._drag_end[1])

    def _update_cursor(self, event):
        """Show that the line ends and body can be grabbed."""
        if self.mode_var.get() != "profile" or event.inaxes is not self.ax_img or self._toolbar_busy():
            cursor = ""
        else:
            grabbed = self._hit_test(event)
            if grabbed == "p0" or grabbed == "p1":
                cursor = "sizing"
            elif grabbed == "move":
                cursor = "fleur"
            else:
                cursor = "crosshair"
        widget = self.canvas.get_tk_widget()
        if widget.cget("cursor") != cursor:
            widget.configure(cursor=cursor)


    def set_line(self, start, end):
        """Compute and show the profile between two (x, y) points in pixel coordinates."""
        if np.hypot(end[0] - start[0], end[1] - start[1]) < 1.0:
            self.status_var.set("The line is too short: drag a longer line.")
            return
        start = (float(start[0]), float(start[1]))
        end = (float(end[0]), float(end[1]))
        self.line_points = (start, end)
        self.export_button.state(["!disabled"])
        self._sync_line()

    def _sync_line(self):
        """Recompute the profile of the current line and redraw everything once."""
        if self.line_points is None:
            self.profile = None
            self._line_artist.set_data([], [])
            self._handles_artist.set_data([], [])
            self._band_artist.set_data([], [])
        else:
            start, end = self.line_points
            self.profile = line_profile(self.image, start, end, width=self._line_width())
            self._update_line_artists(start, end)
        self._refresh_results()

    def _on_width_change(self):
        if self.line_points is not None:
            self._sync_line()

    def set_roi(self, which, corner_a, corner_b):
        """Store the 'signal' or 'background' region spanned by two corners and update CNR/SNR."""
        roi = roi_from_corners(self.image.shape, corner_a, corner_b)
        self.rois[which] = roi
        if which in self._roi_patches:
            self._roi_patches[which].remove()
        rows, cols = roi
        self._roi_patches[which] = Rectangle((cols.start - 0.5, rows.start - 0.5), cols.stop - cols.start, rows.stop - rows.start, fill=False, lw=1.5,
                                             ec=_ROI_COLORS[which])
        self.ax_img.add_patch(self._roi_patches[which])
        if which == "signal" and self.rois["background"] is None:
            self.roi_target_var.set("background")
        self._refresh_results()

    def _draw_profile(self):
        """Update the profile plot (data, labels and limits) without recreating it."""
        px = self._pixel_size()
        if px is None:
            self.ax_prof.set_xlabel("Distance (pixels)")
            scale = 1.0
        else:
            self.ax_prof.set_xlabel("Distance (µm)")
            scale = px
        if self.profile is None:
            self._prof_artist.set_data([], [])
            self._placeholder.set_visible(True)
            return
        distance, values = self.profile
        self._placeholder.set_visible(False)
        self._prof_artist.set_data(distance * scale, values)
        self.ax_prof.set_xlim(0, distance[-1] * scale)
        lo = float(values.min())
        hi = float(values.max())
        if hi > lo:
            margin = 0.05 * (hi - lo)
        else:
            margin = 0.05 * max(abs(hi), 1.0)  # flat profile: small margin around its value
        self.ax_prof.set_ylim(lo - margin, hi + margin)

    def _profile_lines(self):
        if self.profile is None:
            return ["Line profile", "", "Drag a line on the image."]
        distance, values = self.profile
        px = self._pixel_size()
        (x0, y0), (x1, y1) = self.line_points
        length = f"{distance[-1] * px:.3g} µm" if px else f"{distance[-1]:.1f} px"
        return ["Line profile", "", f"From (x, y) = ({x0:.1f}, {y0:.1f})", f"To   (x, y) = ({x1:.1f}, {y1:.1f})", f"Length : {length}",
                f"Width  : {self._line_width()} px", f"Samples: {values.size}", "", f"Min    : {values.min():.5g}", f"Max    : {values.max():.5g}",
                f"Mean   : {values.mean():.5g}", f"Contrast (max-min)/(max+min): {self._michelson(values):.4g}"]

    def _michelson(self, values):
        """Michelson contrast (max - min) / (max + min) of the values."""
        total = values.max() + values.min()
        return (values.max() - values.min()) / total if total != 0 else float("nan")

    def _roi_lines(self):
        lines = ["CNR / SNR", ""]
        for which in ("signal", "background"):
            roi = self.rois[which]
            if roi is None:
                lines.append(f"{which.capitalize()}: not drawn yet")
                continue
            s = roi_statistics(self.image, roi)
            rows, cols = roi
            lines += [f"{which.capitalize()} ({s['n']} px, rows {rows.start}-{rows.stop - 1}, cols {cols.start}-{cols.stop - 1})",
                      f"  mean {s['mean']:.5g}   std {s['std']:.4g}"]
        if self.rois["signal"] is not None and self.rois["background"] is not None:
            lines += ["", f"CNR = {cnr(self.image, self.rois['signal'], self.rois['background']):.4g}",
                      f"SNR = {snr(self.image, self.rois['signal'], self.rois['background']):.4g}"]
        return lines

    def _refresh_results(self):
        self._draw_profile()
        self._write_results(self._roi_lines() if self.mode_var.get() == "roi" else self._profile_lines())
        self.canvas.draw_idle()


    def clear(self):
        """Remove the line and both regions."""
        for patch in self._roi_patches.values():
            patch.remove()
        self._roi_patches = {}
        self.rois = {"signal": None, "background": None}
        self.roi_target_var.set("signal")
        self.line_points = None
        self._sync_line()
        self._set_mode()

    def copy_results(self):
        """Copy the results shown in the panel to the clipboard."""
        self.win.clipboard_clear()
        self.win.clipboard_append(self.results_text.get("1.0", "end").strip())
        self.status_var.set("Results copied to the clipboard.")

    def export_profile(self):
        """Save the current profile as a CSV file (distance in pixels and µm, value)."""
        if self.profile is None:
            messagebox.showinfo("Export profile", "Drag a line on the image first.", parent=self.win)
            return
        path = filedialog.asksaveasfilename(parent=self.win, defaultextension=".csv", filetypes=[("CSV file", "*.csv")], initialfile="profile.csv")
        if not path:
            return
        distance, values = self.profile
        px = self._pixel_size()
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if px is None:
                writer.writerow(["distance_px", "value"])
            else:
                writer.writerow(["distance_px", "distance_um", "value"])
            for i in range(len(values)):
                d = distance[i]
                v = values[i]
                if px is None:
                    writer.writerow([f"{d:.6g}", f"{v:.8g}"])
                else:
                    writer.writerow([f"{d:.6g}", f"{d * px:.6g}", f"{v:.8g}"])
        self.status_var.set(f"Profile saved ({values.size} samples).")
