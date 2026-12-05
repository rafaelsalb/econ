import os
import sys
from pathlib import Path

# One BLAS thread per process, set before numpy loads. The models use small
# matrices, where extra threads only add overhead, and with several processes
# running at once (the gate, the controller's parallel verifiers) 12 threads
# each oversubscribe the cores. An explicit setting in the environment wins.
for _var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ.setdefault(_var, "1")

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from econ.ingest import load_observations


@pytest.fixture(scope="session")
def obs():
    return load_observations()
