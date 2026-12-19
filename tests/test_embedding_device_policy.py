import pytest

from llm.device_policy import resolve_embedding_device


def test_auto_device_selects_cuda_when_available():
    assert resolve_embedding_device("auto", cuda_available=True) == "cuda"


def test_auto_device_falls_back_to_cpu_when_cuda_unavailable():
    assert resolve_embedding_device("auto", cuda_available=False) == "cpu"


def test_cpu_override_does_not_require_cuda():
    assert resolve_embedding_device("cpu", cuda_available=False) == "cpu"


def test_cuda_override_rejects_missing_cuda():
    with pytest.raises(RuntimeError, match="CUDA is unavailable"):
        resolve_embedding_device("cuda", cuda_available=False)


def test_device_setting_is_validated():
    with pytest.raises(ValueError, match="must be auto, cpu, or cuda"):
        resolve_embedding_device("tpu", cuda_available=False)


def test_environment_override_is_read(monkeypatch):
    monkeypatch.setenv("FINAI_EMBEDDING_DEVICE", "CPU")
    assert resolve_embedding_device(cuda_available=True) == "cpu"
