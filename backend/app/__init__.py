"""DataSentry backend."""
import os

# Must run before numpy is imported. Small hosts give this app a fraction of a
# CPU, and numpy's maths libraries start one thread per core of the whole
# machine, which makes every calculation many times slower there.
for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_name, "1")
