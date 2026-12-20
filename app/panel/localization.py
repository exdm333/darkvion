import json
from pathlib import Path

from aiogram_i18n.cores import FluentRuntimeCore
from fluent.runtime import FluentResource
from fluent.syntax.ast import Message

from ..commands import ModeCommand, build_command_registry
from ..premium import PLANS


def web_messages() -> str:
    """Render the public web.ftl subset with the bot's Fluent runtime."""
    root = Path(__file__).parents[1] / "locales"
    core = FluentRuntimeCore(path=root / "{locale}", default_locale="ru")
    core.locales.update(core.find_locales())
    registry = build_command_registry()
    messages = {}
    for locale in ("ru", "en"):
        resource = FluentResource((root / locale / "web.ftl").read_text(encoding="utf-8"))
        strings = {"botCommands": {}}
        for entry in resource.body:
            if not isinstance(entry, Message):
                continue
            key = entry.id.name
            if key.startswith("web-bot-"):
                strings["botCommands"][key.removeprefix("web-bot-")] = core.get(key, locale)
            elif key == "web-history":
                strings["history"] = {
                    name: core.get(key, locale, days=plan["days"]) for name, plan in PLANS.items()
                }
            else:
                strings[key.removeprefix("web-")] = core.get(key, locale)
        # Preview the actual localized replies without executing commands.
        strings["modeSamples"] = {
            "kawaii": strings["guideHello"] + " " + core.get("cmd-kawaii-1", locale),
            "tsundere": core.get("cmd-tsundere-hello", locale),
            "yandere": core.get("cmd-yandere-hello", locale),
        }
        strings["appButtons"] = {
            page: core.get("app-" + page, locale)
            for page in ("commands", "profile", "connect", "settings", "notifications", "pin", "premium")
        }
        strings["appButtons"]["start"] = core.get("start-btn-app", locale)
        strings["commandList"] = [
            {
                "name": command.name,
                "description": core.get(command.description, locale),
                "example": command.usage or command.name,
                "mode": isinstance(command, ModeCommand),
                "flags": [
                    {"short": flag.short, "long": flag.long, "description": core.get(flag.description, locale)}
                    for flag in command.flags
                ],
            }
            for command in registry.commands.values()
        ]
        messages[locale] = strings
    return json.dumps(messages, ensure_ascii=False).replace("<", r"\u003c")
