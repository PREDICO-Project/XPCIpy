import numpy as np
import src.PCSim.propagation as prop
import src.PCSim.utils as utils
from skimage.transform import resize
from tqdm import tqdm
import warnings

#import threading

_INSERT_MODE_WARNING_EMITTED = False

# Restructured code to group objects by DSO and compute transmission per group, 
# inserts are available now.

def _group_objects_by_dso(objects_sorted, tol=1e-12):
    # objects sorted by DSO, list with object and DSO
    if not objects_sorted:
        return []

    groups = []
    current_group = [objects_sorted[0]]
    current_z = float(getattr(objects_sorted[0], "DSO", 0.0))

    for obj in objects_sorted[1:]:
        z_obj = float(getattr(obj, "DSO", 0.0))
        # tol just in case, it is not necessary in reality
        if abs(z_obj - current_z) <= tol:
            current_group.append(obj)
        else:
            groups.append((current_z, current_group))
            current_group = [obj]
            current_z = z_obj

    groups.append((current_z, current_group))
    return groups


def _group_transmission_default(obj_group, energy, pixel_size):
    # Simple multiplication of transmission functions, like before
    T = np.ones((obj_group[0].n, obj_group[0].n), dtype=np.complex128)
    for obj in obj_group:
        T *= obj.transmission_function(energy, pixel_size)
    return T


def _group_transmission_with_insert_replace(obj_group, energy, pixel_size):
    global _INSERT_MODE_WARNING_EMITTED
    
    # Check for insert objects, NEW!!, might not work properly

    insert_objs = [o for o in obj_group if bool(getattr(o, "is_insert", False))]
    if not insert_objs:
        return _group_transmission_default(obj_group, energy, pixel_size)

    base_objs = [o for o in obj_group if not bool(getattr(o, "is_insert", False))]
    if len(base_objs) != 1:
        if not _INSERT_MODE_WARNING_EMITTED:
            warnings.warn("Insert mode requires exactly one base object per DSO plane.",
                RuntimeWarning, stacklevel=2)
            _INSERT_MODE_WARNING_EMITTED = True
        return _group_transmission_default(obj_group, energy, pixel_size)

    base = base_objs[0]

    required = ["make_geometry", "set_refr_index"]
    if not all(hasattr(base, name) for name in required):
        return _group_transmission_default(obj_group, energy, pixel_size)
    if any(not all(hasattr(ins, name) for name in required) for ins in insert_objs):
        return _group_transmission_default(obj_group, energy, pixel_size)

    wavelength = 1.23984193 / (1000 * energy)  # um
    k = 2.0 * np.pi / wavelength  # 1/um

    base_proj = np.maximum(np.asarray(base.make_geometry(base.n, pixel_size), dtype=float), 0.0)
    base_refr = base.set_refr_index(energy)

    phase_projection = base_proj * base_refr
    remaining_base = base_proj.copy()

    for ins in insert_objs:
        ins_proj = np.maximum(np.asarray(ins.make_geometry(ins.n, pixel_size), dtype=float), 0.0)
        replaced = np.minimum(remaining_base, ins_proj)
        if np.any(replaced):
            phase_projection -= replaced * base_refr
            phase_projection += replaced * ins.set_refr_index(energy)
            remaining_base -= replaced

    return np.exp(-1j * k * phase_projection)


def _plane_transmission(obj_group, energy, pixel_size):
    return _group_transmission_with_insert_replace(obj_group, energy, pixel_size)


def source_blur_magnification(Geometry, z_plane, z_det, conical):
    """
    Factor applied to the source FWHM to get the blur (penumbra) at the detector.

    Args:
        Geometry: Geometry object (distances of the setup).
        z_plane (float): distance from the source to the plane that is blurred (object or G1), in cm.
        z_det (float): distance from the source to the detector, in cm.
        conical (bool): True for a conical beam. A plane beam has no penumbra.

    Returns:
        float: M - 1, with M the magnification from z_plane to the detector.
    """
    if not conical:
        return 0.0
    M = Geometry.calculate_magnification(z_plane, z_det, conical)
    return max(float(M) - 1.0, 0.0)

