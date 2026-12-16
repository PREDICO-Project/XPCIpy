"""
Mixin class for PCSim_gui. Objects of the Inline and Talbot-Lau tabs: specs, validation, construction and the object manager window.
"""

import os
import json
import copy
import tkinter as tk
from tkinter import ttk, messagebox
from GUI.ui.widgets import Widget as wg
import src.PCSim.Objects as obj


class ObjectManager:

    def apply_changes(self):
        self._params_window.destroy()

    def _default_material_name(self):
        if self.material_file_options:
            return self.material_file_options[0]
        return "None"

    def _normalize_material_name(self, material_name):
        return os.path.splitext(str(material_name).strip())[0]

    def _legacy_inline_object_spec(self):
        return {
            "type": self.i_Object.get() or "Sphere",
            "position_cm": float(self.i_DSO.get()),
            "outer_radius": float(self.i_outer_radius.get()),
            "inner_radius": float(self.i_inner_radius.get()),
            "xshift": int(self.i_xshift.get()),
            "yshift": int(self.i_yshift.get()),
            "material": self.i_material.get() or self._default_material_name(),
            "orientation": self.i_orientation.get() or "Vertical",
            "is_insert": False,
        }

    def _legacy_tl_object_spec(self):
        return {
            "type": self.TL_Object.get() or "Sphere",
            "distance_to_g1_cm": float(self.TL_DOG1.get()),
            "outer_radius": float(self.TL_radius.get()),
            "inner_radius": float(self.TL_inner_radius.get()),
            "xshift": int(self.TL_xshift.get()),
            "yshift": int(self.TL_yshift.get()),
            "material": self.TL_material.get() or self._default_material_name(),
            "orientation": self.TL_orientation.get() or "Vertical",
            "is_insert": False,
            "scattering": 0.0,
            "side": "before",
        }

    def _sort_object_specs(self, objects_data, mode):
        objects_copy = copy.deepcopy(objects_data)
        if mode == "inline":
            return sorted(objects_copy, key=lambda item: float(item.get("position_cm", 0.0)))
        return sorted(objects_copy, key=lambda item: -float(item.get("distance_to_g1_cm", 0.0)))

    def _normalize_object_specs(self, objects_data, mode):
        if mode == "inline":
            fallback = self._legacy_inline_object_spec()
            position_key = "position_cm"
        else:
            fallback = self._legacy_tl_object_spec()
            position_key = "distance_to_g1_cm"

        normalized = []
        for raw in objects_data or []:
            if not isinstance(raw, dict):
                continue
            normalized.append({
                "type": str(raw.get("type", fallback["type"])).strip() or fallback["type"],
                position_key: float(raw.get(position_key, fallback[position_key])),
                "outer_radius": float(raw.get("outer_radius", fallback["outer_radius"])),
                "inner_radius": float(raw.get("inner_radius", fallback["inner_radius"])),
                "width": float(raw.get("width", fallback.get("width", fallback["outer_radius"]))),
                "thickness": float(raw.get("thickness", fallback.get("thickness", fallback["outer_radius"]))),
                "slit_width": float(raw.get("slit_width", fallback.get("slit_width", 10.0))),
                "center_distance": float(raw.get("center_distance", fallback.get("center_distance", 40.0))),
                "screen_thickness": float(raw.get("screen_thickness", fallback.get("screen_thickness", 50.0))),
                "slit_height": raw.get("slit_height", fallback.get("slit_height")),
                "blocked_side": str(raw.get("blocked_side", fallback.get("blocked_side", "left"))),
                "edge_offset_um": float(raw.get("edge_offset_um", fallback.get("edge_offset_um", 0.0))),
                "center_x": float(raw.get("center_x", fallback.get("center_x", 0.0))),
                "center_y": float(raw.get("center_y", fallback.get("center_y", 0.0))),
                "background_material": str(raw.get("background_material", fallback.get("background_material", fallback["material"]))),
                "inserts": copy.deepcopy(raw.get("inserts", fallback.get("inserts", []))),
                "xshift": int(raw.get("xshift", fallback["xshift"])),
                "yshift": int(raw.get("yshift", fallback["yshift"])),
                "material": str(raw.get("material", fallback["material"])).strip() or fallback["material"],
                "orientation": str(raw.get("orientation", fallback["orientation"])).strip() or fallback["orientation"],
                "is_insert": bool(raw.get("is_insert", fallback.get("is_insert", False))),
                "scattering": float(raw.get("scattering", fallback.get("scattering", 0.0))),
                "side": str(raw.get("side", fallback.get("side", "before"))),
            })

        if not normalized:
            normalized = [fallback]

        return self._sort_object_specs(normalized, mode)

    def _format_sim_object_display(self, spec, idx, mode):
        object_type = spec.get("type", "Sphere")
        material = self._normalize_material_name(spec.get("material", "")) or "?"
        radius = float(spec.get("outer_radius", 0.0))
        if object_type == "Cylinder":
            geometry_txt = (
                f"Cylinder Ro={radius:.2f} um, Ri={float(spec.get('inner_radius', 0.0)):.2f} um, "
                f"{spec.get('orientation', 'Vertical')}"
            )
        elif object_type == "Wedge":
            geometry_txt = (
                f"Wedge W={float(spec.get('width', 0.0)):.2f} um, "
                f"T={float(spec.get('thickness', 0.0)):.2f} um"
            )
        elif object_type == "Disk":
            geometry_txt = f"Disk R={radius:.2f} um, T={float(spec.get('thickness', 0.0)):.2f} um"
        elif object_type == "DoubleSlit":
            geometry_txt = (
                f"DoubleSlit W={float(spec.get('slit_width', 0.0)):.2f} um, "
                f"D={float(spec.get('center_distance', 0.0)):.2f} um"
            )
        elif object_type == "KnifeEdge":
            geometry_txt = (
                f"KnifeEdge {spec.get('orientation', 'vertical')}, "
                f"{spec.get('blocked_side', 'left')}"
            )
        elif object_type == "CT_phantom":
            geometry_txt = f"CT phantom R={radius:.2f} um, T={float(spec.get('thickness', 0.0)):.2f} um"
        else:
            geometry_txt = f"Sphere R={radius:.2f} um"

        if mode == "inline":
            position_txt = f"z={float(spec.get('position_cm', 0.0)):.3f} cm"
        else:
            side_txt = "after" if spec.get("side", "before") == "after" else "before"
            position_txt = f"{float(spec.get('distance_to_g1_cm', 0.0)):.3f} cm {side_txt} G1"

        insert_tag = " | insert" if bool(spec.get("is_insert", False)) else ""
        if mode == "tl" and float(spec.get("scattering", 0.0)) > 0:
            insert_tag += f" | scattering {float(spec['scattering']):g} urad²/um"
        return f"{idx + 1:02d} | {position_txt} | {geometry_txt} | {material}{insert_tag}"

    def _objects_summary_text(self, objects_data, mode):
        if not objects_data:
            return "No objects configured."
        if len(objects_data) == 1:
            return self._format_sim_object_display(objects_data[0], 0, mode)
        return f"{len(objects_data)} objects. First: {self._format_sim_object_display(objects_data[0], 0, mode)}"

    def _sync_inline_legacy_from_objects(self):
        self.inline_objects_data = self._normalize_object_specs(self.inline_objects_data, mode="inline")
        primary = self.inline_objects_data[0]
        self.i_Object.set(primary["type"])
        self.i_DSO.set(float(primary["position_cm"]))
        self.i_outer_radius.set(float(primary["outer_radius"]))
        self.i_inner_radius.set(float(primary["inner_radius"]))
        self.i_xshift.set(int(primary["xshift"]))
        self.i_yshift.set(int(primary["yshift"]))
        self.i_material.set(primary["material"])
        self.i_orientation.set(primary["orientation"])
        self.inline_objects_summary_var.set(self._objects_summary_text(self.inline_objects_data, mode="inline"))

    def _sync_tl_legacy_from_objects(self):
        self.tl_objects_data = self._normalize_object_specs(self.tl_objects_data, mode="tl")
        primary = self.tl_objects_data[0]
        self.TL_Object.set(primary["type"])
        self.TL_DOG1.set(float(primary["distance_to_g1_cm"]))
        self.TL_radius.set(float(primary["outer_radius"]))
        self.TL_inner_radius.set(float(primary["inner_radius"]))
        self.TL_xshift.set(int(primary["xshift"]))
        self.TL_yshift.set(int(primary["yshift"]))
        self.TL_material.set(primary["material"])
        self.TL_orientation.set(primary["orientation"])
        self.tl_objects_summary_var.set(self._objects_summary_text(self.tl_objects_data, mode="tl"))
        self.update_TL_schematic()

    def _validate_object_spec(self, spec, mode):
        object_type = str(spec.get("type", "")).strip()
        outer_radius = float(spec.get("outer_radius", 0.0))
        inner_radius = float(spec.get("inner_radius", 0.0))
        material = str(spec.get("material", "")).strip()

        if object_type not in self.Object_OPTIONS:
            raise ValueError(f"Unsupported object type: {object_type}")
        if not material or material == "None":
            raise ValueError("Each object requires a material.")

        if mode == "inline":
            position_cm = float(spec.get("position_cm", 0.0))
            detector_z = float(self.i_DSO.get()) + float(self.i_DOD.get())
            if position_cm <= 0:
                raise ValueError("Inline object position must be > 0 cm.")
            if detector_z > 0 and position_cm >= detector_z:
                raise ValueError("Inline object position must be before the detector plane.")
        else:
            dog1_cm = float(spec.get("distance_to_g1_cm", 0.0))
            dsg1_cm = float(self.TL_DSO.get())
            dg1g2_cm = float(self.TL_DOD.get())
            side = spec.get("side", "before")
            if side not in ("before", "after"):
                raise ValueError("TL object position must be before or after G1.")
            if dog1_cm <= 0:
                raise ValueError("TL object distance to G1 must be > 0 cm.")
            if side == "before" and dsg1_cm > 0 and dog1_cm >= dsg1_cm:
                raise ValueError("TL object distance to G1 must be smaller than Source-G1 distance.")
            if side == "after" and dg1g2_cm > 0 and dog1_cm >= dg1g2_cm:
                raise ValueError(f"An object after G1 must be closer to G1 than G2 (G1-G2 distance {dg1g2_cm:.3f} cm).")
            if float(spec.get("scattering", 0.0)) < 0:
                raise ValueError("Small-angle scattering must be >= 0 (0 = no dark field).")

        if object_type == "Sphere":
            if outer_radius <= 0:
                raise ValueError("Sphere radius must be > 0.")
            if inner_radius < 0:
                raise ValueError("Sphere inner radius cannot be negative.")
            if inner_radius >= outer_radius:
                raise ValueError("Sphere inner radius must be smaller than outer radius.")
            return

        if object_type == "Wedge":
            if float(spec.get("width", 0.0)) <= 0:
                raise ValueError("Wedge width must be > 0.")
            if float(spec.get("thickness", 0.0)) <= 0:
                raise ValueError("Wedge thickness must be > 0.")
            return

        if object_type == "Disk":
            if outer_radius <= 0 or float(spec.get("thickness", 0.0)) <= 0:
                raise ValueError("Disk radius and thickness must be > 0.")
            return

        if object_type == "DoubleSlit":
            for key in ("slit_width", "center_distance", "screen_thickness"):
                if float(spec.get(key, 0.0)) <= 0:
                    raise ValueError(f"DoubleSlit {key} must be > 0.")
            slit_height = spec.get("slit_height")
            if slit_height not in (None, "") and float(slit_height) <= 0:
                raise ValueError("DoubleSlit slit height must be > 0.")
            return

        if object_type == "KnifeEdge":
            if float(spec.get("screen_thickness", 0.0)) <= 0:
                raise ValueError("KnifeEdge screen thickness must be > 0.")
            orientation = str(spec.get("orientation", "")).lower()
            blocked_side = str(spec.get("blocked_side", "")).lower()
            if orientation not in ("vertical", "horizontal"):
                raise ValueError("KnifeEdge orientation must be vertical or horizontal.")
            valid_sides = ("left", "right") if orientation == "vertical" else ("up", "down")
            if blocked_side not in valid_sides:
                raise ValueError(f"KnifeEdge blocked side must be one of: {', '.join(valid_sides)}.")
            return

        if object_type == "CT_phantom":
            if outer_radius <= 0 or float(spec.get("thickness", 0.0)) <= 0:
                raise ValueError("CT phantom radius and thickness must be > 0.")
            if not isinstance(spec.get("inserts", []), list):
                raise ValueError("CT phantom inserts must be a list.")
            return

        if outer_radius <= 0:
            raise ValueError("Cylinder outer radius must be > 0.")
        if inner_radius < 0:
            raise ValueError("Cylinder inner radius cannot be negative.")
        if inner_radius >= outer_radius:
            raise ValueError("Cylinder inner radius must be smaller than outer radius.")
        if str(spec.get("orientation", "")).strip() not in ("Horizontal", "Vertical"):
            raise ValueError("Cylinder orientation must be Horizontal or Vertical.")

    def _validate_object_collection(self, objects_data, mode):
        if not objects_data:
            raise ValueError("Configure at least one object.")
        for spec in self._normalize_object_specs(objects_data, mode):
            self._validate_object_spec(spec, mode)

    def _build_inline_objects(self, n, pixel_size):
        objects = []
        for spec in self._normalize_object_specs(self.inline_objects_data, mode="inline"):
            material = self._normalize_material_name(spec["material"])
            if spec["type"] == "Sphere":
                current = obj.Sphere(
                    n, spec["inner_radius"], spec["outer_radius"], pixel_size, material,
                    spec["position_cm"], spec["xshift"], spec["yshift"],
                )
            elif spec["type"] == "Wedge":
                current = obj.Wedge(
                    n, spec["width"], spec["thickness"], pixel_size, material,
                    spec["position_cm"], spec["xshift"], spec["yshift"],
                )
            elif spec["type"] == "Disk":
                current = obj.Disk(n, spec["outer_radius"], spec["thickness"], pixel_size, material, spec["position_cm"], spec["xshift"], spec["yshift"])
            elif spec["type"] == "DoubleSlit":
                current = obj.DoubleSlit(n, spec["slit_width"], spec["center_distance"], spec["screen_thickness"], pixel_size, material, spec["position_cm"], spec.get("slit_height"), spec["xshift"], spec["yshift"])
            elif spec["type"] == "KnifeEdge":
                current = obj.KnifeEdge(n, pixel_size, material, spec["position_cm"], spec["orientation"], spec["blocked_side"], spec["screen_thickness"], spec["edge_offset_um"], spec["xshift"], spec["yshift"])
            elif spec["type"] == "CT_phantom":
                current = obj.CT_phantom(n, spec["outer_radius"], spec["thickness"], pixel_size, material, spec["inserts"], spec["position_cm"], (spec["center_x"], spec["center_y"]), spec["xshift"], spec["yshift"])
            else:
                current = obj.Cylinder(
                    n, spec["outer_radius"], spec["inner_radius"], spec["orientation"],
                    pixel_size, material, spec["position_cm"], spec["xshift"], spec["yshift"],
                )
            current.is_insert = bool(spec.get("is_insert", False))
            objects.append(current)
        return objects

    def _tl_object_dso(self, spec, dsg1_cm):
        """Distance from the source to a TL object in cm, the object is before or after G1 (spec key 'side')."""
        if spec.get("side", "before") == "after":
            return float(dsg1_cm) + float(spec["distance_to_g1_cm"])
        return float(dsg1_cm) - float(spec["distance_to_g1_cm"])

    def _build_tl_objects(self, n, pixel_size, dsg1_cm):
        objects = []
        for spec in self._normalize_object_specs(self.tl_objects_data, mode="tl"):
            material = self._normalize_material_name(spec["material"])
            dso_cm = self._tl_object_dso(spec, dsg1_cm)
            if spec["type"] == "Sphere":
                current = obj.Sphere(
                    n, spec["inner_radius"], spec["outer_radius"], pixel_size, material,
                    dso_cm, spec["xshift"], spec["yshift"],
                )
            elif spec["type"] == "Wedge":
                current = obj.Wedge(
                    n, spec["width"], spec["thickness"], pixel_size, material,
                    dso_cm, spec["xshift"], spec["yshift"],
                )
            elif spec["type"] == "Disk":
                current = obj.Disk(n, spec["outer_radius"], spec["thickness"], pixel_size, material, dso_cm, spec["xshift"], spec["yshift"])
            elif spec["type"] == "DoubleSlit":
                current = obj.DoubleSlit(n, spec["slit_width"], spec["center_distance"], spec["screen_thickness"], pixel_size, material, dso_cm, spec.get("slit_height"), spec["xshift"], spec["yshift"])
            elif spec["type"] == "KnifeEdge":
                current = obj.KnifeEdge(n, pixel_size, material, dso_cm, spec["orientation"], spec["blocked_side"], spec["screen_thickness"], spec["edge_offset_um"], spec["xshift"], spec["yshift"])
            elif spec["type"] == "CT_phantom":
                current = obj.CT_phantom(n, spec["outer_radius"], spec["thickness"], pixel_size, material, spec["inserts"], dso_cm, (spec["center_x"], spec["center_y"]), spec["xshift"], spec["yshift"])
            else:
                current = obj.Cylinder(
                    n, spec["outer_radius"], spec["inner_radius"], spec["orientation"],
                    pixel_size, material, dso_cm, spec["xshift"], spec["yshift"],
                )
            current.is_insert = bool(spec.get("is_insert", False))
            current.scattering = float(spec.get("scattering", 0.0)) # urad^2/um, dark field
            objects.append(current)
        return objects

    def _open_object_manager(self, mode):
        if mode == "inline":
            title = "Inline Object Manager"
            position_label = "Position from source (cm)"
            position_key = "position_cm"
            working_objects = self._normalize_object_specs(self.inline_objects_data, mode="inline")
            commit_changes = lambda data: self._commit_inline_objects(data)
            fallback_spec = self._legacy_inline_object_spec()
        else:
            title = "TL Object Manager"
            position_label = "Distance Object-G1 (cm)"
            position_key = "distance_to_g1_cm"
            working_objects = self._normalize_object_specs(self.tl_objects_data, mode="tl")
            commit_changes = lambda data: self._commit_tl_objects(data)
            fallback_spec = self._legacy_tl_object_spec()

        window = tk.Toplevel(self.master)
        window.title(title)
        window.grid_columnconfigure(0, weight=1)
        window.grid_rowconfigure(0, weight=1)

        root = ttk.Frame(window, padding=10)
        root.grid(row=0, column=0, sticky="nsew")
        root.grid_columnconfigure(0, weight=1)
        root.grid_columnconfigure(1, weight=1)
        root.grid_rowconfigure(0, weight=1)

        list_frame = ttk.LabelFrame(root, text="Configured objects", padding=8)
        list_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        list_frame.grid_columnconfigure(0, weight=1)
        list_frame.grid_rowconfigure(0, weight=1)

        listbox = tk.Listbox(
            list_frame,
            height=10,
            exportselection=False,
            bg="#2a2a2a",
            fg="white",
            selectbackground="#555555",
            selectforeground="white",
        )
        listbox.grid(row=0, column=0, columnspan=2, sticky="nsew", pady=(0, 8))

        editor = ttk.LabelFrame(root, text="Object editor", padding=8)
        editor.grid(row=0, column=1, sticky="nsew")
        editor.grid_columnconfigure(1, weight=1)

        type_var = tk.StringVar(value=fallback_spec["type"])
        position_var = tk.DoubleVar(value=float(fallback_spec[position_key]))
        outer_radius_var = tk.DoubleVar(value=float(fallback_spec["outer_radius"]))
        inner_radius_var = tk.DoubleVar(value=float(fallback_spec["inner_radius"]))
        width_var = tk.DoubleVar(value=float(fallback_spec.get("width", fallback_spec["outer_radius"])))
        thickness_var = tk.DoubleVar(value=float(fallback_spec.get("thickness", fallback_spec["outer_radius"])))
        slit_width_var = tk.DoubleVar(value=float(fallback_spec.get("slit_width", 10.0)))
        center_distance_var = tk.DoubleVar(value=float(fallback_spec.get("center_distance", 40.0)))
        screen_thickness_var = tk.DoubleVar(value=float(fallback_spec.get("screen_thickness", 50.0)))
        slit_height_var = tk.StringVar(value=str(fallback_spec.get("slit_height", "")))
        blocked_side_var = tk.StringVar(value=fallback_spec.get("blocked_side", "left"))
        edge_offset_var = tk.DoubleVar(value=float(fallback_spec.get("edge_offset_um", 0.0)))
        center_x_var = tk.DoubleVar(value=float(fallback_spec.get("center_x", 0.0)))
        center_y_var = tk.DoubleVar(value=float(fallback_spec.get("center_y", 0.0)))
        inserts_var = tk.StringVar(value=json.dumps(fallback_spec.get("inserts", [])))
        xshift_var = tk.IntVar(value=int(fallback_spec["xshift"]))
        yshift_var = tk.IntVar(value=int(fallback_spec["yshift"]))
        material_var = tk.StringVar(value=fallback_spec["material"] or self._default_material_name())
        orientation_var = tk.StringVar(value=fallback_spec["orientation"])
        is_insert_var = tk.BooleanVar(value=bool(fallback_spec.get("is_insert", False)))
        scattering_var = tk.DoubleVar(value=float(fallback_spec.get("scattering", 0.0)))
        side_var = tk.StringVar(value="After G1" if fallback_spec.get("side") == "after" else "Before G1")

        wg.create_label_combobox(editor, "Geometry", self.Object_OPTIONS, 0, 0, textvariable=type_var)
        wg.create_label_entry(editor, position_label, 1, 0, textvariable=position_var)
        side_label, side_box = wg.create_label_combobox(editor, "Position", ["Before G1", "After G1"], 2, 0, textvariable=side_var)
        self.add_tooltip(side_label, "Before G1: between the source and G1. After G1: between G1 and G2. "
                                     "The DPC and dark field are largest just before G1 and decrease towards the source and towards G2.")
        if mode != "tl":
            side_label.grid_remove()
            side_box.grid_remove()
        outer_radius_label, outer_radius_entry = wg.create_label_entry(
            editor, "Radius / outer radius (um)", 3, 0, textvariable=outer_radius_var
        )
        inner_radius_label, inner_radius_entry = wg.create_label_entry(
            editor, "Inner radius (um)", 4, 0, textvariable=inner_radius_var
        )
        width_label, width_entry = wg.create_label_entry(editor, "Wedge width (um)", 5, 0, textvariable=width_var)
        thickness_label, thickness_entry = wg.create_label_entry(editor, "Wedge thickness (um)", 6, 0, textvariable=thickness_var)
        slit_width_label, slit_width_entry = wg.create_label_entry(editor, "Slit width (um)", 7, 0, textvariable=slit_width_var)
        center_distance_label, center_distance_entry = wg.create_label_entry(editor, "Slit center distance (um)", 8, 0, textvariable=center_distance_var)
        screen_thickness_label, screen_thickness_entry = wg.create_label_entry(editor, "Screen thickness (um)", 9, 0, textvariable=screen_thickness_var)
        slit_height_label, slit_height_entry = wg.create_label_entry(editor, "Slit height (um, optional)", 10, 0, textvariable=slit_height_var)
        edge_offset_label, edge_offset_entry = wg.create_label_entry(editor, "Edge offset (um)", 11, 0, textvariable=edge_offset_var)
        center_x_label, center_x_entry = wg.create_label_entry(editor, "CT center X (um)", 12, 0, textvariable=center_x_var)
        center_y_label, center_y_entry = wg.create_label_entry(editor, "CT center Y (um)", 13, 0, textvariable=center_y_var)
        inserts_label, inserts_entry = wg.create_label_entry(editor, "CT inserts (JSON)", 14, 0, textvariable=inserts_var)
        inserts_button = wg.create_button(
            editor, "Edit inserts...", 15, 0,
            command=lambda: open_insert_editor(),
        )
        orientation_label, orientation_box = wg.create_label_combobox(editor, "Orientation", ["Horizontal", "Vertical"], 16, 0, textvariable=orientation_var)
        blocked_side_label, blocked_side_box = wg.create_label_combobox(editor, "Blocked side", ["left", "right", "up", "down"], 17, 0, textvariable=blocked_side_var)
        wg.create_label_entry(editor, "X shift (pixels)", 18, 0, textvariable=xshift_var)
        wg.create_label_entry(editor, "Y shift (pixels)", 19, 0, textvariable=yshift_var)
        wg.create_label_combobox(editor, "Material", self.material_file_options, 20, 0, textvariable=material_var)
        scattering_label, scattering_entry = wg.create_label_entry(editor, "Small-angle scattering (µrad²/µm)", 21, 0, textvariable=scattering_var)
        self.add_tooltip(scattering_label, "Dark field of the microstructure (Talbot-Lau only). Variance of the scattering angle per micrometer "
                                           "of thickness. It reduces the visibility by exp(-2π² z² s t / p2²), z = object-G2 distance after G1 "
                                           "or G1-G2 distance × source-object / source-G1 before G1, "
                                           "t = thickness. Example: s = 0.5, t = 100 µm, z = 10 cm and p2 = 3 µm give a dark field "
                                           "of 0.33. 0 = no dark field.")
        if mode != "tl":
            scattering_label.grid_remove()
            scattering_entry.grid_remove()
        ttk.Checkbutton(editor, text="Use as insert (replace base thickness)", variable=is_insert_var).grid(
            row=22, column=0, columnspan=2, sticky="w", padx=10, pady=(6, 0)
        )

        validation_var = tk.StringVar(value="")
        validation_lbl = ttk.Label(
            editor, textvariable=validation_var,
            foreground="tomato", wraplength=230, justify="left"
        )
        validation_lbl.grid(row=23, column=0, columnspan=2, sticky="ew", padx=10, pady=(4, 0))

        selected_index = {"value": 0 if working_objects else None}

        def editor_from_spec(spec):
            type_var.set(spec.get("type", fallback_spec["type"]))
            position_var.set(float(spec.get(position_key, fallback_spec[position_key])))
            outer_radius_var.set(float(spec.get("outer_radius", fallback_spec["outer_radius"])))
            inner_radius_var.set(float(spec.get("inner_radius", fallback_spec["inner_radius"])))
            width_var.set(float(spec.get("width", fallback_spec.get("width", fallback_spec["outer_radius"]))))
            thickness_var.set(float(spec.get("thickness", fallback_spec.get("thickness", fallback_spec["outer_radius"]))))
            slit_width_var.set(float(spec.get("slit_width", 10.0)))
            center_distance_var.set(float(spec.get("center_distance", 40.0)))
            screen_thickness_var.set(float(spec.get("screen_thickness", 50.0)))
            slit_height_var.set("" if spec.get("slit_height") in (None, "") else str(spec.get("slit_height")))
            blocked_side_var.set(spec.get("blocked_side", "left"))
            edge_offset_var.set(float(spec.get("edge_offset_um", 0.0)))
            center_x_var.set(float(spec.get("center_x", 0.0)))
            center_y_var.set(float(spec.get("center_y", 0.0)))
            inserts_var.set(json.dumps(spec.get("inserts", [])))
            xshift_var.set(int(spec.get("xshift", fallback_spec["xshift"])))
            yshift_var.set(int(spec.get("yshift", fallback_spec["yshift"])))
            material_var.set(spec.get("material", fallback_spec["material"]))
            orientation_var.set(spec.get("orientation", fallback_spec["orientation"]))
            is_insert_var.set(bool(spec.get("is_insert", fallback_spec.get("is_insert", False))))
            scattering_var.set(float(spec.get("scattering", 0.0)))
            side_var.set("After G1" if spec.get("side") == "after" else "Before G1")

        def spec_from_editor():
            return {
                "type": type_var.get().strip() or fallback_spec["type"],
                position_key: float(position_var.get()),
                "outer_radius": float(outer_radius_var.get()),
                "inner_radius": float(inner_radius_var.get()),
                "width": float(width_var.get()),
                "thickness": float(thickness_var.get()),
                "slit_width": float(slit_width_var.get()),
                "center_distance": float(center_distance_var.get()),
                "screen_thickness": float(screen_thickness_var.get()),
                "slit_height": slit_height_var.get().strip() or None,
                "blocked_side": blocked_side_var.get().strip() or "left",
                "edge_offset_um": float(edge_offset_var.get()),
                "center_x": float(center_x_var.get()),
                "center_y": float(center_y_var.get()),
                "inserts": json.loads(inserts_var.get() or "[]"),
                "xshift": int(xshift_var.get()),
                "yshift": int(yshift_var.get()),
                "material": material_var.get().strip() or self._default_material_name(),
                "orientation": orientation_var.get().strip() or "Vertical",
                "is_insert": bool(is_insert_var.get()),
                "scattering": float(scattering_var.get()) if mode == "tl" else 0.0,
                "side": "after" if side_var.get() == "After G1" else "before",
            }

        def open_insert_editor():
            try:
                inserts = json.loads(inserts_var.get() or "[]")
                if not isinstance(inserts, list):
                    raise ValueError("Insert data must be a list.")
            except (TypeError, ValueError, json.JSONDecodeError) as exc:
                messagebox.showerror("CT phantom inserts", f"Invalid insert data: {exc}", parent=window)
                return

            insert_window = tk.Toplevel(window)
            insert_window.title("CT phantom inserts")
            insert_window.configure(background="gray20")
            insert_window.transient(window)
            insert_window.grab_set()
            insert_window.grid_columnconfigure(0, weight=1)
            insert_window.grid_columnconfigure(1, weight=1)
            insert_window.grid_rowconfigure(0, weight=1)

            insert_list = tk.Listbox(
                insert_window, height=8, exportselection=False,
                bg="#2a2a2a", fg="white", selectbackground="#555555",
            )
            insert_list.grid(row=0, column=0, rowspan=6, sticky="nsew", padx=(10, 6), pady=10)

            fields = ttk.LabelFrame(insert_window, text="Insert", padding=8, style="TLabelframe")
            fields.grid(row=0, column=1, sticky="nsew", padx=(6, 10), pady=10)
            fields.grid_columnconfigure(1, weight=1)

            radius_var = tk.DoubleVar(value=10.0)
            insert_thickness_var = tk.DoubleVar(value=10.0)
            insert_x_var = tk.DoubleVar(value=0.0)
            insert_y_var = tk.DoubleVar(value=0.0)
            insert_material_var = tk.StringVar(value=self._default_material_name())

            wg.create_label_entry(fields, "Radius (um)", 0, 0, textvariable=radius_var)
            wg.create_label_entry(fields, "Thickness (um)", 1, 0, textvariable=insert_thickness_var)
            wg.create_label_entry(fields, "Center X (um)", 2, 0, textvariable=insert_x_var)
            wg.create_label_entry(fields, "Center Y (um)", 3, 0, textvariable=insert_y_var)
            wg.create_label_combobox(fields, "Material", self.material_file_options, 4, 0, textvariable=insert_material_var)

            selected_insert = {"value": None}

            def insert_from_fields():
                return {
                    "radius": float(radius_var.get()),
                    "thickness": float(insert_thickness_var.get()),
                    "center": [float(insert_x_var.get()), float(insert_y_var.get())],
                    "material": insert_material_var.get().strip() or self._default_material_name(),
                }

            def load_insert(index):
                selected_insert["value"] = index
                item = inserts[index]
                center = item.get("center", [0.0, 0.0])
                radius_var.set(float(item.get("radius", 0.0)))
                insert_thickness_var.set(float(item.get("thickness", 0.0)))
                insert_x_var.set(float(center[0]))
                insert_y_var.set(float(center[1]))
                insert_material_var.set(item.get("material", self._default_material_name()))

            def refresh_inserts():
                insert_list.delete(0, tk.END)
                for index, item in enumerate(inserts):
                    center = item.get("center", [0.0, 0.0])
                    insert_list.insert(
                        tk.END,
                        f"{index + 1:02d} | R={float(item.get('radius', 0.0)):.2f} um | "
                        f"({float(center[0]):.2f}, {float(center[1]):.2f})",
                    )
                if inserts:
                    index = selected_insert["value"]
                    if index is None or index >= len(inserts):
                        index = 0
                    insert_list.selection_set(index)
                    load_insert(index)

            def add_insert():
                try:
                    item = insert_from_fields()
                    if item["radius"] <= 0 or item["thickness"] <= 0:
                        raise ValueError("Radius and thickness must be > 0.")
                except (TypeError, tk.TclError, ValueError) as exc:
                    messagebox.showerror("Insert error", str(exc), parent=insert_window)
                    return
                inserts.append(item)
                selected_insert["value"] = len(inserts) - 1
                refresh_inserts()

            def update_insert():
                index = selected_insert["value"]
                if index is None:
                    return
                try:
                    item = insert_from_fields()
                    if item["radius"] <= 0 or item["thickness"] <= 0:
                        raise ValueError("Radius and thickness must be > 0.")
                except (TypeError, tk.TclError, ValueError) as exc:
                    messagebox.showerror("Insert error", str(exc), parent=insert_window)
                    return
                inserts[index] = item
                refresh_inserts()

            def remove_insert():
                index = selected_insert["value"]
                if index is None:
                    return
                del inserts[index]
                selected_insert["value"] = None
                refresh_inserts()

            def apply_inserts():
                inserts_var.set(json.dumps(inserts))
                if add_object():
                    insert_window.destroy()

            insert_list.bind("<<ListboxSelect>>", lambda _event: load_insert(insert_list.curselection()[0]) if insert_list.curselection() else None)
            wg.create_button(insert_window, "Add", 1, 1, command=add_insert)
            wg.create_button(insert_window, "Update", 2, 1, command=update_insert)
            wg.create_button(insert_window, "Remove", 3, 1, command=remove_insert)
            wg.create_button(insert_window, "Apply", 4, 1, command=apply_inserts)
            refresh_inserts()

        def refresh_listbox():
            nonlocal working_objects
            working_objects = self._sort_object_specs(working_objects, mode)
            listbox.delete(0, tk.END)
            for idx, spec in enumerate(working_objects):
                listbox.insert(tk.END, self._format_sim_object_display(spec, idx, mode))
            if working_objects:
                current = selected_index["value"]
                if current is None or current >= len(working_objects):
                    current = 0
                selected_index["value"] = current
                listbox.selection_clear(0, tk.END)
                listbox.selection_set(current)
                listbox.activate(current)
                editor_from_spec(working_objects[current])
            else:
                selected_index["value"] = None
                editor_from_spec(fallback_spec)

        def add_object():
            try:
                spec = spec_from_editor()
                self._validate_object_spec(spec, mode)
            except Exception as exc:
                messagebox.showerror("Object error", str(exc), parent=window)
                return False
            working_objects.append(spec)
            selected_index["value"] = len(working_objects) - 1
            refresh_listbox()
            return True

        def update_object():
            if selected_index["value"] is None:
                messagebox.showwarning("Object manager", "Select an object first.", parent=window)
                return
            try:
                spec = spec_from_editor()
                self._validate_object_spec(spec, mode)
            except Exception as exc:
                messagebox.showerror("Object error", str(exc), parent=window)
                return
            working_objects[selected_index["value"]] = spec
            refresh_listbox()

        def remove_object():
            if selected_index["value"] is None:
                return
            del working_objects[selected_index["value"]]
            refresh_listbox()

        def on_select(_event=None):
            selection = listbox.curselection()
            if not selection:
                return
            selected_index["value"] = int(selection[0])
            editor_from_spec(working_objects[selected_index["value"]])

        def apply_manager_changes():
            try:
                self._validate_object_collection(working_objects, mode)
            except Exception as exc:
                messagebox.showerror("Object error", str(exc), parent=window)
                return
            commit_changes(working_objects)
            window.destroy()

        listbox.bind("<<ListboxSelect>>", on_select)
        btn_add = wg.create_button(list_frame, "Add", 1, 0, command=add_object)
        btn_update = wg.create_button(list_frame, "Update", 1, 1, command=update_object)
        wg.create_button(list_frame, "Remove", 2, 0, command=remove_object)
        wg.create_button(list_frame, "Apply", 2, 1, command=apply_manager_changes)

        def _validate_editor(*_):
            try:
                spec = spec_from_editor()
                self._validate_object_spec(spec, mode)
                validation_var.set("")
                btn_add.state(["!disabled"])
                btn_update.state(["!disabled"])
            except Exception as exc:
                validation_var.set(str(exc))
                btn_add.state(["disabled"])
                btn_update.state(["disabled"])

        def update_geometry_fields(*_):
            object_type = type_var.get().strip()
            is_wedge = type_var.get().strip() == "Wedge"
            is_disk = object_type == "Disk"
            is_double_slit = object_type == "DoubleSlit"
            is_knife_edge = object_type == "KnifeEdge"
            is_ct = object_type == "CT_phantom"

            # Disk and CT phantom use the outer radius field for their radius
            if is_disk:
                outer_radius_label.configure(text="Disk radius (um)")
                thickness_label.configure(text="Disk thickness (um)")
            elif is_ct:
                outer_radius_label.configure(text="CT radius (um)")
                thickness_label.configure(text="CT thickness (um)")
            else:
                outer_radius_label.configure(text="Radius / outer radius (um)")
                thickness_label.configure(text="Wedge thickness (um)")

            def set_group_visible(widgets, visible):
                for widget in widgets:
                    if visible:
                        widget.grid()
                    else:
                        widget.grid_remove()

            set_group_visible((outer_radius_label, outer_radius_entry), object_type in ("Sphere", "Cylinder") or is_disk or is_ct)
            set_group_visible((inner_radius_label, inner_radius_entry), object_type in ("Sphere", "Cylinder"))
            set_group_visible((width_label, width_entry), is_wedge)
            set_group_visible((thickness_label, thickness_entry), is_wedge or is_disk or is_ct)
            set_group_visible((slit_width_label, slit_width_entry, center_distance_label, center_distance_entry, slit_height_label, slit_height_entry), is_double_slit)
            set_group_visible((screen_thickness_label, screen_thickness_entry), is_double_slit or is_knife_edge or is_ct)
            set_group_visible((edge_offset_label, edge_offset_entry), is_knife_edge)
            set_group_visible((center_x_label, center_x_entry, center_y_label, center_y_entry, inserts_label, inserts_entry), is_ct)
            inserts_button.grid() if is_ct else inserts_button.grid_remove()
            set_group_visible(
                (orientation_label, orientation_box),
                object_type == "Cylinder",
            )

            for widget in (outer_radius_entry, inner_radius_entry):
                widget.configure(state="normal")
            for widget in (width_entry, thickness_entry):
                widget.configure(state="normal")
            orientation_box.configure(state="readonly" if object_type == "Cylinder" else "disabled")
            blocked_side_box.configure(state="readonly" if is_knife_edge else "disabled")

        for _v in (type_var, position_var, outer_radius_var, inner_radius_var,
             width_var, thickness_var, slit_width_var, center_distance_var,
             screen_thickness_var, slit_height_var, blocked_side_var,
             edge_offset_var, center_x_var, center_y_var, inserts_var,
             xshift_var, yshift_var, material_var, orientation_var, is_insert_var, scattering_var, side_var):
            _v.trace_add("write", _validate_editor)
        type_var.trace_add("write", update_geometry_fields)

        refresh_listbox()
        _validate_editor()
        update_geometry_fields()

    def _commit_inline_objects(self, objects_data):
        self.inline_objects_data = self._normalize_object_specs(objects_data, mode="inline")
        self._sync_inline_legacy_from_objects()

    def _commit_tl_objects(self, objects_data):
        self.tl_objects_data = self._normalize_object_specs(objects_data, mode="tl")
        self._sync_tl_legacy_from_objects()
