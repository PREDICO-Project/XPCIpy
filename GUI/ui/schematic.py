"""Live sketch of the experimental setup (source, object, gratings, detector) with its distances."""

import tkinter as tk

from GUI.ui.styles import ui_scale

_BG = "gray20"
_AXIS = "gray45"
_TEXT = "white"
_DIM = "gray70"
_BEAM = "#5178a2"
_COLORS = {"Source": "#f9c834", "Object": "#fa3f11", "G1": "#3cdb10", "G2": "#3cdb10", "Detector": "#cbc5c5"}


class SetupSchematic(tk.Canvas):
    """
    Sketch of the beam line, redrawn whenever the geometry changes.

    Elements are placed proportionally to their distance from the source (symbol sizes are not
    to scale), with the distance between neighbours written above the beam. It only displays
    numbers computed elsewhere.

    Args:
        master (tk.Misc): Parent widget.
        height (int): Height in pixels at 100 % screen scaling.
    """

    def __init__(self, master, height=120):
        self._scale = ui_scale(master)
        super().__init__(master, height=int(height * self._scale), bg=_BG, highlightthickness=0)
        self._positions = {}
        self._conical = True
        self.bind("<Configure>", lambda _e: self.redraw())

    def update_geometry(self, positions, conical):
        """
        Set the elements and redraw.

        Args:
            positions (dict): Element name -> distance from the source (cm), e.g. {'Source': 0, 'Object': 80, 'G1': 100}. Names containing 'G1', 'G2', 'Object', 'Detector' or 'Source' get their own symbol.
            conical (bool): Draw a diverging cone (True) or a parallel beam (False).
        """
        self._positions = {}
        for name in positions:
            if positions[name] is not None:
                self._positions[name] = float(positions[name])
        self._conical = bool(conical)
        self.redraw()

    def _kind(self, name):
        """Type of element (Source, Object, G1, G2 or Detector) from its name."""
        for kind in ("Source", "Object", "G1", "G2", "Detector"):
            if kind in name:
                return kind
        return "Object"

    def redraw(self):
        """Draw the beam line for the current geometry and canvas size."""
        self.delete("all")
        if len(self._positions) < 2:
            return
        s = self._scale  # screen scaling (1.0 at 100 %)
        width = max(self.winfo_width(), 200)
        height = int(self.cget("height"))
        margin = 40 * s
        axis_y = height * 0.48   # vertical position of the beam axis
        half = height * 0.22     # half height of the beam at the detector

        # Elements sorted by distance from the source.
        items = []
        for name in self._positions:
            items.append([self._positions[name], name])
        items.sort()
        z_max = max(items[-1][0], 1e-9)

        # Horizontal position on the canvas of each element, proportional to its distance.
        x_of = {}
        for z, name in items:
            x_of[name] = margin + (width - 2 * margin) * max(z, 0.0) / z_max

        # Beam: a cone from the source point, or a parallel band.
        x0 = margin
        x1 = width - margin
        if self._conical:
            self.create_polygon(x0, axis_y, x1, axis_y - half, x1, axis_y + half, fill=_BEAM, outline="")
        else:
            self.create_rectangle(x0, axis_y - half * 0.6, x1, axis_y + half * 0.6, fill=_BEAM, outline="")
        self.create_line(x0, axis_y, x1, axis_y, fill=_AXIS, dash=(3, 3))

        font = ("Segoe UI", 9)
        for i in range(len(items)):
            name = items[i][1]
            x = x_of[name]
            kind = self._kind(name)
            color = _COLORS[kind]
            # Half height of the beam at this position (grows along the cone).
            if self._conical:
                beam_half = half * (x - x0) / (x1 - x0)
            else:
                beam_half = half * 0.6
            h = max(beam_half, 6 * s) + 6 * s
            if kind == "Source":
                r = 5 * s
                self.create_oval(x - r, axis_y - r, x + r, axis_y + r, fill=color, outline="")
            elif kind == "Object":
                r = min(h * 0.6, 10 * s)
                self.create_oval(x - r, axis_y - r, x + r, axis_y + r, fill=color, outline="")
            elif kind in ("G1", "G2"):
                # A grating: a line of short bars.
                n_bars = 7
                for k in range(n_bars):
                    y = axis_y - h + (2 * h) * (k + 0.5) / n_bars
                    self.create_line(x, y - h / n_bars * 0.6, x, y + h / n_bars * 0.6, fill=color, width=3 * s)
            else:
                self.create_rectangle(x - 3 * s, axis_y - h, x + 3 * s, axis_y + h, fill=color, outline="")
            # Alternate label heights so that close elements remain readable.
            if i % 2 == 0:
                label_y = axis_y + half + 12 * s
            else:
                label_y = axis_y + half + 24 * s
            self.create_text(x, label_y, text=name, fill=color, font=font)

        # Distances between neighbours, written above the beam.
        for i in range(len(items) - 1):
            za, name_a = items[i]
            zb, name_b = items[i + 1]
            xa = x_of[name_a]
            xb = x_of[name_b]
            y = axis_y - half - 12 * s
            self.create_line(xa, y + 6 * s, xb, y + 6 * s, fill=_DIM, arrow="both", arrowshape=(5 * s, 6 * s, 2 * s))
            self.create_text((xa + xb) / 2, y - 4 * s, text=f"{zb - za:.3g} cm", fill=_TEXT, font=font)
