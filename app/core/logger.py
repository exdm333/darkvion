import logging
from logging.handlers import TimedRotatingFileHandler

from pathlib import Path


LOG_DIR: Path = Path(__file__).parents[2] / 'logs'
LOG_FILE: Path = LOG_DIR / 'bot.log'


class ColoredFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        RESET = '\033[0m'
        LEVEL_COLORS = {
            logging.DEBUG: '\033[36m',     # голубой
            logging.INFO: '\033[32m',      # зелёный
            logging.WARNING: '\033[33m',   # жёлтый
            logging.ERROR: '\033[31m',     # красный
            logging.CRITICAL: '\033[41m',  # красный фон
        }
        levelname = record.levelname
        color = LEVEL_COLORS.get(record.levelno, RESET)
        record.levelname = f'{color}{levelname}{RESET}'
        return super().format(record)


def setup_logger() -> logging.Logger:
    LOG_DIR.mkdir(
        parents=True,
        exist_ok=True
    )
    formatter = logging.Formatter(
        '%(asctime)s | %(levelname)s | %(name)s | %(module)s:%(funcName)s:%(lineno)d | %(message)s',
        datefmt='%d.%m.%Y %H:%M:%S'
    )
    file_handler = TimedRotatingFileHandler(
        filename=LOG_FILE,
        when='midnight',
        interval=1,
        backupCount=30,
        encoding='utf-8'
    )
    file_handler.suffix = '%Y-%m-%d'
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(
        ColoredFormatter(
            fmt=formatter._fmt,
            datefmt=formatter.datefmt
        )
    )

    root = logging.getLogger()
    root.setLevel(logging.INFO)

    if root.handlers:
        root.handlers.clear()

    root.addHandler(file_handler)
    root.addHandler(console_handler)

    return root