from dataclasses import dataclass


@dataclass(frozen=True)
class Flag:
    short: str
    long: str
    description: str


TO_BOT = Flag('-tb', '--to-bot', 'flag-to-bot-desc')
