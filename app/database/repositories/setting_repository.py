from sqlalchemy import select, update, text
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Setting


class SettingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_settings(self) -> Setting | None:
        return await self.session.scalar(select(Setting))
    
    async def update_maintenance_mode(self, mode: bool) -> None:
        # Serialize first-time initialization even when the settings table is empty.
        await self.session.execute(text("LOCK TABLE settings IN SHARE ROW EXCLUSIVE MODE"))
        if await self.get_settings() is None:
            self.session.add(Setting(maintenance_mode=mode))
        else:
            await self.session.execute(update(Setting).values(maintenance_mode=mode))
