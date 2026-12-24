"""The GPU line of this machine: nvidia-smi prints an error instead of numbers when the driver was updated but not reloaded."""
import pytest

from overview import state


@pytest.mark.parametrize("answer, gpu", [
    ("12, 1000, 20480, 45\n", {"util": 12, "vram_used": 1000, "vram_total": 20480, "temp": 45}),
    ("Failed to initialize NVML: Driver/library version mismatch\n", None),
    ("[N/A], 1000, 20480, 45\n", None),
    ("", None)])
def test_gpu_reading(monkeypatch, answer, gpu):
    monkeypatch.setattr(state, "_run", lambda cmd, **_: answer if cmd[0] == "nvidia-smi" else "")
    assert state._local_load().get("gpu") == gpu
