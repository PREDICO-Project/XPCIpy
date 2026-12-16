import warnings


class Geometry():
    def __init__(self, DSD=None):

        #self.DG0G1 = DG0G1
        #self.DG1G2 = DG1G2 
        #self.DSD = self.distance_Source_Detector()
        #self.Magnification = self.calculate_magnification()
        #self.DOD = DG1G2
        self.DSD = DSD

    @staticmethod
    def energy_to_wavelength_um(energy_keV):
        if energy_keV <= 0:
            raise ValueError("energy_keV must be > 0.")
        return 1.23984193 / (energy_keV * 1000)

    @staticmethod
    def wavelength_to_energy_keV(wavelength_um):
        if wavelength_um <= 0:
            raise ValueError("wavelength_um must be > 0.")
        return 1.23984193 / (wavelength_um * 1000)

    def period_G1_image(self, p1, eta):
        return p1*self.Magnification/eta
    
    @staticmethod
    def fractional_Talbot_distance(period, energy_keV, grating_type):
        """
        First (plane-wave) Talbot distance at which a grating's self-image is analysed.

        Args:
            period (float): Grating period (µm).
            energy_keV (float): Photon energy (keV).
            grating_type (str): 'phase_pi' (``p^2 / (8 lambda)``), 'phase_pi_2' (``p^2 / (2 lambda)``) or 'custom'/'absorption' (full Talbot distance ``2 p^2 / lambda``).

        Returns:
            float: Distance (cm).

        Raises:
            ValueError: For an unknown grating type.
        """
        wavelength = Geometry.energy_to_wavelength_um(energy_keV)
        factors = {'phase_pi': 1.0 / 8.0, 'phase_pi_2': 0.5, 'custom': 2.0, 'absorption': 2.0}
        key = str(grating_type).lower()
        if key not in factors:
            raise ValueError(f"Unknown grating type {grating_type!r}. Use 'phase_pi', 'phase_pi_2' or 'custom'.")
        return factors[key] * period**2 / wavelength * 1e-4

    def Talbot_design(self, Source, TL_CONFIG):
        """
        Design a Talbot-Lau interferometer: G1-G2 distance, G2 period and magnification.

        The fractional Talbot distance is ``m * p1^2 / (8*lambda)`` for a pi grating and
        ``m * p1^2 / (2*lambda)`` for a pi/2 grating, evaluated at the design energy. For a
        cone beam it is corrected for magnification and the G2 period is scaled by M.

        Args:
            Source (Source): Source object (beam distribution, mean energy used as fallback).
            TL_CONFIG (TL_CONFIG): Configuration with G1_Period (µm), TL_multiple, DSG1 (cm), G1_type and Design_energy (keV).

        Returns:
            dict: ``talbot_distance`` (first plane-wave fractional Talbot distance, m=1, cm), ``distance`` (G1-G2 distance, cm), ``G2_period`` (µm), ``M`` (G2/G1 magnification) and ``design_energy`` (keV).

        Raises:
            ValueError: For an unsupported G1_type or Beam_distribution, or a non-physical geometry.
        """
        Period_G1 = TL_CONFIG.G1_Period
        Talbot_multiple = TL_CONFIG.TL_multiple
        DSG1 = TL_CONFIG.DSG1

        design_energy = getattr(TL_CONFIG, 'Design_energy', None)
        if design_energy is None or design_energy <= 0:
            design_energy = Source.mean_energy
            warnings.warn(f"TL_CONFIG.Design_energy not set, using the mean spectrum energy ({design_energy:.2f} keV) to design the interferometer.")
        if TL_CONFIG.G1_type == 'phase_pi':
            period_factor = 0.5
        elif TL_CONFIG.G1_type == 'phase_pi_2':
            period_factor = 1.0
        else:
            raise ValueError(f"Unsupported G1_type for Talbot design: {TL_CONFIG.G1_type!r}. Use 'phase_pi' or 'phase_pi_2'.")
        talbot_distance = self.fractional_Talbot_distance(Period_G1, design_energy, TL_CONFIG.G1_type)
        plane_distance = Talbot_multiple * talbot_distance

        if Source.Beam_distribution == 'Conical':
            if DSG1 <= plane_distance:
                raise ValueError(f"Source-G1 distance ({DSG1} cm) must be larger than the fractional Talbot distance ({plane_distance:.4g} cm) for a cone beam.")
            distance = DSG1 * plane_distance / (DSG1 - plane_distance)
            M = (DSG1 + distance) / DSG1
        elif Source.Beam_distribution == 'Plane':
            distance = plane_distance
            M = 1.0
        else:
            raise ValueError(f"Unsupported Beam_distribution: {Source.Beam_distribution}")

        G2_period = Period_G1 * M * period_factor

        return {'talbot_distance': talbot_distance, 'distance': distance, 'G2_period': G2_period, 'M': M, 'design_energy': design_energy}

    def calculate_Talbot_distance_and_G2period(self, Source, TL_CONFIG):
        """
        G1-G2 distance and G2 period of a Talbot-Lau interferometer.
        
        Parameters
        ----------
        Source : Source
            Source object.
        TL_CONFIG : TL_CONFIG
            Interferometer configuration.

        Returns
        -------
        distance : float
            G1-G2 distance (cm).
        G2Period : float
            G2 period (µm).
        """
        design = self.Talbot_design(Source, TL_CONFIG)
        return design['distance'], design['G2_period']

    def calculate_magnification(self, distance_1, distance_2, conical):
        # distance1 and distance2 are measured from same point
        if not conical:
            return 1
        if distance_1 <= 0:
            raise ValueError("distance_1 must be > 0 for conical magnification.")
        
        return distance_2/distance_1

    def pixel_size_at_distance(self, original_px, distance_1, distance_2, conical):

        return original_px * self.calculate_magnification(distance_1, distance_2, conical)
    
    
    def calculate_Fresnel_number(self, distance, pixel_size, energy):
        # energy in keV, distance in cm, pixel_size in um
        if distance <= 0:
            raise ValueError("distance must be > 0.")
        if pixel_size <= 0:
            raise ValueError("pixel_size must be > 0.")
        wavelength = self.energy_to_wavelength_um(energy)
        return pixel_size**2/(wavelength*distance*10**(4))

    def calculate_geometric_blur(self, source_size, distance_source_object, distance_object_detector, conical=True):
        # Returns penumbra blur in um at detector plane due to finite source size.
        return source_size * (distance_object_detector / distance_source_object)

