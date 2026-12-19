from .base import BaseCommand
from .flag import Flag, TO_BOT
from .parser import CommandParser


class CommandRegistry:
    def __init__(self, commands: list[BaseCommand]) -> None:
        self.parser = CommandParser()
        self.global_flags = (TO_BOT,)
        self.commands = {command.name: command for command in commands}
        if len(self.commands) != len(commands):
            raise ValueError('Duplicate command name')

    def get(self, name: str) -> BaseCommand | None:
        return self.commands.get(name)

    def flags_for(self, command: BaseCommand) -> tuple[Flag, ...]:
        return self.global_flags + command.flags