def effective_distance(z_obj, z_G1, z_det, conical):
    """
    Distance that converts a deflection angle in the object into a shift of the fringes at G2.

    The fringes are made by G1. After G1 a deflection alpha moves them by alpha*(z_det - z_obj).
    Before G1 it changes the direction of the wave that reaches G1, and the fringes move by
    alpha*d*z_obj/z_G1 (d = G1-G2 distance), or alpha*d for a plane beam.

    Args:
        z_obj (float): distance from the source to the object, in cm.
        z_G1 (float): distance from the source to G1, in cm.
        z_det (float): distance from the source to G2, in cm.
        conical (bool): True for a conical beam.

    Returns:
        float: effective distance in cm.
    """
    if z_obj >= z_G1:
        return z_det - z_obj
    distance_G1_G2 = z_det - z_G1
    if conical:
        return distance_G1_G2 * z_obj / z_G1
    return distance_G1_G2

def scattering_blur_variance(Objects, Geometry, px_ref, z_ref, z_G1, z_det, conical):
    """
    Variance of the blur of the fringes at the detector (G2) plane from the small-angle scattering of the objects.

    The microstructure of an object spreads the beam angle with a variance scattering*t (t = thickness).
    The fringes are blurred with a variance scattering*t*z^2, with z the effective distance (effective_distance).

    Args:
        Objects (list): objects of the setup, the ones with scattering > 0 are used.
        Geometry (Geometry): geometry of the setup.
        px_ref (float): pixel size in um at the plane z_ref.
        z_ref (float): distance from the source to the first plane, in cm.
        z_G1 (float): distance from the source to G1, in cm.
        z_det (float): distance from the source to the detector (G2), in cm.
        conical (bool): True for a conical beam.

    Returns:
        np.ndarray or None: blur variance in um^2 for each pixel of the detector plane, None if no object scatters.
    """
    blur_variance = None
    for obj in Objects:
        scattering = getattr(obj, "scattering", 0.0) # objects without the attribute do not scatter
        if scattering <= 0:
            continue
        px_obj = Geometry.pixel_size_at_distance(px_ref, z_ref, obj.DSO, conical)
        thickness = obj.thickness_map(px_obj) # um, same pixels as the detector plane (Fresnel scaling)
        distance_um = effective_distance(obj.DSO, z_G1, z_det, conical) * 1e4
        variance = scattering * 1e-12 * thickness * distance_um ** 2 # urad^2 to rad^2
        if blur_variance is None:
            blur_variance = variance
        else:
            blur_variance = blur_variance + variance
    return blur_variance

def apply_small_angle_scattering(intensity, blur_variance, pixel_size, n_levels=16, pixel_size_y=None):
    """
    Blur an intensity with a Gaussian whose variance changes from pixel to pixel (small-angle scattering).

    The image is blurred with n_levels Gaussians, with variances from 0 to the largest one, and each pixel
    takes the linear interpolation between the two closest levels.

    Args:
        intensity (np.ndarray): 2D intensity.
        blur_variance (np.ndarray): variance of the blur in um^2 for each pixel (same shape).
        pixel_size (float): pixel size in um.
        n_levels (int): number of blur levels.
        pixel_size_y (float or None): pixel size in y in um when it is not the same as in x (None = the same).

    Returns:
        np.ndarray: blurred intensity.
    """
    max_variance = float(np.max(blur_variance))
    if max_variance <= 0:
        return intensity
    if pixel_size_y is None:
        pixel_size_y = pixel_size
    H, W = intensity.shape
    fx = np.fft.fftfreq(W, d=pixel_size) # 1/um
    fy = np.fft.fftfreq(H, d=pixel_size_y)
    f2 = fx[np.newaxis, :] ** 2 + fy[:, np.newaxis] ** 2
    intensity_ft = np.fft.fft2(intensity)

    levels = np.linspace(0.0, max_variance, n_levels)
    level_step = levels[1] - levels[0]
    result = np.zeros(intensity.shape, dtype=float)
    for level in levels:
        # Weight of this level: 1 at the level, 0 at the next ones
        weight = np.clip(1.0 - np.abs(blur_variance - level) / level_step, 0.0, 1.0)
        if not np.any(weight > 0):
            continue
        blurred = np.fft.ifft2(intensity_ft * np.exp(-2.0 * np.pi ** 2 * level * f2)).real
        result += weight * blurred
    return result

