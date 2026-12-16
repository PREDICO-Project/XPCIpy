import numpy as np
from src.PCSim.material import make_material
from scipy.ndimage import rotate
import warnings

class GeometricObject():
    def __init__(self, n, pixel_size, material, DSO,
                 x_shift=0, y_shift=0, scattering=0.0):
        self.n = int(n)
        self.pixel_size_init = float(pixel_size)
        self.material = material
        self.DSO = DSO
        self.x_shift = float(x_shift)  # physical units (um)
        self.y_shift = float(y_shift)  # physical units (um)
        # Small-angle scattering of the microstructure (dark field): variance of the scattering angle
        # per um of thickness, in urad^2/um. 0 = no scattering
        self.scattering = float(scattering)
        if self.scattering < 0:
            raise ValueError("scattering must be >= 0 (urad^2/um).")
        self.transmission_cache = {}
        # Thickness map of the last pixel size used: it does not change with the energy
        self.saved_projection = None
        self.saved_projection_pixel_size = None

    def grid(self, n, pixel_size, center=(0.0, 0.0)):
        x_shift_px = round(self.x_shift / pixel_size)
        y_shift_px = round(self.y_shift / pixel_size)
        y, x = np.mgrid[-n//2 + y_shift_px : n//2 + y_shift_px, -n//2 + x_shift_px : n//2 + x_shift_px]
        x = (x + 0.5) * pixel_size - float(center[0])
        y = (y + 0.5) * pixel_size - float(center[1])
        return x, y

    def transmission_function(self, energy, pixel_size):
        """
        Compute complex transmission at the current plane sampling.

        Parameters
        ----------
        energy : float
            Photon energy (keV).
        pixel_size : float
            Current pixel size (same distance units as geometry, typically µm).

        Returns
        -------
        transmission : (n, n) complex ndarray
        """
        key = (float(energy), float(pixel_size))
        if key in self.transmission_cache:
            return self.transmission_cache[key] # To not repeat the calculation

        wavelength = 1.23984193 / (1000 * energy)  # µm
        k = 2.0 * np.pi / wavelength  # 1/µm

        refr_index_term = self.set_refr_index(energy)
        proj = self.thickness_map(pixel_size)

        transmission = np.ones(proj.shape, dtype=np.complex128)
        inside = proj != 0 # just to avoid computing the exponential for zero thickness, slightly faster
        transmission[inside] = np.exp(-1j * k * refr_index_term * proj[inside])
        self.save_in_cache(key, transmission)
        return transmission

    def thickness_map(self, pixel_size):
        """Projected thickness (um) of the object on the n x n grid with this pixel size (um), kept for the next call."""
        if self.saved_projection_pixel_size != pixel_size:
            self.saved_projection = self.make_geometry(self.n, pixel_size)
            self.saved_projection_pixel_size = pixel_size
        return self.saved_projection

    def save_in_cache(self, key, transmission):
        # Only the last 4 transmissions are kept: with many energies the memory would grow to GB
        if len(self.transmission_cache) >= 4:
            oldest_key = list(self.transmission_cache.keys())[0]
            del self.transmission_cache[oldest_key]
        self.transmission_cache[key] = transmission

    def set_refr_index(self, energy):
        return make_material(self.material, energy)

    def make_geometry(self, n, pixel_size):
        raise NotImplementedError("Subclasses must implement make_geometry().")
        
class Sphere(GeometricObject):
    def __init__(self, n, inner_radius, outer_radius, pixel_size, material, DSO, x_shift=0, y_shift=0, scattering=0.0):
        super().__init__(n, pixel_size, material, DSO, x_shift=x_shift, y_shift=y_shift, scattering=scattering)
        
        self.inner_radius = float(inner_radius)
        self.outer_radius = float(outer_radius)

    def make_geometry(self, n, pixel_size):
        x, y = self.grid(n, pixel_size)
        
        image = np.zeros((n,n), dtype=float)
        
        r2 = x**2 + y**2
        """
        R2 = self.outer_radius ** 2
        thickness = np.zeros((n, n), dtype=float)
        inside = r2 < R2
        thickness[inside] = 2.0 * np.sqrt(np.maximum(R2 - r2[inside], 0.0))"""
        
        mask_ext = r2 < self.outer_radius**2

        if self.inner_radius == 0.:
            # Solid Sphere
            image[mask_ext] = 2.0*np.sqrt(self.outer_radius**2 - r2[mask_ext])
        else:
            "Hollow Sphere"
            mask_int = r2 < self.inner_radius**2
            mask_hollow = mask_ext & mask_int

            # Outer region
            image[mask_ext] = 2.0*np.sqrt(self.outer_radius**2 - r2[mask_ext])

            # Substract inner hollow region
            image[mask_hollow] -= 2.0*np.sqrt(self.inner_radius**2 - r2[mask_hollow])

            # Ensure no negative thickness
            image[image < 0 ] = 0
        
        return image
       
class Wedge(GeometricObject):
    def __init__(self, n, width, thickness, pixel_size, material, DSO, x_shift=0, y_shift=0, scattering=0.0):
        super().__init__(n, pixel_size, material, DSO, x_shift=x_shift, y_shift=y_shift, scattering=scattering)
        
        self.width = width
        self.thickness = thickness
        
    def make_geometry(self, n, pixel_size):
        width = self.width
        thickness = self.thickness
        x, y = self.grid(n, pixel_size)
        
        image = np.zeros((n,n))

        half_width = width / 2
        wedge_mask = np.abs(x) < half_width
        image[wedge_mask] = ((half_width-np.abs(x[wedge_mask])) / half_width) * thickness
        
        return image
        
               
class Cylinder(GeometricObject):
    def __init__(self, n, outer_radius, inner_radius,Orientation,pixel_size, material, DSO, x_shift=0, y_shift=0, scattering=0.0):
        super().__init__(n, pixel_size, material, DSO, x_shift=x_shift, y_shift=y_shift, scattering=scattering)
  
        self.inner_radius = inner_radius
        self.outer_radius = outer_radius
        self.Orientation = Orientation

    def make_geometry(self, n, pixel_size):
        outer_radius = self.outer_radius
        inner_radius = self.inner_radius
        Orientation = self.Orientation
        
        x, y = self.grid(n, pixel_size)
        image = np.zeros((n,n))

        if Orientation == 'Vertical':
            r_sq = x**2
        elif Orientation == 'Horizontal':
            r_sq = y**2
        else:
            raise ValueError("Orientation must be 'Vertical' or 'Horizontal'.")
        
        mask_ext = r_sq < outer_radius**2

        if inner_radius == 0.:
            # Solid Cylinder
            image[mask_ext] = 2*np.sqrt(outer_radius**2 - r_sq[mask_ext])
        else:
            "Hollow cylinder"
            mask_int = r_sq < inner_radius**2
            mask_hollow = mask_ext & mask_int

            # Outer region
            image[mask_ext] = 2*np.sqrt(outer_radius**2 - r_sq[mask_ext])

            # Substract inner hollow region
            image[mask_hollow] -= 2*np.sqrt(inner_radius**2 - r_sq[mask_hollow])

            # Ensure no negative thickness
            image[image < 0 ] = 0

        return image
         
        
class Substrate():
    def __init__(self, n, pixel_size, thickness,material):
        self.n = n 
        self.pixel_size = pixel_size
        self.thickness = thickness
        self.material=material
        self.energy = 0
        self.refr_index = 0 # Refractive Index $n = \delta-i\beta$            
        self.object = self.make_substrate()
        
    def make_substrate(self):
            substrate = np.ones((self.n,self.n))
            return substrate*self.thickness        
        
class Grating(GeometricObject):
    def __init__(self, n, period, DC, pixel_size, material, DSO, thickness_um=None, grating_type='custom', angle = 0,x_shift=0, y_shift=0, step =0, design_energy=None, ideal_phase=False):
        super().__init__(n, pixel_size, material, DSO, x_shift=x_shift, y_shift=y_shift)

        self.period = period
        self.DC = DC
        self.step = step
        self.grating_type = grating_type
        self.angle = angle
        self.design_energy = design_energy
        self.ideal_phase = ideal_phase

        self.thickness = thickness_um
        # Phase gratings: height of the lines that gives pi or pi/2 at the design energy
        if self.grating_type in ['phase_pi', 'phase_pi_2'] and self.thickness is None and not self.ideal_phase:
            if self.design_energy is None:
                warnings.warn("Phase grating without design_energy: using an ideal, energy-independent phase.")
                self.ideal_phase = True
            else:
                phi = np.pi if self.grating_type == 'phase_pi' else (0.5*np.pi)
                self.thickness = self.phase_thickness(phi, self.design_energy)

        self.check_grating_sampling()
        #self.projection = self.make_geometry()

        #self.object = self.movable_Grating()   

    def phase_thickness(self, phase, energy):
        """
        Height of the grating lines that gives a phase shift.

        Args:
            phase (float): phase shift in rad (pi or pi/2).
            energy (float): energy in keV where the phase shift is reached.

        Returns:
            float: height of the lines in um.
        """
        wavelength = 1.23984193/(1000*energy) # in um
        delta = float(np.real(make_material(self.material, energy)))
        if delta <= 0:
            raise ValueError(f"Material '{self.material}' has delta <= 0 at {energy} keV. It cannot be used as a phase grating.")
        return phase * wavelength / (2.0 * np.pi * delta)

    def transmission_function(self, energy, pixel_size, shape=None):
        """
        Complex transmission of the grating.

        Args:
            energy (float): energy in keV.
            pixel_size (float): pixel size in x, in um.
            shape (tuple or None): (rows, columns) of the grid, None = (n, n). In front of G2 a grid with more columns is used.

        Returns:
            np.ndarray: complex transmission with this shape.
        """
        if shape is None:
            shape = (self.n, self.n)
        rows, columns = int(shape[0]), int(shape[1])
        if self.angle != 0 and rows != columns:
            raise ValueError("A rotated grating needs a square grid.")

        if self.grating_type in ['phase_pi', 'phase_pi_2'] and self.ideal_phase:
            phi = np.pi if self.grating_type == 'phase_pi' else (0.5*np.pi)
            if self.angle != 0:
                mask = self.movable_Grating(columns, pixel_size, self.step)
            else:
                row = self.make_binary_row(columns, pixel_size, self.step)
                x_shift_px = round(self.x_shift / pixel_size)
                if x_shift_px:
                    row = np.roll(row, x_shift_px) # Shift the grating in x
                mask = np.tile(row, (rows, 1))
            return np.exp(-1j * phi * mask)

        if self.thickness is None:
            raise ValueError("thickness_um must be given for 'custom' gratings.")

        wavelength = 1.23984193 / (1000 * energy)  # µm
        k = 2.0 * np.pi / wavelength  # 1/µm

        if self.angle != 0:
            if columns == self.n:
                return super().transmission_function(energy, pixel_size)
            mask = self.movable_Grating(columns, pixel_size, self.step)
            return np.exp(-1j * k * self.set_refr_index(energy) * self.thickness * mask)

        # Without rotation all the rows are equal, so the exponential is computed only for one row (much faster)
        key = (float(energy), float(pixel_size), rows, columns)
        if key in self.transmission_cache:
            return self.transmission_cache[key] # To not repeat the calculation

        row = self.make_binary_row(columns, pixel_size, self.step)
        x_shift_px = round(self.x_shift / pixel_size)
        if x_shift_px:
            row = np.roll(row, x_shift_px)
        transmission_row = np.exp(-1j * k * self.set_refr_index(energy) * self.thickness * row)
        transmission = np.tile(transmission_row, (rows, 1)) # faster than before
        self.save_in_cache(key, transmission)
        return transmission

    def make_binary_grating(self, n, pixel_size, step_um=0.0):
        """Binary grating (n, n): each pixel has the fraction of its width covered by a bar (0 to 1)."""
        row = self.make_binary_row(n, pixel_size, step_um) # A row of the grating
        out = np.tile(row, (n, 1)) # tile the row to make the grating
        return out

    def make_binary_row(self, n, pixel_size, step_um=0.0):
        """One row of the binary grating: fraction of each pixel covered by a bar (0 to 1), moved by step_um (um)."""
        period = self.period
        DC = self.DC
        # Each pixel has the fraction of its width covered by a bar (from 0 to 1),
        # so the period does not need to be a whole number of pixels and sub-pixel steps are exact.
        bar_width = DC * period

        # Left and right edge of each pixel (um), moved by the step
        x_left = np.arange(n) * pixel_size - step_um
        x_right = x_left + pixel_size

        # Length of bar between 0 and x: full periods plus the part of the current bar.
        # E.g. period 4.8 um and DC 0.5: up to x = 10 um there are 2 periods (4.8 um of bar parts) + 0.4 um = 5.2 um of bar parts, the rest are holes.
        periods_left = np.floor(x_left / period)
        bar_left = periods_left * bar_width + np.minimum(x_left - periods_left * period, bar_width)
        periods_right = np.floor(x_right / period)
        bar_right = periods_right * bar_width + np.minimum(x_right - periods_right * period, bar_width)

        row = np.clip((bar_right - bar_left) / pixel_size, 0.0, 1.0)
        return row

    def movable_Grating(self, n, pixel_size, step_um):
        H = W = int(n)
        px = float(pixel_size)
        # The step is applied in make_binary_grating
        mask = self.make_binary_grating(H, px, step_um)

        x_shift_px = round(self.x_shift / pixel_size)
        y_shift_px = round(self.y_shift / pixel_size)
        if x_shift_px:
            mask = np.roll(mask, x_shift_px, axis=1)
        if y_shift_px:
            mask = np.roll(mask, y_shift_px, axis=0)

        if self.angle != 0:
            pad = int(np.ceil(np.sqrt(2) * H - H) / 2)
            m2 = np.pad(mask, ((pad, pad), (pad, pad)), mode='wrap')
            m2 = rotate(m2, self.angle, reshape=False, order=0, mode='wrap')
            mask = m2[pad:pad+H, pad:pad+W]

        return mask
    
    def fourier_shift_x(self, image, shift_px):
        """Shift an image in x by a fractional number of pixels using Fourier shift theorem."""
        if shift_px == 0:
            return image
        H, W = image.shape
        fx = np.fft.fftfreq(W)
        fy = np.fft.fftfreq(H)
        FX, FY = np.meshgrid(fx, fy)
        shift_phase = np.exp(-2j * np.pi * FX * shift_px)
        image_ft = np.fft.fft2(image)
        shifted_image = np.fft.ifft2(image_ft * shift_phase).real
        return  np.clip(shifted_image, 0.0, 1.0)    
    
    def make_geometry(self, n, pixel_size):
        if self.grating_type in ['phase_pi', 'phase_pi_2'] and self.ideal_phase:
            
            return np.zeros((n, n), dtype=np.float32)
        return self.thickness * self.movable_Grating(n, pixel_size, self.step)

    def update_step(self, new_step):
        """Set the grating displacement in physical micrometres."""
        self.step = new_step
        self.transmission_cache.clear()
        self.saved_projection_pixel_size = None # the thickness map changes with the step
        #self.projection = self.make_geometry(self.n, self.pixel_size_init)

    def get_Talbot_distance(self):
        wavelength = 1.23984193/(1000*self.design_energy)
        Talbot_distance = (2*self.period**2/ wavelength) * 10**(-4) #cm
        return Talbot_distance

    def check_grating_sampling(self):
        """
        Sampling condition for gratings. To avoid aliasing, 5-6 pixel per period are recommended, but not strictly necessary.
        """
        if self.pixel_size_init > self.period/6:
            warnings.warn(f"[Grating sampling warning] Pixel size ({self.pixel_size_init:.3g}) may be too large compared to grating period ({self.period:.3g}). Please consider to reduce the pixel size or increase the grating period.")

class DoubleSlit(GeometricObject):

    def __init__(self, n, slit_width, center_distance, screen_thickness, pixel_size, material, DSO, slit_height=None,x_shift=0, y_shift=0, scattering=0.0):
        super().__init__(n, pixel_size, material, DSO, x_shift=x_shift, y_shift=y_shift, scattering=scattering)
        self.slit_width = slit_width
        self.center_distance = center_distance
        self.screen_thickness = screen_thickness
        self.slit_height = None if slit_height is None else slit_height

    def make_geometry(self, n, pixel_size):
        x, y = self.grid(n, pixel_size)

        img = np.full((n, n), self.screen_thickness, dtype=float)
        
        half_d = 0.5 * self.center_distance
        half_w = 0.5 * self.slit_width

        mask_left_x  = np.abs(x + half_d) <= half_w
        mask_right_x = np.abs(x - half_d) <= half_w

        if self.slit_height is None:
            mask_y = np.ones_like(y, dtype=bool)   # rendijas a lo largo de todo Y
        else:
            mask_y = np.abs(y) <= (0.5 * self.slit_height)

        slit_mask = (mask_y & (mask_left_x | mask_right_x))
        single_slit = (mask_y & mask_left_x)
        img[slit_mask] = 0.0
        #img[single_slit] = 0.0

        return img
class KnifeEdge(GeometricObject):

    def __init__(self, n, pixel_size, material, DSO, orientation='vertical', blocked_side='left', screen_thickness=50.0, edge_offset_um=0.0, x_shift=0, y_shift=0,
                 scattering=0.0):
        super().__init__(n, pixel_size, material, DSO, x_shift=x_shift, y_shift=y_shift, scattering=scattering)
        self.orientation = orientation.lower()
        self.blocked_side = blocked_side.lower()
        self.screen_thickness = screen_thickness
        self.edge_offset_um = edge_offset_um

        if self.orientation not in ('vertical', 'horizontal'):
            raise ValueError("orientation must be 'vertical' or 'horizontal'.")
        if self.orientation == 'vertical' and self.blocked_side not in ('left', 'right'):
            raise ValueError("blocked_side for orientation='vertical' must be 'left' or 'right'.")
        if self.orientation == 'horizontal' and self.blocked_side not in ('up', 'down'):
            raise ValueError("blocked_side for orientation='horizontal' must be 'up' or 'down'.")

    def make_geometry(self, n, pixel_size):
        x, y = self.grid(n, pixel_size)

        thickness = np.zeros((n, n), dtype=float)

        if self.orientation == 'vertical':
            if self.blocked_side == 'left':
                mask = (x < self.edge_offset_um)
            else:
                mask = (x > self.edge_offset_um)
        else:
            if self.blocked_side == 'down':
                mask = (y < self.edge_offset_um)
            else:
                mask = (y > self.edge_offset_um)

        thickness[mask] = self.screen_thickness
        return thickness
    
    
class Disk(GeometricObject):
    def __init__(self, n, radius, thickness, pixel_size, material, DSO, x_shift=0, y_shift=0, scattering=0.0):
        super().__init__(n, pixel_size, material, DSO, x_shift=x_shift, y_shift=y_shift, scattering=scattering)

        self.radius = float(radius)
        self.thickness = float(thickness)

    def make_geometry(self, n, pixel_size):
        x, y = self.grid(n, pixel_size)

        r2 = x**2 + y**2

        image = np.zeros((n, n), dtype=float)
        mask = r2 < self.radius**2

        image[mask] = self.thickness

        return image


class CT_phantom(GeometricObject):
    """
    Circular CT phantom with a background material and circular inserts.
    """

    def __init__(self, n, radius, thickness, pixel_size, background_material,
        inserts=None, DSO=0, center=(0.0, 0.0), x_shift=0, y_shift=0, scattering=0.0):
        
        super().__init__(n, pixel_size, background_material, DSO, x_shift=x_shift, y_shift=y_shift, scattering=scattering)

        self.radius = float(radius)
        self.thickness = float(thickness)
        self.center = (float(center[0]), float(center[1]))
        self.background_material = background_material
        self.inserts = [] if inserts is None else list(inserts)

        self.projection = self.make_geometry(self.n, self.pixel_size_init)

    def _insert_mask(self, x, y, insert, outer_mask):
        radius = float(insert.get('radius', 0.0))
        if radius <= 0:
            raise ValueError("Each insert must have a positive radius.")

        center = insert.get('center', (0.0, 0.0))
        center_x = float(center[0])
        center_y = float(center[1])
        return ((x - center_x) ** 2 + (y - center_y) ** 2 <= radius ** 2) & outer_mask

    def make_geometry(self, n, pixel_size):
        x, y = self.grid(n, pixel_size, center=self.center)

        thickness_map = np.zeros((n, n), dtype=float)
        outer_mask = (x**2 + y**2) <= self.radius**2
        thickness_map[outer_mask] = self.thickness

        occupied_inserts = np.zeros((n, n), dtype=bool)
        for insert in self.inserts:
            insert_mask = self._insert_mask(x, y, insert, outer_mask)
            if np.any(insert_mask & occupied_inserts):
                raise ValueError("Insert disks cannot overlap inside CT_phantom.")

            insert_thickness = float(insert.get('thickness', self.thickness))
            thickness_map[insert_mask] = insert_thickness
            occupied_inserts |= insert_mask

        return thickness_map

    def transmission_function(self, energy, pixel_size):
        wavelength = 1.23984193 / (1000 * energy)  # µm
        k = 2.0 * np.pi / wavelength  # 1/µm

        x, y = self.grid(self.n, pixel_size, center=self.center)
        outer_mask = (x**2 + y**2) <= self.radius**2

        phase_projection = np.zeros((self.n, self.n), dtype=np.complex128)
        base_refr_index = make_material(self.background_material, energy)
        phase_projection[outer_mask] = self.thickness * base_refr_index

        occupied_inserts = np.zeros((self.n, self.n), dtype=bool)
        for insert in self.inserts:
            insert_mask = self._insert_mask(x, y, insert, outer_mask)
            if np.any(insert_mask & occupied_inserts):
                raise ValueError("Insert disks cannot overlap inside CT_phantom.")

            insert_material = insert.get('material', self.background_material)
            insert_refr_index = make_material(insert_material, energy)
            insert_thickness = float(insert.get('thickness', self.thickness))
            phase_projection[insert_mask] = insert_thickness * insert_refr_index
            occupied_inserts |= insert_mask

        return np.exp(-1j * k * phase_projection)

    def get_thickness_map(self):
        return self.projection

    def get_background_material(self):
        return self.background_material

    def get_inserts(self):
        return list(self.inserts)

