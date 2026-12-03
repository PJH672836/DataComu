import subprocess
import sys

import pytest

from radio_sim.config import BLOCK_SECONDS, CHANNELS, SAMPLE_RATE


@pytest.mark.parametrize("module", ["server", "client"])
def test_entrypoint(module):
    result = subprocess.run(
        [sys.executable, "-m", f"radio_sim.{module}", "--help"],
        check=True, capture_output=True, text=True, timeout=10,
    )
    assert "simulated RF" in result.stdout


def test_defaults():
    assert BLOCK_SECONDS == 0.01
    assert all(0 < frequency < SAMPLE_RATE / 2 for frequency in CHANNELS)
