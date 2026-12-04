"""Tests for Intel Arc (Alchemist / Battlemage) GPU detection on xe/i915 sysfs."""

import itertools

import pytest

import gpu


def _card(root, n, device, *, vendor="0x8086", pci="0000:0%d:00.0", lmem=None,
          temps=None, energy=None, idle=None):
    """Build a fake /sys/class/drm/cardN/device tree."""
    pci_dir = root / "devices" / (pci % n)
    pci_dir.mkdir(parents=True)
    (pci_dir / "vendor").write_text(vendor + "\n")
    (pci_dir / "device").write_text(device + "\n")
    if lmem is not None:
        (pci_dir / "lmem_total_bytes").write_text(f"{lmem}\n")
    hwmon = pci_dir / "hwmon" / "hwmon1"
    hwmon.mkdir(parents=True)
    for i, (label, value) in enumerate((temps or {}).items(), start=2):
        (hwmon / f"temp{i}_label").write_text(label + "\n")
        (hwmon / f"temp{i}_input").write_text(f"{value}\n")
    if energy is not None:
        (hwmon / "energy1_label").write_text("card\n")
        (hwmon / "energy1_input").write_text(f"{energy}\n")
    if idle is not None:
        gt = pci_dir / "tile0" / "gt0" / "gtidle"
        gt.mkdir(parents=True)
        (gt / "name").write_text("gt0-rc\n")
        (gt / "idle_residency_ms").write_text(f"{idle}\n")
    card = root / "class" / "drm" / f"card{n}"
    card.mkdir(parents=True)
    (card / "device").symlink_to(pci_dir)
    return pci_dir


def _set(pci_dir, *, energy=None, idle=None):
    if energy is not None:
        (pci_dir / "hwmon" / "hwmon1" / "energy1_input").write_text(f"{energy}\n")
    if idle is not None:
        (pci_dir / "tile0" / "gt0" / "gtidle" / "idle_residency_ms").write_text(f"{idle}\n")


@pytest.fixture
def sysfs(tmp_path, monkeypatch):
    monkeypatch.setattr(gpu, "_DRM_SYS", str(tmp_path / "class" / "drm"))
    monkeypatch.setattr(gpu, "_INTEL_COUNTERS", {})
    monkeypatch.setattr(gpu, "decode_gpu_assignment", lambda: None)
    clock = itertools.count(100.0, 1.0)  # each sample is one second later
    monkeypatch.setattr(gpu.time, "monotonic", lambda: next(clock))
    monkeypatch.setattr(gpu.time, "sleep", lambda _seconds: None)
    return tmp_path


class TestIntelDiscovery:
    def test_skips_igpu_and_other_vendors(self, sysfs):
        _card(sysfs, 0, "0x7d67")  # Arrow Lake iGPU
        _card(sysfs, 1, "0xe223", temps={"pkg": 52000})
        _card(sysfs, 2, "0x744c", vendor="0x1002")  # AMD
        gpus = gpu.get_gpu_info_intel_detailed()
        assert [g.name for g in gpus] == ["Intel Arc Pro B70"]

    def test_none_without_intel_discrete(self, sysfs):
        _card(sysfs, 0, "0x7d67")
        assert gpu.get_gpu_info_intel_detailed() is None

    def test_cards_sorted_numerically(self, sysfs):
        for n in (10, 2):
            _card(sysfs, n, "0xe20b", pci="0000:%02d:00.0")
        gpus = gpu.get_gpu_info_intel_detailed()
        assert [g.uuid for g in gpus] == ["intel-0000:02:00.0", "intel-0000:10:00.0"]


class TestIntelMemory:
    def test_battlemage_uses_sku_size_and_marks_usage_unavailable(self, sysfs):
        _card(sysfs, 1, "0xe211")
        (g,) = gpu.get_gpu_info_intel_detailed()
        assert g.name == "Intel Arc Pro B60"
        assert g.memory_total_mb == 24576
        assert g.memory_used_mb == 0
        assert g.memory_usage_available is False

    def test_lmem_total_bytes_wins(self, sysfs):
        _card(sysfs, 1, "0x56a0", lmem=16 * 1024**3)  # A770 16 GB
        (g,) = gpu.get_gpu_info_intel_detailed()
        assert g.memory_total_mb == 16384

    def test_unknown_size_is_zero(self, sysfs):
        _card(sysfs, 1, "0x56a0")  # A770 ships in 8 and 16 GB
        (g,) = gpu.get_gpu_info_intel_detailed()
        assert g.memory_total_mb == 0
        assert g.name == "Intel Arc A770"


