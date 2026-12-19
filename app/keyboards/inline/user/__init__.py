from .start_kbd import start_kb
from .connect_kbd import connect_kb
from .pin_kbd import pin_kb
from .premium_kbd import premium_kb
from .help_kbd import help_kb
from .profile_kbd import profile_kb
from .settings_kbd import settings_kb
from .change_lang_kbd import change_lang_kb, change_lang_process_kb
from .notifications_kbd import notifications_kb
from .id_kbd import id_kb


__all__ = [
    'start_kb', 'connect_kb', 'pin_kb', 'premium_kb',
    'help_kb', 'profile_kb',
    'settings_kb', 'change_lang_kb', 'change_lang_process_kb',
    'notifications_kb',
    'id_kb',
]