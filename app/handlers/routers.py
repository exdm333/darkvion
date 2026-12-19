from .user.payments import payments_router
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
from .bc_events.commands import get_commands_router
from .bc_events.new_messages import new_messages_router
from .bc_events.deleted_messages import deleted_messages_router
from .bc_events.edited_messages import edited_messages_router
from .bc_events.bot_connect import bot_connect_router

from .error_event import error_event_router
from .unknown_event import unknown_event_router

all_routers: list = [
    payments_router,
    panel_router,
    start_router, connect_router, pin_router, premium_router,
    help_router, profile_router, settings_router, change_language_router,
    notifications_router,
    id_router,
    get_commands_router(),
    new_messages_router,
    deleted_messages_router,
    edited_messages_router,
    bot_connect_router,
    error_event_router,
    unknown_event_router,
]