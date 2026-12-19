import json
from pathlib import Path

from aiogram_i18n.cores import FluentRuntimeCore
from fluent.runtime import FluentResource
from fluent.syntax.ast import Message

from ..premium import PLANS


def web_messages() -> str:
    """Render the public web.ftl subset with the bot's Fluent runtime."""
    root = Path(__file__).parents[1] / "locales"
    core = FluentRuntimeCore(path=root / "{locale}", default_locale="ru")
    core.locales.update(core.find_locales())
    messages = {}
    for locale in ("ru", "en"):
        resource = FluentResource((root / locale / "web.ftl").read_text(encoding="utf-8"))
        strings = {}
        for entry in resource.body:
            if not isinstance(entry, Message):
                continue
            key = entry.id.name
            if key == "web-history":
                strings["history"] = {
                    name: core.get(key, locale, days=plan["days"]) for name, plan in PLANS.items()
                }
            else:
                strings[key.removeprefix("web-")] = core.get(key, locale)
        messages[locale] = strings
    return json.dumps(messages, ensure_ascii=False).replace("<", r"\u003c")
