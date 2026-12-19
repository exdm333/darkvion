from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Setting
from ...utils.bc_cache import set_maintenance_cache


class SettingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_settings(self) -> Setting | None:
        return await self.session.scalar(select(Setting))
    
    async def update_maintenance_mode(self, mode: bool) -> None:
        await self.session.execute(
                update(Setting).values(maintenance_mode=mode)
            )
        await set_maintenance_cache(mode=mode)