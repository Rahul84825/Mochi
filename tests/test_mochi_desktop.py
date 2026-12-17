import unittest
from unittest.mock import Mock, patch
from core.mochi_assistant import Assistant
from core.mochi_desktop import DesktopChanges, DesktopIcons


class DesktopChecks(unittest.TestCase):
    @patch("core.mochi_desktop.set_wallpaper")
    @patch("core.mochi_desktop.wallpaper",return_value=__file__)
    def test_preview_cancel_apply_and_undo(self, current, apply):
        changes = DesktopChanges()
        result = changes.request("suggest an anime wallpaper")
        self.assertEqual(result['preview'], 'anime.png')
        changes.request("cancel")
        changes.request("apply wallpaper")
        apply.assert_not_called()
        changes.request("change my wallpaper to anime")
        changes.request("apply wallpaper")
        self.assertTrue(apply.call_args.args[0].endswith("anime.png"))
        changes.request("undo wallpaper")
        apply.assert_called_with(__file__)

    @patch("core.mochi_desktop.DesktopIcons")
    def test_layout_requires_fresh_matching_preview(self, cls):
        icons = cls.return_value
        icons.items = {"one":1, "two":2}
        icons.positions.return_value = {"one":(10,10),"two":(5,10)}
        icons.plan.return_value = {"one":(5,10),"two":(10,10)}
        changes = DesktopChanges()
        preview = changes.request("my desktop is a mess let's sort it out")
        self.assertTrue(preview["confirm"])
        icons.apply.assert_not_called()
        icons.positions.return_value = {"one":(10,12),"two":(6,10)}
        changes.request("apply layout")
        icons.apply.assert_not_called()
        changes.request("organize my desktop")
        changes.request("apply layout")
        icons.apply.assert_called_once_with(icons.plan.return_value)
        changes.request("undo layout")
        icons.apply.assert_called_with(icons.positions.return_value)

    @patch("win32api.GetSystemMetrics",side_effect=lambda i:1 if i==80 else 480)
    def test_icon_grid(self, metrics):
        icons = DesktopIcons.__new__(DesktopIcons)
        icons.items = {"b":(1,1,"Beta"),"z":(2,0,"Zulu"),"a":(3,1,"Alpha")}
        icons.view = Mock()
        icons.view.GetSpacing.return_value = 95,116
        icons.view.GetAutoArrange.return_value = False
        icons.positions = lambda: {"b":(115,118),"z":(20,2),"a":(210,2)}
        self.assertEqual(icons.plan(), {"z":(20,2),"a":(20,118),"b":(20,234)})

    def test_commands_use_original_executor_without_elevation(self):
        assistant = Assistant()
        assistant.warm()
        assistant.executor = Mock()
        assistant.executor.execute.return_value = {"message":"test result"}
        for text, intent in [("what apps are open","desktop.list_windows"),
                             ("open ChatGPT in Chrome","browser.open_chatgpt"),
                             ("search for ChatGPT in Chrome","web_search"),
                             ("switch to Antigravity","desktop.switch_window"),
                             ("split Chrome and Antigravity side by side","desktop.split")]:
            self.assertEqual(assistant.route(text),"test result")
            call = assistant.executor.execute.call_args
            self.assertEqual(call.args[0]['intent'],intent)
            self.assertFalse(call.kwargs["confirm"])
        assistant.executor.reset_mock()
        assistant.route("shutdown pc")
        assistant.executor.execute.assert_not_called()

    def test_draft_goes_to_verified_handler_intact(self):
        assistant = Assistant()
        assistant.warm()
        with patch.object(assistant.drafts,"_insert",return_value="draft") as insert:
            self.assertEqual(assistant.route("ChatGPT, type 'One and Two.'"),"draft")
            self.assertEqual(insert.call_args.args[1],"One and Two.")
