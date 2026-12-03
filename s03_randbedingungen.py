"""Einlass-, Wand- und Anfangsbedingungen aus dem ursprünglichen Projekt."""
import numpy as np

def inlet_profile(g, par):
    return par.U_ref * g.u_open[:, 0].astype(float)

def apply_bc(u, v, g, par):
    u[~g.u_open] = 0.0
    v[~g.v_open] = 0.0
    u[:, 0] = inlet_profile(g, par)
    return u, v

def initial_fields(g, par):
    u = np.zeros((g.ny, g.nx+1))
    v = np.zeros((g.ny+1, g.nx))
    p = np.zeros((g.ny, g.nx))
    u[:, 1:-1] = ((g.y[:, None] >= par.ylength/2) & g.u_open[:, 1:-1]) * par.U_ref
    u[:, -1] = ((g.y >= par.ylength/2) & g.u_open[:, -1]) * par.U_ref
    return (*apply_bc(u, v, g, par), p)


# Deutsche Erklärung / Hinweis zur Vorlesung:
# Randbedingungen: Haftbedingung an Festwänden, vorgegebener Einlass und freier Auslass bilden die Grundlage des Vergleichs.
