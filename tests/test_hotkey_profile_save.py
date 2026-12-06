"""save_hotkey_profile stores the hotkey settings without starting it (fork)."""
from quickres.webview.bridge import Api


def test_save_hotkey_profile_stores_the_three_settings(monkeypatch):
    saved = []
    monkeypatch.setattr("quickres.webview.bridge.config.update_config", saved.append)
    api = Api()

    result = api.save_hotkey_profile("F7", "1920x1080", [1440, 1080])

    assert result["ok"] is True
    assert saved == [{"hotkey": "F7", "native_res": "1920x1080", "stretched_res": "1440x1080"}]
    assert api.get_hotkey_status()["data"]["running"] is False


def test_save_hotkey_profile_rejects_unknown_keys_and_bad_sizes(monkeypatch):
    saved = []
    monkeypatch.setattr("quickres.webview.bridge.config.update_config", saved.append)
    api = Api()

    assert api.save_hotkey_profile("NOPE", "1920x1080", "1440x1080")["ok"] is False
    assert api.save_hotkey_profile("F7", "1920x1080", "wide")["ok"] is False
    assert saved == []
