import logging
from importlib.util import find_spec

from .user.start import start_router
from .user.connect import connect_router
from .user.pin import pin_router
from .user.premium import premium_router
from .user.help import help_router
from .user.profile import profile_router
from .user.settings import settings_router
from .user.change_language import change_language_router
from .user.notifications import notifications_router
from .user.id import id_router

from .admin.panel import panel_router
from .bc_events.new_messages import new_messages_router
from .bc_events.deleted_messages import deleted_messages_router
from .bc_events.edited_messages import edited_messages_router
from .bc_events.bot_connect import bot_connect_router

from .error_event import error_event_router
from .unknown_event import unknown_event_router



command_routers = []
if find_spec("app.commands") and find_spec("app.filters.is_dot_command"):
    from .bc_events.commands import get_commands_router
    command_routers.append(get_commands_router())
else:
    logging.getLogger(__name__).warning("Business dot commands unavailable")

all_routers: list = [
    panel_router,
    start_router, connect_router, pin_router, premium_router,
    help_router, profile_router, settings_router, change_language_router,
    notifications_router,
    id_router,
    *command_routers,
    new_messages_router,
    deleted_messages_router,
    edited_messages_router,
    bot_connect_router,
    error_event_router,
    unknown_event_router,
]