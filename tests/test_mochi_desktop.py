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
        second = changes.request("change my wallpaper to anime")
        self.assertNotEqual(result["preview"],second["preview"])
        changes.request("apply wallpaper")
        self.assertTrue(apply.call_args.args[0].endswith(second["preview"]))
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

    @patch("core.mochi_desktop.set_wallpaper")
    @patch("core.mochi_desktop.wallpaper",return_value=__file__)
    def test_voice_wallpaper_flow(self, current, apply):
        a=Assistant()
        self.assertTrue(a.route("change the wallpaper")["styles"])
        choices=[a.route("suggest an anime wallpaper")["preview"] for _ in range(3)]
        self.assertEqual(len(set(choices)),3)
        a.route("Apply the out.")
        apply.assert_called_once()
        self.assertEqual(a.route("Undo, Wallpaper."),"Wallpaper restored.")
        apply.assert_called_with(__file__)
        self.assertIn("preview",a.route("apply it"))
        a.route("suggest an anime wallpaper")
        a.route("cancel")
        self.assertIn("preview",a.route("apply it"))

    def test_voice_chatgpt_destination(self):
        a=Assistant()
        a.warm()
        a.executor=Mock()
        a.executor.execute.return_value={"message":"ok"}
        for phrase in ("Open ChatGPT and Chrome","Open Charge Bitty in Chrome.", "open chat g p t in a Chrome tab"):
            a.executor.execute.reset_mock()
            a.route(phrase)
            self.assertEqual(a.executor.execute.call_args.args[0]["intent"],"browser.open_chatgpt")
        with patch.object(a.drafts,"_insert",return_value="draft") as insert:
            a.route("ChatGPT, type 'Open Charge Bitty in Chrome.'")
            self.assertEqual(insert.call_args.args[1],"Open Charge Bitty in Chrome.")

    def test_screen_cleanup(self):
        from core.mochi_assistant import screen_summary
        context=Mock(window_title="Report", extracted_text="Report\nAccessible Controls:\nBudget\nBudget\nPIN: [REDACTED_SENSITIVE_FIELD]\nTotal: 27")
        self.assertEqual(screen_summary(context),"Report. Budget. Total: 27")

    @patch("core.mochi_modes.wait_for_ide",return_value=True)
    def test_mode_commands(self, wait):
        from core.workspace_interaction import application_manager, browser_interaction_manager
        a=Assistant()
        a.warm()
        a.executor=Mock()
        a.executor.execute.return_value={"success":True,"message":"ok"}
        with patch.object(application_manager,'get_application_windows',return_value=[]), \
             patch.object(browser_interaction_manager,'open_or_focus_chatgpt',return_value={"success":True}) as browser:
            self.assertIn("ready",a.route("start study mode"))
            self.assertEqual(a.executor.execute.call_args.args[0]["target"],"antigravity")
            browser.assert_called_once()
        a.executor.reset_mock()
        self.assertTrue(a.route("turn on gaming mode")["gaming"])
        a.executor.execute.assert_not_called()
        a.route("cancel")
        a.executor.execute.assert_not_called()
        a.route("open game mode")
        with patch("core.mochi_modes.open_discord", return_value="Discord is open.") as discord:
            self.assertIn("Discord is open", a.route("Yes, apply."))
            discord.assert_called_once()
            self.assertEqual(a.executor.execute.call_args.args[0]["target"], "valorant")
            a.route("open gaming mode")
            a.route("with discord")
            self.assertEqual(discord.call_count, 2)

    @patch("core.mochi_modes.wait_for_ide",return_value=True)
    def test_current_project(self, wait):
        from pathlib import Path
        from core.workspace_interaction import application_manager, workspace_manager
        a=Assistant()
        with patch("core.mochi_modes.explorer_project",return_value=Path.cwd()), \
             patch.object(application_manager,"open_workspace_in_antigravity",
                          return_value={"success":True,"message":"ok"}) as launch, \
             patch.object(workspace_manager,"track_workspace"):
            self.assertEqual(a.route("open this project into anti-gravity IDE"),"ok")
            launch.assert_called_once_with(Path.cwd())

    def test_fullscreen_exit_requires_youtube_and_exit_control(self):
        from core.workspace_interaction.chrome_accessibility import ChromeWindow
        chrome=Mock()
        button=Mock(CurrentClassName="ytp-fullscreen-button ytp-button", CurrentName="Exit full screen (f)")
        chrome.controls.return_value=[button]
        chrome.selected_url.return_value="https://example.org/"
        self.assertFalse(ChromeWindow.leave_fullscreen_video(chrome))
        chrome.selected_url.return_value="https://www.youtube.com/watch?v=test"
        button.CurrentName="Full screen (f)"
        self.assertFalse(ChromeWindow.leave_fullscreen_video(chrome))
        button.CurrentName="Exit full screen (f)"
        self.assertTrue(ChromeWindow.leave_fullscreen_video(chrome))
        button.GetCurrentPattern.return_value.QueryInterface.return_value.Invoke.assert_called_once()

    @patch("core.mochi_desktop.wallpaper", return_value=__file__)
    def test_short_style_answers(self, current):
        a = Assistant()
        for answer in ("Northern lights.", "Northern lightings", "the northern lights"):
            self.assertTrue(a.route("Change my wallpapers.")["styles"])
            self.assertEqual(a.route(answer)["preview"], "aurora.png")
            a.route("cancel")
        a.route("change my wallpaper")
        a.route("cancel")
        self.assertIsNone(a.changes.request("northern lights"))

    @patch("core.mochi_modes.wait_for_ide", return_value=True)
    def test_this_and_last_are_distinct(self, wait):
        from pathlib import Path
        from core.workspace_interaction import application_manager, workspace_manager
        a = Assistant()
        with patch("core.mochi_modes.explorer_project", return_value=None) as selected, \
             patch("core.mochi_modes.recent_project", return_value=Path.cwd()) as recent, \
             patch.object(application_manager, "open_workspace_in_antigravity",
                          return_value={"success":True,"message":"ok"}) as launch, \
             patch.object(workspace_manager,"track_workspace"):
            self.assertIn("Explorer", a.route("Open this project in Attentic Gravity."))
            launch.assert_not_called()
            recent.assert_not_called()
            self.assertEqual(a.route("Open the last project in Antigravity."), "ok")
            launch.assert_called_once_with(Path.cwd())
            selected.assert_called_once()

    @patch("core.mochi_modes.open_project", return_value="selected")
    def test_project_transcripts(self, launch):
        a = Assistant()
        for phrase, target in (("Open this folder in Integrity.", "this"),
                               ("Open last project in integrity", "last"),
                               ("Open this project in Anti Gravity IDE", "this"),
                               ("Open the selected folder in Antigravity", "selected")):
            self.assertEqual(a.route(phrase), "selected")
            launch.assert_called_with(target)

    @patch("core.mochi_modes.study_search", return_value=(True, "Results open."))
    def test_study_commands(self, search):
        from core.workspace_interaction import application_manager as manager, browser_interaction_manager as browser
        a = Assistant()
        a.executor = Mock()
        a.executor.execute.return_value = {"success":True}
        with patch.object(manager, "get_application_windows", return_value=[{"title":"Antigravity IDE"}]) as windows, \
             patch.object(browser, "open_or_focus_chatgpt", return_value={"success":True}):
            for command, topic in (("Start study mode and today we will learn Python.", "Python"),
                                   ("Open steady mode and we will do something like NumPy.", "NumPy"),
                                   ("Start study mode for pandas", "pandas"),
                                   ("Study mode for Node.js", "Node.js")):
                self.assertIn("ready", a.route(command))
                search.assert_called_with(manager, topic)
            search.reset_mock()
            windows.reset_mock()
            windows.side_effect = [[], [{"title":"Untitled - Notepad"}], [{"title":"Antigravity IDE"}]]
            result = a.route("Start study mode, open Notepad and don't open anti-gravity.")
            self.assertIn("Notepad", result)
            self.assertNotIn("Antigravity", result)
            self.assertEqual(a.executor.execute.call_args.args[0]["target"], "notepad")
            self.assertTrue(all(call.args == ("notepad",) for call in windows.call_args_list))
            self.assertIn("Antigravity", a.route("start study mode"))
            search.assert_not_called()

    def test_study_search_requires_correct_query(self):
        from core.mochi_modes import study_search
        manager = Mock()
        manager.get_application_windows.return_value = [{"hwnd":1}]
        with patch("core.workspace_interaction.chrome_accessibility.ChromeWindow") as window, \
             patch("core.mochi_modes.time.sleep"):
            window.return_value.selected_url.side_effect = [
                "https://www.youtube.com/results?search_query=pandas+tutorial",
                "https://www.youtube.com/results?search_query=C%2B%2B+tutorial"]
            self.assertTrue(study_search(manager, "C++")[0])
            manager.open_chatgpt_in_chrome.assert_called_once_with(
                "https://www.youtube.com/results?search_query=C%2B%2B+tutorial")
            self.assertEqual(window.call_count, 2)

    def test_search_or_reason(self):
        a = Assistant()
        a.warm()
        a.executor = Mock()
        a.executor.execute.return_value = {"message":"Searching"}
        self.assertEqual(a.route("Open Chrome and search for what's photosynthesis"), "Searching")
        node = a.executor.execute.call_args.args[0]
        self.assertEqual((node["intent"],node["query"],node["browser"]),
                         ("web_search","what's photosynthesis","chrome"))
        a.executor.reset_mock()
        self.assertIsNone(a.route("What's photosynthesis?"))
        a.executor.execute.assert_not_called()

    def test_here_and_input_box(self):
        a = Assistant()
        a.warm()
        with patch.object(a.drafts, "_insert", return_value="checked") as write:
            for phrase in ("Type here 'Alpha and Beta!'", "type 'Alpha and Beta!' here",
                           "Type into the input box 'Alpha and Beta!'", "Dictate Alpha and Beta!"):
                self.assertEqual(a.route(phrase), "checked")
                self.assertEqual(write.call_args.args[:2], ("", "Alpha and Beta!"))

    def test_single_use_review(self):
        a = Assistant()
        a.warm()
        a.executor = Mock()
        a.executor.execute.return_value = {"message":"mock"}
        token = a.route("close notepad")["review"]
        a.approve("wrong")
        a.executor.execute.assert_not_called()
        self.assertEqual(a.approve(token),"mock")
        a.approve(token)
        a.executor.execute.assert_called_once()
        self.assertEqual(a.executor.execute.call_args.args[0]["intent"], "close_app")
        a.executor.reset_mock()
        token = a.route("close notepad")["review"]
        a.route("cancel preview")
        a.approve(token)
        a.executor.execute.assert_not_called()
