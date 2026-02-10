import logging
import asyncio
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.utils.keyboard import ReplyKeyboardBuilder

# Bot tokeni
API_TOKEN = '8402284125:AAFa8NCd7WJcydOpZZrtQIpObfRmcczkVdM'

# Loglama sazlamalary
logging.basicConfig(level=logging.INFO)

# Bot we Dispatcher obýektlerini döretmek
bot = Bot(token=API_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# Ulanyjy maglumatlaryny saklamak üçin wagtlaýyn baza (Hakyky taslamada Database ulanmaly)
users_db = {}
waiting_room = {"Gyz": [], "Oglan": []}
active_chats = {}

# FSM (State) - Hasaba alyş we Sohbet basgançaklary
class Registration(StatesGroup):
    choosing_gender = State()
    entering_age = State()
    entering_name = State()

class ChatState(StatesGroup):
    in_chat = State()

# --- Klaviaturalar ---
def get_gender_kb():
    builder = ReplyKeyboardBuilder()
    builder.button(text="Oglan 👨")
    builder.button(text="Gyz 👩")
    return builder.as_markup(resize_keyboard=True)

def get_main_menu():
    builder = ReplyKeyboardBuilder()
    builder.button(text="Taze adam tap 🔍")
    builder.button(text="Profilim 👤")
    builder.button(text="Kömek ℹ️")
    builder.adjust(2)
    return builder.as_markup(resize_keyboard=True)

def get_stop_kb():
    builder = ReplyKeyboardBuilder()
    builder.button(text="Söhbedi duruz 🛑")
    return builder.as_markup(resize_keyboard=True)

# --- Bot Başlangyç ---
@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    if user_id in users_db:
        await message.answer("Siz eýýäm hasaba alnan! Başlamak üçin menýudan peýdalanyň.", reply_markup=get_main_menu())
    else:
        await message.answer("Salam! Gizlin tanyşlyk botuna hoş geldiňiz! 👋\nBaşlamazdan ozal öz jynsyňyzy saýlaň:", reply_markup=get_gender_kb())
        await state.set_state(Registration.choosing_gender)

# --- Hasaba Alyş Prosessi ---
@dp.message(Registration.choosing_gender, F.text.in_(["Oglan 👨", "Gyz 👩"]))
async def process_gender(message: types.Message, state: FSMContext):
    gender = "Oglan" if "Oglan" in message.text else "Gyz"
    await state.update_data(gender=gender)
    await message.answer("Ýaşyňyzy ýazyň (Meselem: 22):", reply_markup=types.ReplyKeyboardRemove())
    await state.set_state(Registration.entering_age)

@dp.message(Registration.entering_age)
async def process_age(message: types.Message, state: FSMContext):
    if not message.text.isdigit() or not (15 <= int(message.text) <= 99):
        await message.answer("Haýyş, dogry ýaşyňyzy san bilen ýazyň (15-99 aralygy):")
        return
    await state.update_data(age=message.text)
    await message.answer("Ismiňizi ýazyň (Lakam):")
    await state.set_state(Registration.entering_name)

@dp.message(Registration.entering_name)
async def process_name(message: types.Message, state: FSMContext):
    user_data = await state.get_data()
    user_id = message.from_user.id
    
    users_db[user_id] = {
        "gender": user_data['gender'],
        "age": user_data['age'],
        "name": message.text,
        "id": user_id
    }
    
    await message.answer(f"Gatanyňyz üçin sag boluň, {message.text}! ✅\nSiz üstünlikli hasaba alyndyňyz.", reply_markup=get_main_menu())
    await state.clear()

# --- Esasy Funksiýalar ---
@dp.message(F.text == "Profilim 👤")
async def show_profile(message: types.Message):
    user = users_db.get(message.from_user.id)
    if user:
        text = f"👤 Siziň profiliňiz:\n\nIsmiňiz: {user['name']}\nÝaşyňyz: {user['age']}\nJynsyňyz: {user['gender']}"
        await message.answer(text)
    else:
        await message.answer("Hasaba alyşdan geçiň /start")

@dp.message(F.text == "Kömek ℹ️")
async def help_cmd(message: types.Message):
    await message.answer("Bu bot arkaly siz gizlin we anonim görnüşde täze adamlar bilen tanşyp bilersiňiz.\n\nEger bir mesele ýüze çyksa @admin bilen habarlaşyň.")

# --- Gözleg we Sohbet Mantygy ---
@dp.message(F.text == "Taze adam tap 🔍")
async def start_search(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    user_info = users_db.get(user_id)
    
    if not user_info:
        await message.answer("Ilki bilen /start basyp hasaba alyň.")
        return

    my_gender = user_info['gender']
    target_gender = "Gyz" if my_gender == "Oglan" else "Oglan"
    
    # Eger garşydaş bar bolsa eşleşdir
    if waiting_room[target_gender]:
        partner_id = waiting_room[target_gender].pop(0)
        
        active_chats[user_id] = partner_id
        active_chats[partner_id] = user_id
        
        # Iki tarapa hem habar ber
        await state.set_state(ChatState.in_chat)
        await dp.fsm.get_context(bot, partner_id, partner_id).set_state(ChatState.in_chat)
        
        await message.answer("Garşydaş tapyldy! Söhbede başlap bilersiňiz. 👋", reply_markup=get_stop_kb())
        await bot.send_message(partner_id, "Garşydaş tapyldy! Söhbede başlap bilersiňiz. 👋", reply_markup=get_stop_kb())
    else:
        # Garaşylýan sanawa goş
        if user_id not in waiting_room[my_gender]:
            waiting_room[my_gender].append(user_id)
            await message.answer("Gözlenilýär... Garşydaş tapylanda habar bereris. 🔍", reply_markup=ReplyKeyboardBuilder().button(text="Gözlegi duruz ❌").as_markup(resize_keyboard=True))

@dp.message(F.text == "Gözlegi duruz ❌")
async def stop_search(message: types.Message):
    user_id = message.from_user.id
    for g in ["Oglan", "Gyz"]:
        if user_id in waiting_room[g]:
            waiting_room[g].remove(user_id)
    await message.answer("Gözleg duruzyldy.", reply_markup=get_main_menu())

@dp.message(ChatState.in_chat, F.text == "Söhbedi duruz 🛑")
async def stop_chat(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    partner_id = active_chats.get(user_id)
    
    if partner_id:
        await bot.send_message(partner_id, "Garşydaş söhbedi duruzdy. 👋", reply_markup=get_main_menu())
        await dp.fsm.get_context(bot, partner_id, partner_id).clear()
        del active_chats[partner_id]
        
    await message.answer("Söhbet duruzyldy.", reply_markup=get_main_menu())
    await state.clear()
    if user_id in active_chats:
        del active_chats[user_id]

@dp.message(ChatState.in_chat)
async def handle_chat_message(message: types.Message):
    partner_id = active_chats.get(message.from_user.id)
    if partner_id:
        # Habary garşydaşa ugrat (Text, Photo, Voice goldawy)
        if message.text:
            await bot.send_message(partner_id, message.text)
        elif message.photo:
            await bot.send_photo(partner_id, message.photo[-1].file_id, caption=message.caption)
        elif message.voice:
            await bot.send_voice(partner_id, message.voice.file_id)
        elif message.video:
            await bot.send_video(partner_id, message.video.file_id, caption=message.caption)
    else:
        await message.answer("Söhbet ýapyk. Täze adam tapmak üçin menýuny ulanyň.")

# Boty işletmek
async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.info("Bot durdy!")
