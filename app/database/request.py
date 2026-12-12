from sqlalchemy import delete, select, text

from app.database.models import Basket, Category, Item, User, async_session


async def find_user(session, tg_id: int):
    query = select(User).where(User.tg_id == tg_id)
    return await session.scalar(query)


async def get_or_create_user(session, tg_id: int):
    user = await find_user(session, tg_id)
    if user is None:
        user = User(tg_id=tg_id)
        session.add(user)
        await session.flush()  # После записи у пользователя появляется свой id.
    return user


async def set_user(tg_id: int):
    async with async_session.begin() as session:
        await session.execute(text("BEGIN IMMEDIATE"))
        await get_or_create_user(session, tg_id)


async def get_categories():
    async with async_session() as session:
        result = await session.scalars(select(Category).order_by(Category.id))
        return result.all()


async def get_categories_items(category_id: int):
    async with async_session() as session:
        query = select(Item).where(Item.category_id == category_id).order_by(Item.id)
        result = await session.scalars(query)
        return result.all()


async def get_item(item_id: int):
    async with async_session() as session:
        return await session.get(Item, item_id)


async def find_basket_item(session, user_id: int, item_id: int):
    query = (
        select(Basket)
        .where(
            Basket.user_id == user_id,
            Basket.item_id == item_id,
            Basket.quantity > 0,
        )
        .order_by(Basket.id)
        .limit(1)
    )
    return await session.scalar(query)


async def add_basket(tg_id: int, item_id: int):
    async with async_session.begin() as session:
        # Берём очередь на запись до чтения, чтобы два нажатия не потеряли количество.
        await session.execute(text("BEGIN IMMEDIATE"))
        item = await session.get(Item, item_id)
        if item is None:
            return False

        user = await get_or_create_user(session, tg_id)
        basket_item = await find_basket_item(session, user.id, item_id)

        if basket_item is None:
            session.add(Basket(user_id=user.id, item_id=item_id, quantity=1))
        else:
            basket_item.quantity += 1
        return True


async def remove_one_basket(tg_id: int, item_id: int):
    async with async_session.begin() as session:
        await session.execute(text("BEGIN IMMEDIATE"))
        user = await find_user(session, tg_id)
        if user is None:
            return False

        basket_item = await find_basket_item(session, user.id, item_id)
        if basket_item is None:
            return False

        if basket_item.quantity > 1:
            basket_item.quantity -= 1
        else:
            await session.delete(basket_item)
        return True


async def clear_basket(tg_id: int):
    async with async_session.begin() as session:
        await session.execute(text("BEGIN IMMEDIATE"))
        user = await find_user(session, tg_id)
        if user is not None:
            await session.execute(delete(Basket).where(Basket.user_id == user.id))


async def saw_basket(tg_id: int):
    async with async_session() as session:
        query = (
            select(Basket, Item)
            .join(Item, Item.id == Basket.item_id)
            .join(User, User.id == Basket.user_id)
            .where(User.tg_id == tg_id, Basket.quantity > 0)
            .order_by(Item.id)
        )
        rows = await session.execute(query)

        items = {}
        for basket_item, item in rows:
            # В старой базе один товар может встретиться в нескольких строках.
            if item.id not in items:
                items[item.id] = {
                    "item_id": item.id,
                    "name": item.name,
                    "price": item.price,
                    "quantity": 0,
                    "total": 0,
                }

            product = items[item.id]
            product["quantity"] += basket_item.quantity
            product["total"] += item.price * basket_item.quantity

        return list(items.values())
