import json
import unittest

from app.commands import MODES, build_command_registry
from app.panel.localization import web_messages


class CommandGuideTests(unittest.TestCase):
    def test_localized_guide_matches_registry(self):
        registry = build_command_registry()
        messages = json.loads(web_messages())
        self.assertEqual(messages["ru"]["botCommands"].keys(), messages["en"]["botCommands"].keys())
        self.assertEqual(set(messages["ru"]["botCommands"]), {"start", "help"})
        for locale, strings in messages.items():
            with self.subTest(locale=locale):
                for key in ("guideDemo", "guideReplay", "guideStars", "inboxQuiet", "guideTyping"):
                    self.assertTrue(strings[key])
                for mode in ("kawaii", "tsundere", "yandere"):
                    self.assertTrue(strings["modeSamples"][mode])
                    self.assertNotIn("cmd-", strings["modeSamples"][mode])
                for label in strings["appButtons"].values():
                    self.assertTrue(label)
                    self.assertFalse(label.startswith(("app-", "start-btn-")))
                entries = strings["commandList"]
                self.assertEqual([item["name"] for item in entries], list(registry.commands))
                self.assertEqual([item["name"] for item in entries if item["mode"]], list(MODES))
                for item in entries:
                    command = registry.get(item["name"])
                    self.assertTrue(item["description"])
                    self.assertNotEqual(item["description"], command.description)
                    self.assertEqual(item["example"].split()[0], command.name)
                    self.assertEqual(
                        [(flag["short"], flag["long"]) for flag in item["flags"]],
                        [(flag.short, flag.long) for flag in command.flags],
                    )