class TestIntelTelemetry:
    def test_temperature_prefers_pkg(self, sysfs):
        _card(sysfs, 1, "0xe223", temps={"vram": 61000, "pkg": 55000})
        (g,) = gpu.get_gpu_info_intel_detailed()
        assert g.temperature_c == 55 and g.temperature_available

    def test_rates_from_two_samples(self, sysfs):
        card = _card(sysfs, 1, "0xe223", energy=1_000_000_000, idle=50_000)
        gpu.get_gpu_info_intel_detailed()  # primes the counters
        _set(card, energy=1_200_000_000, idle=50_250)  # +200 J, 250 ms idle in 1 s
        (g,) = gpu.get_gpu_info_intel_detailed()
        assert g.power_w == 200.0
        assert g.utilization_percent == 75 and g.utilization_available

    def test_missing_counters_are_unavailable(self, sysfs):
        _card(sysfs, 1, "0xe223")
        (g,) = gpu.get_gpu_info_intel_detailed()
        assert g.power_w is None
        assert g.utilization_available is False
        assert g.temperature_available is False

    def test_counter_reset_is_not_negative(self, sysfs):
        card = _card(sysfs, 1, "0xe223", energy=5_000_000, idle=9_000)
        gpu.get_gpu_info_intel_detailed()
        _set(card, energy=1_000, idle=10)  # driver reload
        (g,) = gpu.get_gpu_info_intel_detailed()
        assert g.power_w is None and g.utilization_available is False


class TestIntelSummary:
    def test_no_split_reports_one_card_of_capacity(self, sysfs, monkeypatch):
        monkeypatch.setattr(gpu, "_live_env_value", lambda key: "none")
        for n in (1, 2):
            _card(sysfs, n, "0xe223")
        info = gpu.get_gpu_info_intel()
        assert info.memory_total_mb == 32768
        assert info.gpu_count == 2
        assert info.gpu_backend == "intel"

    def test_layer_split_sums_cards(self, sysfs, monkeypatch):
        monkeypatch.setattr(gpu, "_live_env_value", lambda key: "layer")
        for n in (1, 2):
            _card(sysfs, n, "0xe223")
        info = gpu.get_gpu_info_intel()
        assert info.memory_total_mb == 65536
        assert info.gpu_count == 2

    def test_no_split_uses_selected_card_not_largest(self, sysfs, monkeypatch):
        values = {"LLAMA_ARG_DEVICE": "Vulkan1", "LLAMA_ARG_SPLIT_MODE": "none"}
        monkeypatch.setattr(gpu, "_live_env_value", lambda key: values.get(key, ""))
        _card(sysfs, 0, "0x7d67")  # iGPU is Vulkan0
        _card(sysfs, 1, "0xe20b")  # B580 is Vulkan1
        _card(sysfs, 2, "0xe223")  # B70 is Vulkan2
        info = gpu.get_gpu_info_intel()
        assert info.name == "Intel Arc B580"
        assert info.memory_total_mb == 12288
        assert info.gpu_count == 2

    def test_layer_split_sums_selected_subset(self, sysfs, monkeypatch):
        values = {"LLAMA_ARG_DEVICE": "Vulkan0,Vulkan2", "LLAMA_ARG_SPLIT_MODE": "row"}
        monkeypatch.setattr(gpu, "_live_env_value", lambda key: values.get(key, ""))
        _card(sysfs, 0, "0xe20b")
        _card(sysfs, 1, "0xe223")
        _card(sysfs, 2, "0xe223")
        info = gpu.get_gpu_info_intel()
        assert info.memory_total_mb == 45056
        assert info.gpu_count == 3

    @pytest.mark.parametrize("backend", ["intel", "sycl"])
    def test_get_gpu_info_routes_intel_backends(self, sysfs, monkeypatch, backend):
        monkeypatch.setenv("GPU_BACKEND", backend)
        monkeypatch.setattr(gpu, "_live_env_value", lambda key: "")
        monkeypatch.setattr(gpu, "get_gpu_info_nvidia", lambda: pytest.fail("nvidia probed"))
        _card(sysfs, 1, "0xe20b")
        info = gpu.get_gpu_info()
        assert info.name == "Intel Arc B580"
        assert info.memory_total_mb == 12288
