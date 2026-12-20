from dataclasses import dataclass
import re
import unicodedata

from .flag import Flag


DEFAULT_PREFIXES = ('.', '!')


def valid_prefix(value: object) -> bool:
    return isinstance(value, str) and len(value) == 1 and unicodedata.category(value)[0] in ('P', 'S')


@dataclass(frozen=True)
class ParsedCommand:
    prefix: str
    name: str
    rest: str


class UnknownFlagError(ValueError):
    def __init__(self, flag: str) -> None:
        self.flag = flag
        super().__init__(flag)


class CommandParser:
    def parse(self, text: str, prefix: str | None) -> ParsedCommand | None:
        prefixes = (prefix,) if valid_prefix(prefix) else DEFAULT_PREFIXES
        if not text or text[0] not in prefixes:
            return None
        match = re.fullmatch(r'([a-zA-Z][a-zA-Z0-9_]{0,31})(?:\s+(.*))?', text[1:], re.S)
        if not match:
            return None
        return ParsedCommand(text[0], match[1].lower(), match[2] or '')

    def extract_flags(
        self,
        rest: str,
        flags: tuple[Flag, ...]
    ) -> tuple[set[Flag], str]:
        names = {name: flag for flag in flags for name in (flag.short, flag.long)}
        found = set()
        parts = []
        start = 0
        for match in re.finditer(r'(?<!\S)(?:--|--?[a-zA-Z]\S*)(?!\S)', rest):
            token = match[0]
            if token != '--' and token not in names:
                raise UnknownFlagError(token)
            parts.append(rest[start:match.start()].rstrip())
            start = match.end()
            if token == '--':
                break
            found.add(names[token])
        parts.append(rest[start:])
        return found, ' '.join(part.strip() for part in parts if part.strip())
