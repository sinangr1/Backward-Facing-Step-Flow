"""Druck-Poisson-Gleichung auf dem MAC-Gitter, ausschließlich CG.

Die Matrix hat durch die Druckreferenz am Auslass eine eindeutige Lösung.
Ein residuales Konvergenzkriterium entscheidet, ob ein Zeitschritt gültig ist.
Quelle der Algorithmen: ModSim03 und ModSim06 der Lehrveranstaltung.
"""
import numpy as np
from scipy.sparse import coo_matrix
from s03_randbedingungen import apply_bc

def divergence(u, v, g):
    """Diskrete Divergenz auf den Druck-Zellzentren."""
    return (u[:, 1:] - u[:, :-1]) / g.dx + (v[1:, :] - v[:-1, :]) / g.dy


class PressureSolver:
    def __init__(self, g, par):
        self.g, self.par = g, par
        index = np.full(g.fluid.shape, -1, dtype=int)
        index[g.fluid] = np.arange(g.fluid.sum())
        rows, cols, vals = [], [], []
        diagonal = np.zeros_like(g.fluid, float)
        for j, i in zip(*np.where(g.fluid)):
            k, d = index[j, i], 0.0
            for dj, di, c in ((0, -1, 1 / g.dx ** 2), (0, 1, 1 / g.dx ** 2),
                              (-1, 0, 1 / g.dy ** 2), (1, 0, 1 / g.dy ** 2)):
                jj, ii = j + dj, i + di
                if 0 <= jj < g.ny and 0 <= ii < g.nx and g.fluid[jj, ii]:
                    rows.append(k)
                    cols.append(index[jj, ii])
                    vals.append(-c)
                    d += c
            # Rechte Auslasskante: Dirichlet-Referenzdruck p=0.
            if i == g.nx - 1:
                d += 2 / g.dx ** 2
            diagonal[j, i] = d
            rows.append(k)
            cols.append(k)
            vals.append(d)
        self.A = coo_matrix((vals, (rows, cols)), shape=(g.fluid.sum(),) * 2).tocsc()
        self.diagonal = diagonal
        self.p_previous = np.zeros_like(g.fluid, float)
        self.iterations = 0
        self.total_iterations = 0
        self.max_iterations = 0
        self.solve_count = 0
        self.failed_count = 0
        self.converged = True
        self.residual = 0.0
        self.residual_history = []

    def _solve_cg(self, rhs):
        """Unpräconditioniertes CG nach ModSim06, Residuum in Inf-Norm."""
        x = self.p_previous[self.g.fluid].copy()
        A = self.A
        r = rhs - A @ x
        res = float(np.max(np.abs(r)))
        if res <= self.par.eps:
            return x, 0, res
        direction = r.copy()
        rr = float(np.dot(r, r))
        for k in range(1, self.par.itermax + 1):
            Ad = A @ direction
            denom = float(np.dot(direction, Ad))
            if not np.isfinite(denom) or denom <= 0:
                raise FloatingPointError('CG: ungültiger Nenner (A nicht SPD?).')
            alpha = rr / denom
            x += alpha * direction
            # Exakte Restberechnung vermeidet Fehler nach vielen Zeitstufen.
            r_new = rhs - A @ x
            res = float(np.max(np.abs(r_new)))
            if res <= self.par.eps:
                return x, k, res
            rr_new = float(np.dot(r_new, r_new))
            direction = r_new + (rr_new / max(rr, 1e-300)) * direction
            r, rr = r_new, rr_new
        return x, self.par.itermax, res

    def project(self, F, G, dt):
        """Druck berechnen und Zwischengeschwindigkeiten korrigieren."""
        g, par = self.g, self.par
        rhs = -(par.rho / dt) * divergence(F, G, g)[g.fluid]
        if par.pressure_method != 'cg':
            raise ValueError('Dieser Solver unterstützt ausschließlich CG.')
        x, count, res = self._solve_cg(rhs)
        p = np.zeros(g.fluid.shape, float)
        p[g.fluid] = x
        self.p_previous = p.copy()
        self.iterations = int(count)
        self.total_iterations += int(count)
        self.max_iterations = max(self.max_iterations, int(count))
        self.solve_count += 1
        self.residual = float(res)
        self.converged = bool(res <= par.eps)
        if not self.converged:
            self.failed_count += 1
        if self.solve_count <= 2000 or self.solve_count % 100 == 0:
            self.residual_history.append((self.solve_count, self.residual))

        u, v = F.copy(), G.copy()
        u[:, 1:-1] -= dt / par.rho * np.diff(p, axis=1) / g.dx * g.u_open[:, 1:-1]
        v[1:-1, :] -= dt / par.rho * np.diff(p, axis=0) / g.dy * g.v_open[1:-1, :]
        u[:, -1] += dt / par.rho * 2 * p[:, -1] / g.dx * g.u_open[:, -1]
        apply_bc(u, v, g, par)
        return u, v, p, self.residual

