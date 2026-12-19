from .base import BaseCommand, CommandContext, CommandError
from .calc import CalcCommand
from .fake import FakeCommand
from .flag import TO_BOT
from .parser import ParsedCommand, UnknownFlagError, valid_prefix
from .registry import CommandRegistry
from .result import send_result
from .text import MODES, ModeCommand, SwitchCommand, TypeCommand
from .simple import HelpCommand, RandomCommand, TextCommand


def build_command_registry() -> CommandRegistry:
    return CommandRegistry([
        HelpCommand(),
        CalcCommand(),
        FakeCommand(),
        RandomCommand(),
        TextCommand(),
        *(ModeCommand(mode) for mode in MODES),
        SwitchCommand(),
        TypeCommand(),
    ])
