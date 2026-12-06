"""Fork behavior in panel.html, run against the real <script> block with the
shared Node harness: boot listens right away with the last saved hotkey
profile, and regaining window focus rescans the driver's resolutions into
both the preset cards and the hotkey selects."""
import re
from pathlib import Path

import pytest

from test_panel_pending_polling_reliability import _run_harness


@pytest.fixture(scope="module")
def script():
    html = (Path(__file__).resolve().parents[1] / "quickres/webview/panel.html").read_text(encoding="utf-8")
    return re.search(r"<script>(.*?)</script>", html, re.S).group(1)


_BOOT_SCENARIO = r"""
(async () => {
  const calls = [];
  window.pywebview = {api:{
    get_initial_state: async () => ({ok:true, data:{
      theme:'dark', version:'1.3.2', language:{setting:'en', resolved:'en', options:{en:'English'}}, strings:{},
      current_resolution:{width:1920, height:1080},
      presets:[{width:1920, height:1080, kind:'native', aspect_ratio:'16:9'},
               {width:1536, height:1080, kind:'stretched', aspect_ratio:'64:45'}],
      hotkey: HOTKEY,
      ui_preferences:{collapsed_sections:[], favorite_resolutions:[]},
      monitors:[], pending:{outcomes:[], force_unlockable:false}, faq:[]
    }}),
    start_hotkey: async (...args) => { calls.push(args); return {ok:true, data:{running:true}}; },
  }};
  await boot();
  console.log(JSON.stringify({calls, running:S.hotkey.running, polling:hotkeyPollTimer !== null}));
  process.exit(0);
})().catch(e => fail(e.stack));
"""


def _boot(script, hotkey):
    return _run_harness(script, _BOOT_SCENARIO.replace("HOTKEY", hotkey))


def test_boot_starts_listening_with_the_saved_profile(script):
    result = _boot(script, "{key:'F7', native_res:'1920x1080', stretched_res:'1536x1080', running:false, restore_pending:false}")
    assert result == {"calls": [["F7", "1920x1080", "1536x1080"]], "running": True, "polling": True}


@pytest.mark.parametrize("hotkey", [
    # First run: nothing saved yet, so no key is grabbed before the user picks one.
    "{key:'F6', native_res:'', stretched_res:'', running:false, restore_pending:false}",
    # Already listening: keep the live toggle.
    "{key:'F6', native_res:'1920x1080', stretched_res:'1536x1080', running:true, restore_pending:false}",
    # The previous resolution still needs restoring, which start_hotkey refuses.
    "{key:'F6', native_res:'1920x1080', stretched_res:'1536x1080', running:false, restore_pending:true}",
])
def test_boot_leaves_the_hotkey_alone_without_a_clean_saved_profile(script, hotkey):
    assert _boot(script, hotkey)["calls"] == []


def test_focus_rescan_adds_new_driver_resolutions_to_cards_and_hotkey_selects(script):
    result = _run_harness(script, r"""
(async () => {
  const p = (w, h) => ({label:w + ' x ' + h, width:w, height:h, kind:w === 1920 ? 'native' : 'stretched', aspect_ratio:''});
  S.currentResolution = {width:1920, height:1080};
  S.presets = [p(1920, 1080), p(1536, 1080)];
  renderResSection(S);
  const before = el('qr-hotkey-stretched').children.length;
  let rescans = 0;
  window.pywebview = {api:{
    rescan_resolutions: async () => {
      rescans += 1;
      return {ok:true, data:{current_resolution:{width:1920, height:1080},
                             presets:[p(1920, 1080), p(1536, 1080), p(1650, 1080)]}};
    },
  }};
  for (const fn of windowHandlers.focus) await fn();
  console.log(JSON.stringify({rescans, before, after:el('qr-hotkey-stretched').children.length,
    presets:S.presets.map(x => x.width)}));
  process.exit(0);
})().catch(e => fail(e.stack));
""")
    assert result == {"rescans": 1, "before": 2, "after": 3, "presets": [1920, 1536, 1650]}


_EDIT_API = r"""
  const calls = [];
  window.pywebview = {api:{
    stop_hotkey: async () => { calls.push(['stop']); return {ok:true, data:{running:false}}; },
    start_hotkey: async (...args) => { calls.push(['start', ...args]); return {ok:true, data:{running:true}}; },
    save_hotkey_profile: async (...args) => { calls.push(['save', ...args]); return {ok:true, data:{}}; },
  }};
  const change = el('qr-panel').__handlers.change[0];
  const edit = (id, value) => { el(id).value = value; return change({target:el(id)}); };
"""


def test_edits_while_running_restart_once_with_the_latest_profile(script):
    result = _run_harness(script, r"""
(async () => {
""" + _EDIT_API + r"""
  S.hotkey = {key:'F6', native_res:'1920x1080', stretched_res:'1536x1080', running:true, restore_pending:false};
  edit('qr-hotkey-stretched', '1440x1080');
  await edit('qr-hotkey-key', 'F7');
  console.log(JSON.stringify({calls, hotkey:S.hotkey, draft:S.hotkeyDraft}));
  process.exit(0);
})().catch(e => fail(e.stack));
""")
    assert result == {
        "calls": [["stop"], ["start", "F7", "1920x1080", "1440x1080"]],
        "hotkey": {"key": "F7", "native_res": "1920x1080", "stretched_res": "1440x1080",
                   "running": True, "restore_pending": False},
        "draft": None,
    }


def test_edit_while_stopped_is_saved_without_starting(script):
    result = _run_harness(script, r"""
(async () => {
""" + _EDIT_API + r"""
  S.hotkey = {key:'F6', native_res:'1920x1080', stretched_res:'1536x1080', running:false, restore_pending:false};
  await edit('qr-hotkey-stretched', '1440x1080');
  console.log(JSON.stringify({calls, stretched:S.hotkey.stretched_res, running:S.hotkey.running, draft:S.hotkeyDraft}));
  process.exit(0);
})().catch(e => fail(e.stack));
""")
    assert result == {"calls": [["save", "F6", "1920x1080", "1440x1080"]], "stretched": "1440x1080",
                      "running": False, "draft": None}


def test_edit_back_to_the_running_profile_does_not_restart(script):
    result = _run_harness(script, r"""
(async () => {
""" + _EDIT_API + r"""
  S.hotkey = {key:'F6', native_res:'1920x1080', stretched_res:'1536x1080', running:true, restore_pending:false};
  await edit('qr-hotkey-stretched', '1536x1080');
  console.log(JSON.stringify({calls, draft:S.hotkeyDraft}));
  process.exit(0);
})().catch(e => fail(e.stack));
""")
    assert result == {"calls": [], "draft": None}
