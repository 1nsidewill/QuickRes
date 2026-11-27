"""Custom resolutions from the GPU driver join the preset list (fork)."""
from quickres import display
from quickres.webview.bridge import Api


def test_driver_presets_are_same_height_modes_missing_from_quick_list(monkeypatch):
    monkeypatch.setattr(display, "get_supported_resolutions", lambda: {
        (1920, 1080), (1536, 1080), (1650, 1080), (1728, 1080),  # native, built-in, two customs
        (1366, 768), (800, 600), (2560, 1440),                   # other heights stay out
    })
    assert display.get_driver_presets(1080) == [
        ("1728 x 1080", 1728, 1080),
        ("1650 x 1080", 1650, 1080),
    ]


def test_resolution_state_reuses_the_scan_until_rescan_or_height_change(monkeypatch):
    modes = {(1920, 1080), (1650, 1080)}
    scans = []
    current = [(1920, 1080)]
    monkeypatch.setattr("quickres.webview.bridge.display.get_current_resolution", lambda: current[0])
    monkeypatch.setattr(
        "quickres.webview.bridge.display.get_supported_resolutions",
        lambda: scans.append(1) or set(modes),
    )
    api = Api()

    def extras(data):
        return [(p["width"], p["height"]) for p in data["presets"][len(display.QUICK_LIST):]]

    assert extras(api.get_resolution_state()["data"]) == [(1650, 1080)]
    modes.add((1700, 1080))
    assert extras(api.get_resolution_state()["data"]) == [(1650, 1080)]
    assert len(scans) == 1, "the passive poll must reuse the cached driver scan"

    assert extras(api.rescan_resolutions()["data"]) == [(1700, 1080), (1650, 1080)]
    assert len(scans) == 2

    current[0] = (1280, 960)  # another height has its own candidates
    assert extras(api.get_resolution_state()["data"]) == []
    assert len(scans) == 3
