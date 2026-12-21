from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from ..core import settings


engine = create_async_engine(
    url=settings.database_url,
    echo=False,
    hide_parameters=True,
    pool_pre_ping=True,
    pool_size=20,
    max_overflow=10,
    pool_timeout=10,
    pool_recycle=1800,     
)
async_session = async_sessionmaker(
    bind=engine, 
    class_=AsyncSession, 
    expire_on_commit=False
)
