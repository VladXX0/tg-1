from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

import app.database.request as rq
import app.keyboards as kb


router = Router()
ITEMS_PER_PAGE = 8


async def edit_message(callback: CallbackQuery, text: str, keyboard=None):
    if not isinstance(callback.message, Message):
        return
    try:
        await callback.message.edit_text(text, reply_markup=keyboard)
    except TelegramBadRequest as error:
        # Telegram может получить два нажатия, которые дают один и тот же экран.
        if "message is not modified" not in error.message:
            raise


async def catalog_view():
    categories = await rq.get_categories()
    if not categories:
        return "Каталог пока пуст.", None
    return "Выберите категорию:", kb.categories(categories)


async def cart_view(tg_id: int, page: int = 0):
    items = await rq.saw_basket(tg_id)
    if not items:
        return "Ваша корзина пуста.", kb.cart_keyboard([], 0, 1)

    page_count = len(items) // ITEMS_PER_PAGE
    if len(items) % ITEMS_PER_PAGE > 0:
        page_count += 1
    if page >= page_count:
        page = page_count - 1
    start = page * ITEMS_PER_PAGE
    visible_items = items[start:start + ITEMS_PER_PAGE]
    lines = ["Ваша корзина", ""]
    for item in visible_items:
        lines.append(
            f"{item['name'][:100]} — {item['quantity']} шт. × {item['price']} ₽ "
            f"= {item['total']} ₽"
        )
    total = 0
    for item in items:
        total += item["total"]
    lines.append("")
    lines.append(f"Итого: {total} ₽")
    if page_count > 1:
        lines.append(f"Страница {page + 1} из {page_count}")
    return "\n".join(lines), kb.cart_keyboard(visible_items, page, page_count)


@router.message(Command("start"))
async def handle_start(message: Message):
    await rq.set_user(message.from_user.id)
    await message.answer("Добро пожаловать в магазин кроссовок!", reply_markup=kb.main)


@router.message(F.text == "Каталог")
async def handle_catalog(message: Message):
    text, keyboard = await catalog_view()
    await message.answer(text, reply_markup=keyboard)


@router.message(F.text == "Корзина")
async def handle_cart(message: Message):
    if message.chat.type != "private":
        await message.answer("Корзина доступна в личном чате с ботом.")
        return

    text, keyboard = await cart_view(message.from_user.id)
    await message.answer(text, reply_markup=keyboard)


@router.message(F.text == "О нас")
async def handle_about(message: Message):
    await message.answer("Это магазин кроссовок. Модели и цены доступны в каталоге.")


@router.message(F.text == "Контакты")
async def handle_contacts(message: Message):
    await message.answer("Контакты магазина пока не указаны.")


def get_number(value):
    # Номер в кнопке должен состоять из цифр и помещаться в базу.
    if value.isascii() and value.isdigit() and len(value) <= 18:
        return int(value)
    return None


# private — так Telegram называет личный чат.
# Если кнопку корзины нажали в группе, просим открыть бота в личке.
@router.callback_query(F.data.startswith("basket_"), F.message.chat.type != "private")
@router.callback_query(F.data == "saw_basket", F.message.chat.type != "private")
async def handle_group_basket(callback: CallbackQuery):
    await callback.answer("Корзина доступна в личном чате с ботом.", show_alert=True)


@router.callback_query(F.data.startswith("category_"))
async def handle_category(callback: CallbackQuery):
    category_id = get_number(callback.data.split("_", 1)[1])
    if category_id is None:
        await callback.answer("Откройте каталог заново.", show_alert=True)
        return

    await callback.answer()
    items = await rq.get_categories_items(category_id)
    if items:
        text = "Выберите товар:"
    else:
        text = "В этой категории пока нет товаров."
    await edit_message(callback, text, kb.items(items))


@router.callback_query(F.data.startswith("item_"))
async def handle_item(callback: CallbackQuery):
    item_id = get_number(callback.data.split("_", 1)[1])
    if item_id is None:
        await callback.answer("Откройте каталог заново.", show_alert=True)
        return

    item = await rq.get_item(item_id)
    if item is None:
        await callback.answer("Товар больше недоступен.", show_alert=True)
        return

    await callback.answer()
    text = f"{item.name}\n\n{item.description}\n\nЦена: {item.price} ₽"
    keyboard = kb.product_keyboard(item.id, item.category_id)
    await edit_message(callback, text, keyboard)


@router.callback_query(F.data.startswith("basket_add_"))
async def handle_basket_add(callback: CallbackQuery):
    item_id = get_number(callback.data.split("_", 2)[2])
    if item_id is None:
        await callback.answer("Откройте корзину заново.", show_alert=True)
        return

    item = await rq.get_item(item_id)
    if item is None:
        await callback.answer("Товар больше недоступен.", show_alert=True)
        return

    added = await rq.add_basket(callback.from_user.id, item_id)
    if not added:
        await callback.answer("Товар больше недоступен.", show_alert=True)
        return

    await callback.answer()
    text = f"В корзину добавлен товар: {item.name}"
    await edit_message(callback, text, kb.added_keyboard(item.category_id))


@router.callback_query(F.data == "saw_basket")
@router.callback_query(F.data.startswith("basket_page_"))
async def handle_basket_view(callback: CallbackQuery):
    page = 0
    if callback.data.startswith("basket_page_"):
        page = get_number(callback.data.split("_", 2)[2])
        if page is None:
            await callback.answer("Откройте корзину заново.", show_alert=True)
            return

    await callback.answer()
    text, keyboard = await cart_view(callback.from_user.id, page)
    await edit_message(callback, text, keyboard)


@router.callback_query(F.data.startswith("basket_remove_"))
async def handle_basket_remove(callback: CallbackQuery):
    # Пример данных кнопки: basket_remove_7_0.
    # После split получаем ["basket", "remove", "7", "0"].
    parts = callback.data.split("_")
    if len(parts) != 4:
        await callback.answer("Откройте корзину заново.", show_alert=True)
        return

    item_id = get_number(parts[2])
    page = get_number(parts[3])
    if item_id is None or page is None:
        await callback.answer("Откройте корзину заново.", show_alert=True)
        return

    user_id = callback.from_user.id
    removed = await rq.remove_one_basket(user_id, item_id)
    if removed:
        await callback.answer("Удалена одна единица.")
    else:
        await callback.answer("Товара уже нет в корзине.")

    text, keyboard = await cart_view(user_id, page)
    await edit_message(callback, text, keyboard)


@router.callback_query(F.data == "basket_clear_confirm")
async def handle_clear_confirmation(callback: CallbackQuery):
    await callback.answer()
    await edit_message(callback, "Удалить все товары из корзины?", kb.clear_confirmation)


@router.callback_query(F.data == "basket_clear")
async def handle_basket_clear(callback: CallbackQuery):
    await rq.clear_basket(callback.from_user.id)
    await callback.answer("Корзина очищена.")
    text, keyboard = await cart_view(callback.from_user.id)
    await edit_message(callback, text, keyboard)


@router.callback_query(F.data == "to_main")
async def handle_to_main(callback: CallbackQuery):
    await callback.answer()
    text, keyboard = await catalog_view()
    await edit_message(callback, text, keyboard)


@router.callback_query(F.data.startswith("basket_"))
async def handle_old_basket_button(callback: CallbackQuery):
    await callback.answer("Откройте корзину заново.", show_alert=True)
