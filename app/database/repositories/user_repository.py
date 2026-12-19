from sqlalchemy import select, delete, update, exists, func
from sqlalchemy.ext.asyncio import AsyncSession

from datetime import datetime, timezone
from typing import Literal

from ..models import User
from ...core import settings
from ...callbacks import NotificationType


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_user(
        self,
        telegram_id: int,
        first_name: str | None,
        last_name: str | None,
        username: str | None,
        language_code: str
    ) -> None:
        '''
        Создание нового пользователя в базе данных.

        Аргументы:
            telegram_id: Telegram ID пользователя (Пример: 123456789)
            first_name: Имя пользователя (Пример: Павел)
            last_name: Фамилия пользователя (Пример: Дуров)
            username: Username пользователя (Пример: @durov)
            language_code: Код языка пользователя (пример: ru)
        '''
        role = 'owner' if telegram_id == settings.OWNER_ID else 'user'
        self.session.add(
            User(
                telegram_id=telegram_id,
                first_name=first_name,
                last_name=last_name,
                username=username,
                language_code=language_code,
                role=role
            )
        )

    async def delete_user(
        self,
        telegram_id: int
    ) -> None:
        '''
        Удаление пользователя из базы данных.

        Аргументы:
            telegram_id: Telegram ID пользователя (Пример: 123456789)
        '''
        await self.session.execute(
            delete(User).where(User.telegram_id == telegram_id)
        )

    async def exists_user(
        self,
        telegram_id: int
    ) -> bool:
        '''
        Проверка существования пользователя в базе данных.

        Аргументы:
            telegram_id: Telegram ID пользователя (Пример: 123456789)
        '''
        return bool(await self.session.scalar(select(exists().where(User.telegram_id == telegram_id))))

    async def get_user(
        self,
        id: int | None = None,
        telegram_id: int | None = None,
        username: str | None = None
    ) -> User | None:
        '''
        Получение пользователя из базы данных по одному из идентификаторов.

        Аргументы:
            id: Внутренний ID пользователя в базе данных.
            telegram_id: Telegram ID пользователя.
            username: Telegram username пользователя.

        Возвращает:
            Объект пользователя, если пользователь найден, иначе None.

        Исключения:
            ValueError: Если не передан ни один идентификатор
                или передано более одного идентификатора одновременно.
        '''
        if id is None and telegram_id is None and username is None:
            return None
        if sum(x is not None for x in (id, telegram_id, username)) != 1:
            raise ValueError('Provide exactly one identifier')
        query = select(User)
        if id is not None:
            query = query.where(User.id == id)
        elif telegram_id is not None:
            query = query.where(User.telegram_id == telegram_id)
        elif username is not None:
            query = query.where(User.username == username)
        query = query.limit(1)
        return await self.session.scalar(query)

    async def toggle_text_mode(self, telegram_id: int, mode: str, conflicts: set[str]) -> bool:
        # Read under lock so concurrent toggles cannot overwrite one another.
        user = await self.session.scalar(select(User).where(
            User.telegram_id == telegram_id
        ).with_for_update().execution_options(populate_existing=True))
        modes = set(user.text_modes)
        enabled = mode not in modes
        if enabled:
            modes.difference_update(conflicts)
            modes.add(mode)
        else:
            modes.remove(mode)
        user.text_modes = sorted(modes)
        await self.session.commit()
        return enabled

    async def update_user(
        self,
        telegram_id: int,
        **values
    ) -> None:
        '''
        Обновление данных пользователя в базе данных.

        Аргументы:
            telegram_id: Telegram ID пользователя.
            **values: Поля и значения для обновления пользователя.

        Пример:
            await user_repo.update_user(
                telegram_id=123456789,
                language_code='en',
                is_blocked=True
            )
        '''
        await self.session.execute(update(User).where(User.telegram_id == telegram_id).values(**values))

    async def toggle_notification(
        self,
        telegram_id: int,
        notification: NotificationType
    ) -> tuple[bool, bool, str, str | None] | None:
        fields = {
            NotificationType.DELETE: User.notify_on_delete,
            NotificationType.EDIT: User.notify_on_edit
        }
        column = fields[notification]
        query = (
            update(User)
            .where(User.telegram_id == telegram_id)
            .values({column.key: ~column})
            .returning(
                User.notify_on_delete,
                User.notify_on_edit,
                User.language_code,
                User.command_prefix
            )
        )
        result = await self.session.execute(query)
        row = result.one_or_none()
        if row is None:
            return None
        return (
            bool(row.notify_on_delete),
            bool(row.notify_on_edit),
            row.language_code,
            row.command_prefix
        )