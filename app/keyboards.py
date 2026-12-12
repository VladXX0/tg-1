from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder


main = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="Каталог"), KeyboardButton(text="Корзина")],
        [KeyboardButton(text="Контакты"), KeyboardButton(text="О нас")],
    ],
    resize_keyboard=True,
    input_field_placeholder="Выберите пункт меню…",
)


def categories(all_categories):
    keyboard = InlineKeyboardBuilder()
    for category in all_categories:
        keyboard.add(InlineKeyboardButton(
            text=category.name[:60],
            callback_data=f"category_{category.id}",
        ))
    return keyboard.adjust(2).as_markup()


def items(all_items):
    keyboard = InlineKeyboardBuilder()
    for item in all_items:
        keyboard.add(InlineKeyboardButton(
            text=item.name[:60],
            callback_data=f"item_{item.id}",
        ))
    keyboard.adjust(2)
    keyboard.row(InlineKeyboardButton(text="К категориям", callback_data="to_main"))
    return keyboard.as_markup()


def product_keyboard(item_id: int, category_id: int):
    keyboard = InlineKeyboardBuilder()
    keyboard.add(InlineKeyboardButton(
        text="Добавить в корзину",
        callback_data=f"basket_add_{item_id}",
    ))
    keyboard.add(InlineKeyboardButton(
        text="К товарам",
        callback_data=f"category_{category_id}",
    ))
    return keyboard.adjust(1).as_markup()


def added_keyboard(category_id: int):
    keyboard = InlineKeyboardBuilder()
    keyboard.add(InlineKeyboardButton(text="Открыть корзину", callback_data="saw_basket"))
    keyboard.add(InlineKeyboardButton(
        text="Продолжить покупки",
        callback_data=f"category_{category_id}",
    ))
    return keyboard.adjust(1).as_markup()


def cart_keyboard(items, page: int, page_count: int):
    keyboard = InlineKeyboardBuilder()
    for item in items:
        name = item["name"][:42]
        item_id = item["item_id"]

        # Например, для товара 7 на первой странице получится basket_remove_7_0.
        keyboard.row(InlineKeyboardButton(
            text=f"−1 · {name}",
            callback_data=f"basket_remove_{item_id}_{page}",
        ))

    navigation = []
    if page > 0:
        navigation.append(InlineKeyboardButton(
            text="‹ Назад", callback_data=f"basket_page_{page - 1}",
        ))
    if page + 1 < page_count:
        navigation.append(InlineKeyboardButton(
            text="Далее ›", callback_data=f"basket_page_{page + 1}",
        ))
    if navigation:
        keyboard.row(*navigation)
    if items:
        keyboard.row(InlineKeyboardButton(
            text="Очистить корзину", callback_data="basket_clear_confirm",
        ))
    keyboard.row(InlineKeyboardButton(text="К каталогу", callback_data="to_main"))
    return keyboard.as_markup()


clear_confirmation = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="Да, очистить", callback_data="basket_clear")],
    [InlineKeyboardButton(text="Вернуться в корзину", callback_data="saw_basket")],
])
