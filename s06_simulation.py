"""Numerische Zeitschritte: Euler + CG bei variabler stabiler Schrittweite."""
from dataclasses import dataclass, field
import numpy as np
from s02_geometrie import make_grid
from s03_randbedingungen import initial_fields, apply_bc
from s04_impuls import choose_dt, intermediate, momentum_rhs
from s05_druck import PressureSolver, divergence

@dataclass
class Simulation:
    par: object
    g: object = field(init=False)
    solver: object = field(init=False)
    u: np.ndarray = field(init=False)
    v: np.ndarray = field(init=False)
    p: np.ndarray = field(init=False)
    F_last: object = field(init=False, default=None, repr=False)
    G_last: object = field(init=False, default=None, repr=False)
    div_max_vor_cg: object = field(init=False, default=None, repr=False)
    t: float = 0.0
    n: int = 0
    last_residual: float = 0.0
    history: list = field(default_factory=list)

    def __post_init__(self):
        self.g = make_grid(self.par)
        self.solver = PressureSolver(self.g, self.par)
        self.u, self.v, self.p = initial_fields(self.g, self.par)
        # Vorläufige Euler-Geschwindigkeiten; bei t=0 noch nicht berechnet.
        self.F_last = None
        self.G_last = None
        self.div_max_vor_cg = None

    def step(self, count=1, target=None):
        limit = self.par.t_end if target is None else min(float(target), self.par.t_end)
        for _ in range(count):
            if self.t >= limit - 1e-10:
                break
            apply_bc(self.u, self.v, self.g, self.par)
            dt_stabil = choose_dt(self.u, self.v, self.g, self.par)
            rest = limit - self.t
            # Nicht einen normalen Schritt und danach einen fast verschwindend
            # kleinen Restschritt erzeugen: beide letzten Schritte teilen.
            # So werden die Druck-Poisson-Quellen nicht durch 1/dt verstärkt.
            if dt_stabil < rest < 1.5 * dt_stabil:
                dt = 0.5 * rest
            else:
                dt = min(dt_stabil, rest)
            if dt <= 1e-12:
                raise FloatingPointError('Die Zeitschrittweite ist zu klein geworden.')
            rhs_now = momentum_rhs(self.u, self.v, self.g, self.par)
            F, G = intermediate(self.u, self.v, dt, self.g, self.par, rhs_now=rhs_now)
            # F/G vor der Druckprojektion sichern, ohne das CFD-Verfahren zu ändern.
            self.F_last = F.copy()
            self.G_last = G.copy()
            # Divergenz der vorläufigen Euler-Geschwindigkeiten VOR dem CG-Löser.
            # Nur Fluidzellen; derselbe diskrete Divergenzoperator wie nach der Korrektur.
            self.div_max_vor_cg = float(np.max(
                np.abs(divergence(F, G, self.g)[self.g.fluid])
            ))
            self.u, self.v, self.p, self.last_residual = self.solver.project(F, G, dt)
            if not all(np.isfinite(z).all() for z in (self.u, self.v, self.p)):
                raise FloatingPointError('Numerische Berechnung instabil: unendlicher oder ungültiger Wert.')
            self.t += dt
            if abs(self.t - limit) < 1e-9:
                self.t = limit
            self.n += 1
            if self.n % 10 == 0 or self.n == 1:
                self.history.append(self.diagnostics())
        return self

    def diagnostics(self):
        g = self.g
        q_in = float(self.u[:,0].sum()*g.dy)
        q_out = float(self.u[:,-1].sum()*g.dy)
        div = float(np.max(np.abs(divergence(self.u,self.v,g)[g.fluid])))
        return dict(t=self.t, step=self.n, q_in=q_in, q_out=q_out,
                    mass_error=abs(q_out-q_in)/max(abs(q_in),1e-12),
                    div_max=div, div_max_vor_cg=self.div_max_vor_cg,
                    pressure_residual=self.last_residual,
                    iterations=self.solver.iterations,
                    pressure_converged=self.solver.converged,
                    pressure_method=self.par.pressure_method,
                    iterations_total=self.solver.total_iterations,
                    iterations_mean=self.solver.total_iterations / max(self.solver.solve_count,1),
                    iterations_max=self.solver.max_iterations,
                    pressure_solve_count=self.solver.solve_count,
                    pressure_failed_count=self.solver.failed_count)

    def change_h(self,h):
        self.par = self.par.with_h(h)
        self.reset()
        return self

    def reset(self):
        self.t, self.n, self.history, self.last_residual = 0.0, 0, [], 0.0
        self.__post_init__()
        return self


# Höhenänderung beginnt mit den ursprünglichen Anfangsbedingungen bei t=0.
