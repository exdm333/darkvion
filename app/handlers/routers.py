from .user.payments import payments_router
from .user.start import start_router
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
    start_router,
    get_commands_router(),
    new_messages_router,
    deleted_messages_router,
    edited_messages_router,
    bot_connect_router,
    error_event_router,
    unknown_event_router,
]