def upsample_field(u, only_x=False):
    """
    Wavefield on a grid two times finer, by Fourier interpolation (exact for the frequencies of the grid).

    Each pixel is split in 2 x 2 pixels (2 x 1 with only_x) and the field is given at their centres,
    so the mean of the new pixels is centred on the old pixel.

    Args:
        u (np.ndarray): complex 2D field (H, W).
        only_x (bool): True to make only the x direction finer.

    Returns:
        np.ndarray: complex field (2H, 2W), or (H, 2W) with only_x.
    """
    H, W = u.shape
    # Same frequencies on the finer grid, zero for the new (higher) ones
    cols = np.concatenate((np.arange((W + 1) // 2), np.arange(2 * W - W // 2, 2 * W)))
    # Shift of -1/4 of the old pixel: the new samples are at the centres of the new pixels
    fx = np.fft.fftfreq(W)[np.newaxis, :]
    if only_x:
        # Only x: Fourier transform of each row
        u_ft = np.fft.fft(u, axis=1) * np.exp(-2j * np.pi * fx / 4.0)
        fine_ft = np.zeros((H, 2 * W), dtype=np.complex128)
        fine_ft[:, cols] = u_ft
        return np.fft.ifft(fine_ft, axis=1) * 2.0
    u_ft = np.fft.fft2(u) * np.exp(-2j * np.pi * fx / 4.0)
    fy = np.fft.fftfreq(H)[:, np.newaxis]
    u_ft = u_ft * np.exp(-2j * np.pi * fy / 4.0)
    rows = np.concatenate((np.arange((H + 1) // 2), np.arange(2 * H - H // 2, 2 * H)))
    fine_ft = np.zeros((2 * H, 2 * W), dtype=np.complex128)
    fine_ft[np.ix_(rows, cols)] = u_ft
    return np.fft.ifft2(fine_ft) * 4.0

def block_mean(image, factor_y=2, factor_x=2):
    """Mean of each block of factor_y x factor_x pixels (the image size must be a multiple of the factors)."""
    H, W = image.shape
    return image.reshape(H // factor_y, factor_y, W // factor_x, factor_x).mean(axis=(1, 3))

def pixel_intensity(u):
    """
    Intensity abs(u)^2 of each pixel averaged over its area, without aliasing

    Args:
        u (np.ndarray): complex 2D field.

    Returns:
        np.ndarray: intensity with the shape of u.
    """
    return block_mean(np.abs(upsample_field(u)) ** 2)

def fine_intensity_at_G2(u, px, Source, M_src, blur_variance_fine=None, only_x=False):
    """
    Intensity in front of G2 on a grid two times finer (no aliasing), with the scattering and source blur.

    Args:
        u (np.ndarray): complex field at the G2 plane.
        px (float): pixel size of u in um.
        Source (Source): source (blur of the focal spot).
        M_src (float): magnification factor of the source blur (M - 1).
        blur_variance_fine (np.ndarray or None): scattering blur variance in um^2 on the finer grid.
        only_x (bool): True to make only the x direction finer (gratings with vertical lines).

    Returns:
        tuple: (intensity on the finer grid, its pixel size in x in um).
    """
    px_fine = px / 2.0
    py_fine = px if only_x else px / 2.0
    intensity = np.abs(upsample_field(u, only_x)) ** 2
    if blur_variance_fine is not None:
        intensity = apply_small_angle_scattering(intensity, blur_variance_fine, px_fine, pixel_size_y=py_fine)
    intensity = Source.PSF_blurr(intensity, current_pixel_size=px_fine, Magnification=M_src, pixel_size_y=py_fine)
    return intensity, px_fine

def Experiment_Inline(n, Geometry, Source, Detector,Objects,
                      padding = 0, progress_cb=None, return_raw = False, apply_detector = True):
    
    energies = Source.energies
    # Spectrum seen by the detector (scintillator absorption, counting or integrating)
    energy_weights = Detector.spectral_weights(energies, Source.intensities)

    # First Check the Magnification of the object at the detector plane
    if Source.Beam_distribution == "Conical":
        conical = True
        #M = Geometry.calculate_magnification(distance1, distance2, conical)
    elif Source.Beam_distribution == "Plane": 
        conical = False
        #M =1
    else:
        raise ValueError("Invalid Beam_distribution. Use 'Plane' or 'Conical'.")

    
    z_det = Geometry.DSD
    #print(z_det)

    if z_det <= 0:
        raise ValueError("Source-Detector distance must be > 0.")
    
    Objects_sorted = sorted(Objects, key=lambda x: float(getattr(x, "DSO", 0.0)))
    obj_groups = _group_objects_by_dso(Objects_sorted)

    if len(obj_groups) > 0:
        z_ref = obj_groups[0][0]
    else:
        raise ValueError("No object is defined.")

    px_ref = Source.pixel_size  # Pixel size at the beginning (source plane)
    Intensity = np.zeros((n,n), dtype = float)
    total = len(energies)
    
    for i, energy in enumerate(tqdm(energies, desc="Energies")):
        px_current = px_ref
        w = energy_weights[i]
        u = np.ones((n, n), dtype=np.complex128)

        z_prev = obj_groups[0][0]

        T0 = _plane_transmission(obj_groups[0][1], energy, px_ref)
        u *= T0

        for z_next, plane_objs in obj_groups[1:]:
            dz = z_next - z_prev
            M = Geometry.calculate_magnification(z_prev, z_next, conical)
            if dz > 0:
                # Propagate 
                u = prop.propagate(u, px_current, dz/M, energy, padding= padding)
                # Update sampling
                px_current *= M  # Previous Implementation

                #u = zoom_in(u, M)

            # Apply transmission at z_next
            Tn = _plane_transmission(plane_objs, energy, px_current)
            u *= Tn
            z_prev = z_next     
        dz = z_det - z_prev
        #print(dz)
    
        M = Geometry.calculate_magnification(z_prev, z_det, conical)
        #print('M',M)
        if dz > 0:
            # Propagate with sampling of the last object plane
            #print(dz/M)
            u = prop.propagate(u, px_current, dz/M, energy, padding= padding)
            #u = zoom_in(u, M)
            px_current *= M
            #px = Geometry.pixel_size_at_distance(px_ref, z_ref, z_det, conical) # Previous Implementation

        # Intensity on detector, averaged over each pixel without aliasing
        I = pixel_intensity(u)

        #print(f"Energy: {energy} keV, Weight: {w}, Magnification: {M}")
        Intensity += I * w
        
        if progress_cb is not None:
            progress_cb((i + 1) / total)
    
    M_global = Geometry.calculate_magnification(z_ref, z_det, conical)

    px_det = px_ref * M_global

    # Geometric penumbra scales with (M - 1), a plane wave has no penumbra.
    M_source = source_blur_magnification(Geometry, z_ref, z_det, conical)

    # Without zooming: 
    Intensity = Source.PSF_blurr(Intensity, current_pixel_size=px_det, Magnification=M_source)

    Intensity_raw = Intensity
    if apply_detector:
        Intensity_det = Detector.applyDetector(Intensity, current_pixel_size=px_det)
        
    else:
        Intensity_det = Intensity_raw
        
    if return_raw:
        return Intensity_det, Intensity_raw

    return Intensity_det    

def Experiment_Phase_Stepping(n, Detector, Source, Geometry, Objects, G1, G2, TL_CONFIG, 
                              padding=0, progress_cb=None, return_raw=False, apply_detector=True):

    Energies = Source.energies
    # Spectrum seen by the detector (scintillator absorption, counting or integrating)
    energy_weights = Detector.spectral_weights(Energies, Source.intensities)

    Objects_local = list(Objects)
    if not any(obj is G1 for obj in Objects_local):
        Objects_local.append(G1)

    steps = TL_CONFIG.Number_steps
    Movable_Grating = TL_CONFIG.Movable_Grating
    pixel_size = TL_CONFIG.pixel_size
    step_length = TL_CONFIG.Step_length  # um, convert only for sampling checks

    z_G1 = G1.DSO

    if Source.Beam_distribution == "Conical":
        conical = True
    elif Source.Beam_distribution == "Plane":
        conical = False
    else:
        raise ValueError("Invalid Beam_distribution. Use 'Conical' or 'Plane'.")

    z_det = Geometry.DSD
    if z_det <= 0:
        raise ValueError("Source-Detector distance must be > 0.")

    Objects_sorted = sorted(Objects_local, key=lambda x: float(getattr(x, "DSO", 0.0)))

    if len(Objects_sorted) > 0:
        z_ref = Objects_sorted[0].DSO
    else:
        raise ValueError("No object is defined.")

    z_ref = min(z_G1, Objects_sorted[0].DSO)

    px_ref = Source.pixel_size

    utils.check_grating_sampling(G1.period / pixel_size)
    utils.check_grating_sampling(G2.period / pixel_size)
    utils.check_phase_stepping(steps, G2.period / pixel_size, step_length / pixel_size)

    images_sim = np.zeros((steps, n, n), dtype=float)
    images_reference_sim = np.zeros((steps, n, n), dtype=float)

    images = []
    images_reference = []
    images_raw = []
    images_reference_raw = []

    total = steps
    px = px_ref
    pxR = px_ref

    # Source blur (penumbra) of the fringes of G1, applied in front of G2 and equal for object and reference
    M_src = source_blur_magnification(Geometry, z_G1, z_det, conical)
    blur_variance = scattering_blur_variance(Objects_local, Geometry, px_ref, z_ref, z_G1, z_det, conical)
    # The intensity in front of G2 is computed on a grid two times finer.
    only_x = G1.angle == 0 and G2.angle == 0
    factor_y = 1 if only_x else 2
    # Size of the G2 transmission on the finer grid: one row is enough when its lines are vertical
    G2_rows = 1 if only_x else 2 * n
    blur_variance_fine = None
    if blur_variance is not None:
        blur_variance_fine = np.repeat(np.repeat(blur_variance, factor_y, axis=0), 2, axis=1)

    # Reference: a wave of ones stays equal to ones when it is propagated, so it starts directly at G1
    px_G1 = Geometry.pixel_size_at_distance(px_ref, z_ref, z_G1, conical)

    if Movable_Grating == 'G2':
        G1.update_step(0.0)

        for ie, energy in enumerate(tqdm(Energies, desc='energies')):
            w = energy_weights[ie]

            u, z_prev, px = Propagate_Objects(Objects_sorted, Geometry, energy, padding, px_ref, z_ref, conical)

            if z_det > z_prev:
                dz = z_det - z_prev
                M = Geometry.calculate_magnification(z_prev, z_det, conical)
                u = prop.propagate(u, px, dz / M, energy, padding=padding)
                px *= M

            I_u, px_fine = fine_intensity_at_G2(u, px, Source, M_src, blur_variance_fine, only_x)

            uR = G1.transmission_function(energy, px_G1)
            pxR = px_G1

            if z_det > z_G1:
                dz = z_det - z_G1
                M = Geometry.calculate_magnification(z_G1, z_det, conical)
                uR = prop.propagate(uR, pxR, dz / M, energy, padding=padding)
                pxR *= M

            I_uR, pxR_fine = fine_intensity_at_G2(uR, pxR, Source, M_src, None, only_x)

            for N in range(steps):
                G2.update_step(N * step_length)
                # G2 on the finer grid, then the mean over each pixel of the simulation grid
                T_g2 = G2.transmission_function(energy, px_fine, shape=(G2_rows, I_u.shape[1]))
                T_g2_R = G2.transmission_function(energy, pxR_fine, shape=(G2_rows, I_uR.shape[1]))
                images_sim[N] += block_mean(I_u * np.abs(T_g2) ** 2, factor_y) * w
                images_reference_sim[N] += block_mean(I_uR * np.abs(T_g2_R) ** 2, factor_y) * w

            if progress_cb is not None:
                progress_cb(0.9 * (ie + 1) / len(Energies))

    else:
        G2.update_step(0.0)

        # The objects in front of G1 do not move: their wave at G1 is computed once per energy
        Objects_before_G1 = [obj for obj in Objects_sorted if obj.DSO < z_G1]
        Objects_from_G1 = [obj for obj in Objects_sorted if obj.DSO >= z_G1]  # G1 and the objects behind it

        for ie, energy in enumerate(tqdm(Energies, desc='energies')):
            w = energy_weights[ie]

            if len(Objects_before_G1) > 0:
                u_before, z_before, px_before = Propagate_Objects(Objects_before_G1, Geometry, energy, padding, px_ref, z_ref, conical)
            else:
                u_before, z_before, px_before = np.ones((n, n), dtype=np.complex128), z_ref, px_ref

            for N in range(steps):
                G1.update_step(N * step_length)

                u, z_prev, px = Propagate_Objects(Objects_from_G1, Geometry, energy, padding, px_before, z_before, conical, u=u_before)

                if z_det > z_prev:
                    dz = z_det - z_prev
                    M = Geometry.calculate_magnification(z_prev, z_det, conical)
                    u = prop.propagate(u, px, dz / M, energy, padding=padding)
                    px *= M

                I_u, px_fine = fine_intensity_at_G2(u, px, Source, M_src, blur_variance_fine, only_x)

                uR = G1.transmission_function(energy, px_G1)
                pxR = px_G1

                if z_det > z_G1:
                    dz = z_det - z_G1
                    M = Geometry.calculate_magnification(z_G1, z_det, conical)
                    uR = prop.propagate(uR, pxR, dz / M, energy, padding=padding)
                    pxR *= M

                I_uR, pxR_fine = fine_intensity_at_G2(uR, pxR, Source, M_src, None, only_x)

                if N == 0:
                    # G2 does not move: its intensity transmission is the same for all the steps (finer grid)
                    G2_intensity = np.abs(G2.transmission_function(energy, px_fine, shape=(G2_rows, I_u.shape[1]))) ** 2 * w
                    G2_intensity_R = np.abs(G2.transmission_function(energy, pxR_fine, shape=(G2_rows, I_uR.shape[1]))) ** 2 * w
                images_sim[N] += block_mean(I_u * G2_intensity, factor_y)
                images_reference_sim[N] += block_mean(I_uR * G2_intensity_R, factor_y)

                if progress_cb is not None and N + 1 < steps:
                    progress_cb(0.9 * (ie + (N + 1) / steps) / len(Energies))

            if progress_cb is not None:
                progress_cb(0.9 * (ie + 1) / len(Energies))

    for N in tqdm(range(steps), desc='post-processing'):
        I_obj = images_sim[N]
        I_ref = images_reference_sim[N]

        if return_raw:
            images_raw.append(np.asarray(I_obj, dtype=np.float32))
            images_reference_raw.append(np.asarray(I_ref, dtype=np.float32))

        if apply_detector:
            px_det = Geometry.pixel_size_at_distance(px_ref, z_ref, z_det, conical)
            I_obj = Detector.applyDetector(I_obj, current_pixel_size=px_det)
            I_ref = Detector.applyDetector(I_ref, current_pixel_size=px_det)

        images.append(I_obj)
        images_reference.append(I_ref)

        if progress_cb is not None:
            progress_cb(0.9 + 0.1 * (N + 1) / total)

    images = np.asarray(images)
    images_reference = np.asarray(images_reference)

    if return_raw:
        images_raw = np.asarray(images_raw)
        images_reference_raw = np.asarray(images_reference_raw)
        return images, images_reference, images_raw, images_reference_raw

    return images, images_reference

def Propagate_Objects(Objects_sorted, Geometry, energy, padding,px_ref, z_ref, conical, u=None):

    # u: wave at z_ref
    if u is None:
        u = np.ones((Objects_sorted[0].n, Objects_sorted[0].n), dtype=np.complex128) #if no wave, then ones (the first wave)
    z_prev = float(z_ref)
    px = float(px_ref)

    grouped_objects = _group_objects_by_dso(Objects_sorted)

    for z_obj, obj_group in grouped_objects:
        z_obj = float(z_obj)

        if z_obj > z_prev:
            dz = z_obj - z_prev
            M  = Geometry.calculate_magnification(z_prev, z_obj, conical)
            u  = prop.propagate(u, px, dz / M, energy, padding=padding)
            px *= M
            z_prev = z_obj

        T = _plane_transmission(obj_group, energy, px)
        u = u * T

    return u, z_prev, px

def Experiment_Phase_Stepping_test(n, Detector, Source, Geometry, Objects, G1, G2, TL_CONFIG, padding = 0):

    Energies = Source.energies
    energy_weights = Source.intensities


    steps = TL_CONFIG.Number_steps
    Movable_Grating = TL_CONFIG.Movable_Grating # 'G1' or 'G2'
    pixel_size = TL_CONFIG.pixel_size
    step_length = TL_CONFIG.Step_length 

    
    if Source.Beam_distribution == "Conical":
        conical = True
    elif Source.Beam_distribution == "Plane":
        conical = False
    else:
        print("Error in Beam_distribution definition: use 'Conical' o 'Plane'.")

    z_det = Geometry.DSD
    if z_det <= 0:
        raise ValueError("Source-Detector distance must be > 0.")
    
 
    images = []
    images_reference = []

    for N in tqdm(range(0,steps), desc='phase steps'):
        if Movable_Grating == 'G2':
            G2_step = N*step_length
            G1_step = 0
        if Movable_Grating == 'G1':
            G1_step = N*step_length
            G2_step = 0
        print(G1_step, G2_step)
        G1.update_step(G1_step)
        G2.update_step(G2_step)

        I_obj = np.zeros((n, n), dtype=float)
        I_ref = np.zeros((n, n), dtype=float)
               
        for energy in Energies: 
            transmission = np.ones((n,n), dtype=complex)
            
            for object in Objects:
                T = object.transmission_function(energy, pixel_size)
                transmission *= T
    
            
            trans_G1 = G1.transmission_function(energy,pixel_size)
            #plt.imshow(np.abs(trans_G1))
            #plt.colorbar()
            #plt.show()
            #G2 = obj.Grating(n, G2.period, G2.DC, G2.pixel_size, G2.thickness, G2.material, G2.step)

            trans_G2 = G2.transmission_function(energy,pixel_size)
        
            # Fresnel propagator
            #print('Propagation distance: '+str(distance/M))
            #g1 = prop.propagate(trans_G1, pixel_size, distance/M, energy)
            z_prev = G1.DSO
            dz = z_det - z_prev
            #print(dz)
            u = prop.propagate(trans_G1*transmission, pixel_size, dz, energy, padding=0)
            uG = prop.propagate(trans_G1, pixel_size, dz, energy, padding=0)

            #plt.imshow(uG.real)
            #plt.colorbar()
            #plt.show()   
            # G2 Transmission
            UObjG2 = (trans_G2*u)
            UG1G2 = (trans_G2*uG)

   
            # Detection
            I_obj += np.abs(UObjG2)**2     
            I_ref += np.abs(UG1G2)**2

        #intensity_reference_blur = utils.convolve(psf_detector, intensity_reference_blur)
        
        # Append the images for each phase step
        images.append(I_obj)
        images_reference.append(I_ref)

    images = np.asarray(images)
    images_reference = np.asarray(images_reference)

    return images, images_reference

def zoom_in(wavefront, factor):
    height, width = wavefront.shape
    new_height, new_width = int(height * factor), int(width * factor)
    
    if new_height == height and new_width == width:
        return wavefront.copy()

    real = wavefront.real
    imag = wavefront.imag
    # Resize the real and imaginary parts
    resized_real = resize(real, (new_height, new_width), order=3, mode="reflect", anti_aliasing=False, preserve_range=True)
    resized_imag = resize(imag, (new_height, new_width), order=3, mode="reflect", anti_aliasing=False, preserve_range=True)
    #resized_real = cv2.resize(wavefront.real, (new_width, new_height), interpolation=cv2.INTER_CUBIC)
    #resized_imag = cv2.resize(wavefront.imag, (new_width, new_height), interpolation=cv2.INTER_CUBIC)
    
    start_y = (new_height - height) // 2
    start_x = (new_width - width) // 2
    
    zoomed_real = resized_real[start_y:start_y + height, start_x:start_x + width]
    zoomed_imag = resized_imag[start_y:start_y + height, start_x:start_x + width]

    zoomed_wavefront = zoomed_real + 1j * zoomed_imag
    
    return zoomed_wavefront
