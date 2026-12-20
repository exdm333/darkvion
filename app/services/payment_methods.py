"""Public checkout options. Provider credentials stay in the environment."""
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from ..database.models.payment import methods
from ..premium import PLANS

PROVIDERS = {"stars": "Telegram Stars", "usdt": "CryptoBot"}


def defaults(provider):
    result = {
        "enabled": True, "name": PROVIDERS[provider], "description": "",
        "prices": {plan: values[provider] for plan, values in PLANS.items()},
    }
    if provider == "stars":
        result["rub"] = {plan: values["rub"] for plan, values in PLANS.items()}
    return result


def validate(provider, data):
    if not isinstance(data, dict) or data.keys() != defaults(provider).keys():
        raise ValueError
    if type(data["enabled"]) is not bool:
        raise ValueError
    for field, limit in (("name", 40), ("description", 180)):
        value = data[field]
        if not isinstance(value, str) or len(value) > limit or not value.isprintable():
            raise ValueError
        data[field] = value.strip()
    if not data["name"]:
        raise ValueError
    for field in (["prices", "rub"] if provider == "stars" else ["prices"]):
        prices = data[field]
        if not isinstance(prices, dict) or prices.keys() != PLANS.keys():
            raise ValueError
        maximum = 10000 if field == "prices" and provider == "stars" else 1000000
        if any(type(n) is not int or not 1 <= n <= maximum for n in prices.values()):
            raise ValueError
    return data


async def get_method(session, provider):
    options = await session.scalar(select(methods.c.options).where(methods.c.provider == provider))
    return options if options is not None else defaults(provider)


async def save_method(session, provider, data):
    stmt = insert(methods).values(provider=provider, options=validate(provider, data))
    await session.execute(stmt.on_conflict_do_update(
        index_elements=[methods.c.provider], set_={"options": stmt.excluded.options}
    ))
