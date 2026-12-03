"""Dimensionslose Modellparameter. Quelle: sinangr1/Backward-Facing-Step/s01_parameter.py.

Die Kanalhöhe beträgt 2; daher ist h=5 in dieser Geometrie unzulässig.
"""
from dataclasses import dataclass, replace, asdict

@dataclass(frozen=True)
class Parameter:
    imax: int = 100
    jmax: int = 20
    xlength: float = 10.0
    ylength: float = 2.0
    x_step: float = 2.0
    h: float = 1.0
    U_ref: float = 1.0
    L_ref: float = 1.0
    rho: float = 1.0
    Re: float = 100.0
    dt: float = 0.05
    t_end: float = 500.0
    tau: float = 0.5
    alpha: float = 0.9
    eps: float = 1e-3
    omg: float = 1.7
    itermax: int = 500
    pressure_method: str = 'cg'
    method: str = 'euler'  # Einziges Zeitverfahren dieser Präsentation.

    @property
    def nu(self):
        return self.U_ref * self.L_ref / self.Re

    @property
    def dx(self):
        return self.xlength / self.imax

    @property
    def dy(self):
        return self.ylength / self.jmax

    def with_h(self, h):
        snapped = round(float(h) / self.dy) * self.dy
        return replace(self, h=round(snapped, 8))

    def validate(self):
        if self.imax < 8 or self.jmax < 6:
            raise ValueError('imax muss mindestens 8 und jmax mindestens 6 betragen.')
        if not (0 < self.h < self.ylength - 2*self.dy):
            raise ValueError(f'Für die Stufenhöhe muss 0 < h < {self.ylength - 2*self.dy:g} gelten. h=5 ist für diese Geometrie unzulässig.')
        if abs(self.h/self.dy - round(self.h/self.dy)) > 1e-8:
            raise ValueError('h muss ein ganzzahliges Vielfaches von dy sein (with_h verwenden).')
        if abs(self.x_step/self.dx - round(self.x_step/self.dx)) > 1e-8:
            raise ValueError('x_step muss ein ganzzahliges Vielfaches von dx sein.')
        if self.Re <= 0 or self.rho <= 0 or self.U_ref <= 0:
            raise ValueError('Re, rho und U_ref müssen positiv sein.')
        if not 0 <= self.alpha <= 1:
            raise ValueError('alpha muss zwischen 0 und 1 liegen.')
        if self.pressure_method != 'cg' or self.method != 'euler':
            raise ValueError('In dieser Präsentation sind ausschließlich Euler und CG erlaubt.')
        if not (self.dt > 0 and self.t_end > 0 and self.tau > 0):
            raise ValueError('dt, t_end und tau müssen positiv sein.')
        return self

    def to_dict(self):
        return dict(asdict(self), nu=self.nu)


# Vorlesungsbezug: ModSim03 (NSE/Geometrie) und ModSim06 (CG).
