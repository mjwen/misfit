"""Neighbor distances and atom indices for structure diagnostics."""

import numpy as np
from ase import Atoms
from matscipy.neighbours import neighbour_list


def neighbor_pairs(coords, cell, pbc, cutoff):
    """Return center indices, neighbor indices, and distances within the cutoff.

    Args:
        coords: Cartesian atom positions in angstroms.
        cell: Lattice vectors, or None for a molecule.
        pbc: Periodicity flag or three flags, one per lattice direction.
        cutoff: Distance cutoff in angstroms.

    Returns:
        Three arrays including periodic images and excluding same-cell self pairs.
    """
    if cell is None or np.ndim(cell) == 0:
        cell, pbc = None, False
    elif pbc is None or (np.ndim(pbc) == 0 and not np.isfinite(pbc)):
        pbc = False
    atoms = Atoms(positions=coords, cell=cell, pbc=pbc)
    # matscipy requires an invertible search cell, including for unboxed molecules.
    if atoms.cell.rank < 3:
        axes = np.flatnonzero(~atoms.cell.mask())
        atoms.center(vacuum=cutoff, axis=axes)

    return neighbour_list("ijd", atoms, cutoff)
