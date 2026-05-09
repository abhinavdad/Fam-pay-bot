import sqlite3
import json
import time
import threading
import urllib.request
import urllib.parse
import random
from datetime import datetime, date
import requests
#import EMOJIS
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton


# ======================= PREMIUM EMOJIS =======================
# ======================= PREMIUM EMOJIS =======================

def ce(name):
    if name in EMOJIS:
        emoji, emoji_id = EMOJIS[name]
        return f'<tg-emoji emoji-id="{emoji_id}">{emoji}</tg-emoji>'
    return "✨"
    
EMOJIS = {
    "success": ("✅", "5316827280863934685"),
    "danger": ("❌", "4958526153955476488"),
    "warning": ("⚠️", "5447644880824181073"),
    "rocket": ("🚀", "5316571734604790521"),
    "money": ("💰", "6089104607328342288"),
    "profile": ("👤", "5316992572680320646"),
    "shop": ("🛒", "5226656353744862682"),
}
# ======================= CONFIG =======================
BOT_TOKEN = "8703655657:AAHl28RrbweKuhaXCJ2jMohKkR0MHmiczkE"
ADMIN_USER_ID = 7505804322
SUCCESS_IMG = "https://t.me/srcleaktechno/30"
API_KEY = "FAM_826e240a59141554b1ccac7c5c86955c14f6da7868fa8735"
UPI_ID = "9209597158@fam"

DB_PATH = "Abhinav_Dad.db"

def get_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            days INTEGER NOT NULL,
            price INTEGER NOT NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS license_keys (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            plan_id INTEGER NOT NULL,
            license_key TEXT NOT NULL UNIQUE,
            used INTEGER DEFAULT 0,
            used_by INTEGER DEFAULT NULL,
            used_at TIMESTAMP NULL DEFAULT NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            username TEXT,
            balance INTEGER DEFAULT 0,
            banned INTEGER DEFAULT 0,
            spin_count INTEGER DEFAULT 0,
            last_spin_date TEXT DEFAULT NULL,
            joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            verified INTEGER DEFAULT 0,
            phone_number TEXT DEFAULT NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            amount INTEGER NOT NULL,
            type TEXT DEFAULT 'purchase',
            details TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pending_payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            order_id TEXT NOT NULL,
            amount INTEGER NOT NULL,
            status TEXT DEFAULT 'pending',
            created_at INTEGER NOT NULL
        )
    """)
    # Add verification columns if missing (for existing databases)
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN verified INTEGER DEFAULT 0")
    except:
        pass
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN phone_number TEXT DEFAULT NULL")
    except:
        pass
    conn.commit()
    cursor.close()
    conn.close()

# ======================= PAYMENT VERIFICATION (INSTANT) =======================
def send_telegram_message(chat_id, text, reply_markup=None):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    data = {"chat_id": chat_id, "text": text}
    if reply_markup:
        data["reply_markup"] = json.dumps(reply_markup)
    try:
        requests.post(url, json=data, timeout=10)
    except:
        pass

def check_payments():
    while True:
        try:
            conn = get_db()
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM pending_payments WHERE status='pending'")
            rows = cursor.fetchall()
            now = time.time()
            for row in rows:
                uid = row[1]
                order_id = row[2]
                amount = row[3]
                created_at = row[5]
                if now - created_at > 600:
                    cursor.execute("UPDATE pending_payments SET status='failed' WHERE id=?", (row[0],))
                    conn.commit()
                    send_telegram_message(uid, "⌛ Payment expired (10 minutes). Please try again.")
                    continue
                verify_url = f"https://fampay.anujbots.xyz/verify.php?order_id={order_id}&api_key={API_KEY}"
                try:
                    req = urllib.request.Request(verify_url, headers={'User-Agent': 'Mozilla/5.0'})
                    with urllib.request.urlopen(req, timeout=15) as response:
                        raw = response.read().decode()
                    res = json.loads(raw)
                    status = str(res.get("status", "")).lower()
                    if status == "success":
                        cursor.execute("SELECT balance FROM users WHERE id=?", (uid,))
                        urow = cursor.fetchone()
                        new_bal = (urow[0] if urow else 0) + amount
                        if not urow:
                            cursor.execute("INSERT INTO users (id, balance) VALUES (?,?)", (uid, amount))
                        else:
                            cursor.execute("UPDATE users SET balance=? WHERE id=?", (new_bal, uid))
                        cursor.execute("INSERT INTO transactions (user_id, amount, type) VALUES (?,?,'add_money')", (uid, amount))
                        cursor.execute("UPDATE pending_payments SET status='success' WHERE id=?", (row[0],))
                        conn.commit()
                        send_telegram_message(uid, f"✅ Payment Successful!\n💰 ₹{amount} added\n💵 New Balance: ₹{new_bal}")
                        send_telegram_message(ADMIN_USER_ID, f"💰 Payment received from user {uid}\nAmount: ₹{amount}")
                    elif status == "failed":
                        cursor.execute("UPDATE pending_payments SET status='failed' WHERE id=?", (row[0],))
                        conn.commit()
                        send_telegram_message(uid, "❌ Payment Failed. Please try again or contact support.")
                except Exception as e:
                    print(f"Verify error: {e}")
            cursor.close()
            conn.close()
        except Exception as e:
            print("Payment thread error:", e)
        time.sleep(2)

# ======================= TELEBOT INIT =======================
bot = telebot.TeleBot(BOT_TOKEN, threaded=True, parse_mode="HTML")
user_states = {}

# ======================= HELPER FUNCTIONS =======================
def is_verified(user_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT verified FROM users WHERE id=?", (user_id,))
    row = cursor.fetchone()
    cursor.close()
    conn.close()
    return row and row[0] == 1

def set_verified(user_id, phone_number):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET verified=1, phone_number=? WHERE id=?", (phone_number, user_id))
    conn.commit()
    cursor.close()
    conn.close()

def is_banned(user_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT banned FROM users WHERE id=?", (user_id,))
    row = cursor.fetchone()
    cursor.close()
    conn.close()
    return row and row[0] == 1

def ban_user(user_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET banned=1 WHERE id=?", (user_id,))
    conn.commit()
    cursor.close()
    conn.close()

def unban_user(user_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET banned=0 WHERE id=?", (user_id,))
    conn.commit()
    cursor.close()
    conn.close()

def can_spin(user_id):
    today = date.today().isoformat()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT spin_count, last_spin_date FROM users WHERE id=?", (user_id,))
    row = cursor.fetchone()
    if not row:
        cursor.close()
        conn.close()
        return True, 15, today
    spin_count = row[0] or 0
    last_date = row[1]
    if last_date != today:
        cursor.execute("UPDATE users SET spin_count=0, last_spin_date=? WHERE id=?", (today, user_id))
        conn.commit()
        cursor.close()
        conn.close()
        return True, 15, today
    remaining = 15 - spin_count
    cursor.close()
    conn.close()
    return remaining > 0, remaining, today

def record_spin(user_id, amount):
    today = date.today().isoformat()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("INSERT OR IGNORE INTO users (id, spin_count, last_spin_date) VALUES (?,0,?)", (user_id, today))
    cursor.execute("UPDATE users SET spin_count = spin_count + 1, last_spin_date = ? WHERE id = ?", (today, user_id))
    cursor.execute("UPDATE users SET balance = balance + ? WHERE id = ?", (amount, user_id))
    cursor.execute("INSERT INTO transactions (user_id, amount, type, details) VALUES (?,?,'spin',?)", (user_id, amount, f"Lucky spin won ₹{amount}"))
    conn.commit()
    cursor.close()
    conn.close()

# ======================= NEW MAIN MENU TEXT =======================
MAIN_MENU_TEXT = f"""╔═══━━━── • ──━━━═══╗

{ce("rocket")} <b>PREMIUM STORE</b>

{ce("shop")} Buy Premium Products
{ce("money")} Instant Payments
{ce("success")} Auto Delivery
{ce("warning")} 24x7 Support

{ce("rocket")} Tap Below To Start Shopping
"""

# ======================= KEYBOARDS =======================
def get_main_menu(user_id):
    if is_banned(user_id):
        markup = InlineKeyboardMarkup(row_width=1)
        markup.add(InlineKeyboardButton("📞 Contact Support", callback_data="support"))
        return markup

def get_main_menu(uid):
    markup = InlineKeyboardMarkup(row_width=2)
    buttons = [    

    [
        InlineKeyboardButton(
            f"{ce('shop')} BUY NOW",
            callback_data="shop_now",
            style="primary"
        ), 
        InlineKeyboardButton(
            f"{ce('money')} ADD FUNDS",
            callback_data="add_balance",
            style="success"
        )
    ],
    [ 
        InlineKeyboardButton(
            f"{ce('profile')} PROFILE",
            callback_data="profile",
            style="secondary"
        ), 
        InlineKeyboardButton(
            f"{ce('danger')} HISTORY",
            callback_data="history",
            style="danger"
        )
    ],
    [ 
        InlineKeyboardButton(
            f"{ce('shop')} SUPPORT",
            callback_data="support",
            style="primary"
        ), 
        InlineKeyboardButton(
            f"{ce('money')} LUCKY SPIN",
            callback_data="lucky_spin",
            style="success"
        
        )
    ],
    [ 
        InlineKeyboardButton(
            f"{ce('profile')} REFERRAL",
            callback_data="referral",
            style="secondary"
        )
    ]
]
    for row in buttons:
        markup.row(*row)

    return markup
    # Create markup with row_width=2 (to allow two buttons per row)
    markup = InlineKeyboardMarkup(row_width=3)
    # Row 1: button 1 alone
    markup.add(buttons[0], buttons[1])
    markup.add(buttons[2], buttons[3])
    markup.add(buttons[4], buttons[5])
    markup.add(buttons[6])
    # Row 2: buttons 2 and 3
  #  markup.add(buttons[1], buttons[2])
    # Row 3: buttons 4 and 5
   # markup.add(buttons[3], buttons[4])
    # Row 4: buttons 6 and 7
   # markup.add(buttons[5], buttons[6])
    # Row 5: button 8 alone
   # markup.add(buttons[7])

    # Admin panel button (if admin) on a new row
    if user_id == ADMIN_USER_ID:
        markup.add(InlineKeyboardButton("🔧 Admin Panel", callback_data="admin_panel"))

    return markup
    
def get_admin_panel():
    markup = InlineKeyboardMarkup(row_width=1)
    buttons = [
        InlineKeyboardButton("➕ Add Product", callback_data="admin_add_product"),
        InlineKeyboardButton("✏️ Edit Product", callback_data="admin_edit_product"),
        InlineKeyboardButton("🗑️ Delete Product", callback_data="admin_del_product"),
        InlineKeyboardButton("📅 Add Plan", callback_data="admin_add_plan"),
        InlineKeyboardButton("🗑️ Delete Plan", callback_data="admin_del_plan"),
        InlineKeyboardButton("🔑 Add Keys", callback_data="admin_add_keys"),
        InlineKeyboardButton("📋 List Keys", callback_data="admin_list_keys"),
        InlineKeyboardButton("❌ Delete Key", callback_data="admin_del_key"),
        InlineKeyboardButton("💰 Add Balance", callback_data="admin_add_balance"),
        InlineKeyboardButton("💰 Remove Balance", callback_data="admin_remove_balance"),
        InlineKeyboardButton("🚫 Ban User", callback_data="admin_ban_user"),
        InlineKeyboardButton("✅ Unban User", callback_data="admin_unban_user"),
        InlineKeyboardButton("📊 Stats", callback_data="admin_stats"),
        InlineKeyboardButton("◀️ Back to Main", callback_data="back_main"),
    ]
    markup.add(*buttons)
    return markup

# ======================= VERIFICATION PROMPT =======================
def send_verification_request(chat_id):
    markup = ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    btn = KeyboardButton("📱 Share My Number", request_contact=True)
    markup.add(btn)
    bot.send_message(
        chat_id,
        "👋 Welcome to STORE FREE FIRE!\n\nTo continue, please share your phone number by tapping the button below.",
        reply_markup=markup
    )

# ======================= BOT HANDLERS =======================
@bot.message_handler(commands=['start'])
def send_welcome(message):
    uid = message.from_user.id
    username = message.from_user.username
    conn = get_db()
    cursor = conn.cursor()
    # Insert user if not exists (verified = 0 by default)
    cursor.execute("INSERT OR IGNORE INTO users (id, username, balance, banned, spin_count, last_spin_date, verified) VALUES (?,?,0,0,0,?,0)", 
                   (uid, username, date.today().isoformat()))
    conn.commit()
    cursor.close()
    conn.close()

    if is_verified(uid):
        # Already verified → show main menu
        bot.send_message(message.chat.id, MAIN_MENU_TEXT, parse_mode="HTML", reply_markup=get_main_menu(uid))
    else:
        # Request phone number
        send_verification_request(message.chat.id)

@bot.message_handler(content_types=['contact'])
def handle_contact(message):
    user_id = message.from_user.id
    contact = message.contact
    if contact and contact.user_id == user_id:
        # Verification successful
        set_verified(user_id, contact.phone_number)
        # Remove reply keyboard
        markup = ReplyKeyboardMarkup(resize_keyboard=True)
        markup.add(KeyboardButton("/start"))
        bot.send_message(message.chat.id, "✅ Verification complete! Welcome to the store.", reply_markup=markup)
        # Show main menu
        bot.send_message(message.chat.id, MAIN_MENU_TEXT, parse_mode="HTML", reply_markup=get_main_menu(user_id))
    else:
        # User tried to share someone else's number or invalid
        bot.send_message(message.chat.id, "⚠️ Please share your own phone number using the button.")
        send_verification_request(message.chat.id)

@bot.message_handler(func=lambda m: True)
def handle_non_contact(message):
    # If user is not verified and sends any non‑contact message, ask again
    if not is_verified(message.from_user.id):
        send_verification_request(message.chat.id)

@bot.callback_query_handler(func=lambda call: True)
def callback_handler(call):
    user_id = call.from_user.id

    # Block unverified users from using any inline feature
    if not is_verified(user_id):
        bot.answer_callback_query(call.id, "🔐 Please verify your phone number first using /start", show_alert=True)
        return

    if is_banned(user_id) and call.data not in ["support", "back_main", "profile"]:
        bot.answer_callback_query(call.id, "⛔ You are banned. Contact support.", show_alert=True)
        return

    chat_id = call.message.chat.id
    msg_id = call.message.message_id
    data = call.data

    # ----- Main Menu -----
    if data == "shop_now":
        show_products(call)
    elif data == "profile":
        show_profile(call, user_id)
    elif data == "add_balance":
        ask_amount(call)
    elif data == "history":
        show_history(call, user_id)
    elif data == "referral":
        bot.edit_message_text("🎁 <b>Referral Program</b>\n\nInvite friends and earn ₹10 each!\nYour link: https://t.me/YourBot?start=ref", chat_id, msg_id, parse_mode="HTML", reply_markup=InlineKeyboardMarkup().add(InlineKeyboardButton("◀️ Back", callback_data="back_main")))
    elif data == "tutorial":
        bot.edit_message_text("🎬 <b>Tutorial</b>\n\n1. /start to see menu\n2. Shop → select product → buy\n3. Add Money via QR\n4. Spin daily to win up to ₹10", chat_id, msg_id, parse_mode="HTML", reply_markup=InlineKeyboardMarkup().add(InlineKeyboardButton("◀️ Back", callback_data="back_main")))
    elif data == "support":
        bot.edit_message_text("📞 <b>Support</b>\n\nContact admin: @YourSupportAdmin", chat_id, msg_id, parse_mode="HTML", reply_markup=InlineKeyboardMarkup().add(InlineKeyboardButton("◀️ Back", callback_data="back_main")))
    elif data == "lucky_spin":
        allowed, remaining, _ = can_spin(user_id)
        if not allowed:
            bot.answer_callback_query(call.id, f"❌ Daily spin limit reached (15 spins). Try tomorrow.", show_alert=True)
            return
        prize = random.randint(1, 10)
        record_spin(user_id, prize)
        remaining_spins = remaining - 1
        bot.edit_message_text(f"🎮 <b>Lucky Spin Result</b>\n\n✨ You won ₹{prize}!\n💰 Balance updated.\n\n🎲 Remaining spins today: {remaining_spins}", chat_id, msg_id, parse_mode="HTML", reply_markup=InlineKeyboardMarkup().add(InlineKeyboardButton("◀️ Back", callback_data="back_main")))
    elif data == "back_main":
        bot.edit_message_text(MAIN_MENU_TEXT, chat_id, msg_id, parse_mode="HTML", reply_markup=get_main_menu(user_id))

    # ----- Shop / Products (direct purchase, no discount) -----
    elif data.startswith("product_"):
        product_id = int(data.split("_")[1])
        show_product_plans(call, product_id)
    elif data.startswith("buy_"):
        parts = data.split("_")
        if len(parts) == 3:
            _, product_id, plan_id = parts
            process_purchase(call, int(product_id), int(plan_id))
    # Services (demo)
    elif data.startswith("svc_"):
        service_name = data.replace("svc_", "").replace("_", " ").title()
        markup = InlineKeyboardMarkup()
        markup.add(
            InlineKeyboardButton("🛒 Buy Now - ₹499", callback_data="demo_buy"),
            InlineKeyboardButton("◀️ Back", callback_data="shop_now")
        )
        bot.edit_message_text(f"🛍️ <b>{service_name}</b>\n\nPrice: ₹499\nDelivery: Instant\n\nClick buy to purchase:", chat_id, msg_id, parse_mode="HTML", reply_markup=markup)
    elif data == "demo_buy":
        bot.edit_message_text("✅ <b>Demo Purchase Successful!</b>\nKey: DEMO-KEY-123", chat_id, msg_id, parse_mode="HTML")

    # ----- Admin Panel -----
    elif data == "admin_panel" and user_id == ADMIN_USER_ID:
        bot.edit_message_text("🔧 <b>Admin Panel</b>", chat_id, msg_id, parse_mode="HTML", reply_markup=get_admin_panel())
    elif data.startswith("admin_"):
        handle_admin_actions(call, data)
    elif data.startswith("editprod_"):
        prod_id = int(data.split("_")[1])
        bot.edit_message_text("📝 Send new product name:", chat_id, msg_id)
        bot.register_next_step_handler(call.message, lambda m: edit_product_name(m, prod_id))
    elif data.startswith("delprod_"):
        prod_id = int(data.split("_")[1])
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM products WHERE id=?", (prod_id,))
        conn.commit()
        cursor.close()
        conn.close()
        bot.edit_message_text("✅ Product deleted.", chat_id, msg_id)
    elif data.startswith("delplan_"):
        plan_id = int(data.split("_")[1])
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM plans WHERE id=?", (plan_id,))
        conn.commit()
        cursor.close()
        conn.close()
        bot.edit_message_text("✅ Plan deleted.", chat_id, msg_id)
    elif data.startswith("addkeys_prod_"):
        prod_id = int(data.split("_")[2])
        user_states[user_id] = {"action": "add_keys_select_plan", "prod_id": prod_id}
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT id, days, price FROM plans WHERE product_id=?", (prod_id,))
        plans = cursor.fetchall()
        cursor.close()
        conn.close()
        if not plans:
            bot.edit_message_text("⚠️ No plans. Add a plan first.", chat_id, msg_id)
            return
        markup = InlineKeyboardMarkup()
        for pl in plans:
            markup.add(InlineKeyboardButton(f"📆 {pl[1]} days - ₹{pl[2]}", callback_data=f"addkeys_plan_{pl[0]}"))
        markup.add(InlineKeyboardButton("◀️ Cancel", callback_data="admin_panel"))
        bot.edit_message_text("🔑 Select plan:", chat_id, msg_id, reply_markup=markup)
    elif data.startswith("addkeys_plan_"):
        plan_id = int(data.split("_")[2])
        user_states[user_id] = {"action": "add_keys_final", "prod_id": user_states.get(user_id, {}).get("prod_id"), "plan_id": plan_id}
        bot.edit_message_text("📝 Send keys (one per line):", chat_id, msg_id)
        bot.register_next_step_handler(call.message, receive_keys)
    else:
        bot.answer_callback_query(call.id, "🔜 Feature coming soon")

# ======================= SHOP FUNCTIONS =======================
def show_products(call):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name FROM products ORDER BY id DESC")
    products = cursor.fetchall()
    cursor.close()
    conn.close()
    if not products:
        bot.edit_message_text("❌ No products.", call.message.chat.id, call.message.message_id)
        return
    markup = InlineKeyboardMarkup(row_width=1)
    for p in products:
        markup.add(InlineKeyboardButton(f"{PREMIUM_DIAMOND} {p[1]}", callback_data=f"product_{p[0]}"))
    markup.add(InlineKeyboardButton("◀️ Back", callback_data="back_main"))
    bot.edit_message_text("🛒 <b>Select Product:</b>", call.message.chat.id, call.message.message_id, parse_mode="HTML", reply_markup=markup)

def show_product_plans(call, product_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, days, price FROM plans WHERE product_id=? ORDER BY days", (product_id,))
    plans = cursor.fetchall()
    cursor.execute("SELECT name FROM products WHERE id=?", (product_id,))
    product = cursor.fetchone()
    cursor.close()
    conn.close()
    if not plans:
        bot.edit_message_text("⚠️ No plans.", call.message.chat.id, call.message.message_id)
        return
    markup = InlineKeyboardMarkup(row_width=1)
    for pl in plans:
        markup.add(InlineKeyboardButton(f"{PREMIUM_LIGHTNING} {pl[1]} Days • ₹{pl[2]}", callback_data=f"buy_{product_id}_{pl[0]}"))
    markup.add(InlineKeyboardButton("◀️ Back", callback_data="shop_now"))
    bot.edit_message_text(f"📦 <b>{product[0]}</b>\n\nSelect duration:", call.message.chat.id, call.message.message_id, parse_mode="HTML", reply_markup=markup)

def process_purchase(call, product_id, plan_id):
    user_id = call.from_user.id
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT balance FROM users WHERE id=?", (user_id,))
    user = cursor.fetchone()
    cursor.execute("SELECT price, days FROM plans WHERE id=?", (plan_id,))
    plan = cursor.fetchone()
    cursor.execute("SELECT name FROM products WHERE id=?", (product_id,))
    product = cursor.fetchone()
    price = plan[0]
    
    if not user or user[0] < price:
        bot.answer_callback_query(call.id, f"❌ Insufficient balance! Need ₹{price}", show_alert=True)
        cursor.close()
        conn.close()
        return
    cursor.execute("SELECT id, license_key FROM license_keys WHERE product_id=? AND plan_id=? AND used=0 LIMIT 1", (product_id, plan_id))
    key = cursor.fetchone()
    if not key:
        bot.answer_callback_query(call.id, "❌ Out of stock!", show_alert=True)
        cursor.close()
        conn.close()
        return
    new_bal = user[0] - price
    cursor.execute("UPDATE users SET balance=? WHERE id=?", (new_bal, user_id))
    cursor.execute("UPDATE license_keys SET used=1, used_by=?, used_at=CURRENT_TIMESTAMP WHERE id=?", (user_id, key[0]))
    cursor.execute("INSERT INTO transactions (user_id, amount, type, details) VALUES (?,?,'purchase',?)",
                   (user_id, price, f"Bought {product[0]} - {plan[1]} days"))
    conn.commit()
    cursor.close()
    conn.close()
    caption = f"✅ <b>Purchase Successful!</b>\n\n📦 {product[0]}\n🔑 <code>{key[1]}</code>\n💰 New Balance: ₹{new_bal}"
    try:
        bot.send_photo(call.message.chat.id, SUCCESS_IMG, caption=caption, parse_mode="HTML")
        bot.delete_message(call.message.chat.id, call.message.message_id)
    except:
        bot.edit_message_text(caption, call.message.chat.id, call.message.message_id, parse_mode="HTML")
    bot.send_message(ADMIN_USER_ID, f"🛒 <b>New order!</b>\nUser: {user_id}\nProduct: {product[0]}\nAmount: ₹{price}", parse_mode="HTML")

# ======================= PROFILE & HISTORY =======================
def show_profile(call, user_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT username, balance, joined_at, banned, spin_count, last_spin_date FROM users WHERE id=?", (user_id,))
    user = cursor.fetchone()
    cursor.close()
    conn.close()
    if user:
        status = "🚫 Banned" if user[3] else "✅ Active"
        today = date.today().isoformat()
        spins_today = user[4] if user[5] == today else 0
        text = f"👤 <b>Profile</b>\n\n👑 Premium ID: <code>{user_id}</code>\n👤 @{user[0] or 'N/A'}\n💰 Balance: ₹{user[1]}\n📅 Joined: {user[2][:10]}\n⚡ {status}\n🎲 Spins today: {spins_today}/15"
    else:
        text = "Profile not found."
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, parse_mode="HTML", reply_markup=InlineKeyboardMarkup().add(InlineKeyboardButton("◀️ Back", callback_data="back_main")))

def show_history(call, user_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT lk.license_key, p.name, lk.used_at 
        FROM license_keys lk 
        JOIN products p ON lk.product_id=p.id 
        WHERE lk.used_by=? ORDER BY lk.used_at DESC LIMIT 20
    """, (user_id,))
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    if not rows:
        text = "📜 No purchase history."
    else:
        text = "📜 <b>Order History</b>\n\n"
        for r in rows:
            text += f"📦 {r[1]}\n🔑 <code>{r[0]}</code>\n📅 {r[2][:10]}\n\n"
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, parse_mode="HTML", reply_markup=InlineKeyboardMarkup().add(InlineKeyboardButton("◀️ Back", callback_data="back_main")))

# ======================= ADD MONEY =======================
def ask_amount(call):
    msg = bot.edit_message_text("💰 <b>Enter amount (₹):</b>", call.message.chat.id, call.message.message_id, parse_mode="HTML")
    bot.register_next_step_handler(msg, receive_amount)

def receive_amount(message):
    user_id = message.from_user.id
    try:
        amount = int(message.text.strip())
        if amount < 10:
            bot.reply_to(message, "❌ Minimum ₹10")
            return
        qr_api = f"https://fampay.anujbots.xyz/qr.php?upi={UPI_ID}&amount={amount}"
        req = urllib.request.Request(qr_api, headers={'User-Agent': 'Mozilla/5.0'})
        raw = urllib.request.urlopen(req, timeout=20).read().decode()
        res = json.loads(raw)
        order_id = res.get("order_id") or res.get("data", {}).get("order_id")
        qr_url = res.get("qr_url") or res.get("data", {}).get("qr_url") or res.get("qr")
        if not order_id or not qr_url:
            bot.reply_to(message, "❌ QR failed. Try again.")
            return
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO pending_payments (user_id, order_id, amount, status, created_at) VALUES (?,?,?,'pending',?)",
                       (user_id, order_id, amount, int(time.time())))
        conn.commit()
        cursor.close()
        conn.close()
        bot.send_photo(message.chat.id, qr_url, caption=f"💳 <b>Pay ₹{amount}</b>\n\nOrder ID: <code>{order_id}</code>\n⏳ Waiting...\nAuto-detection within 10 min.", parse_mode="HTML")
    except:
        bot.reply_to(message, "❌ Invalid amount.")

# ======================= ADMIN FUNCTIONS =======================
def handle_admin_actions(call, data):
    chat_id = call.message.chat.id
    msg_id = call.message.message_id
    if data == "admin_add_product":
        bot.edit_message_text("📝 Send product name:", chat_id, msg_id)
        bot.register_next_step_handler(call.message, add_product)
    elif data == "admin_edit_product":
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT id, name FROM products")
        prods = cursor.fetchall()
        cursor.close()
        conn.close()
        if not prods:
            bot.edit_message_text("No products.", chat_id, msg_id)
            return
        markup = InlineKeyboardMarkup()
        for p in prods:
            markup.add(InlineKeyboardButton(f"✏️ {p[1]}", callback_data=f"editprod_{p[0]}"))
        markup.add(InlineKeyboardButton("◀️ Cancel", callback_data="admin_panel"))
        bot.edit_message_text("Edit product:", chat_id, msg_id, reply_markup=markup)
    elif data == "admin_del_product":
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT id, name FROM products")
        prods = cursor.fetchall()
        cursor.close()
        conn.close()
        if not prods:
            bot.edit_message_text("No products.", chat_id, msg_id)
            return
        markup = InlineKeyboardMarkup()
        for p in prods:
            markup.add(InlineKeyboardButton(f"🗑️ {p[1]}", callback_data=f"delprod_{p[0]}"))
        markup.add(InlineKeyboardButton("◀️ Cancel", callback_data="admin_panel"))
        bot.edit_message_text("Delete product:", chat_id, msg_id, reply_markup=markup)
    elif data == "admin_add_plan":
        bot.edit_message_text("📅 Send: <code>product_id days price</code>\nExample: <code>1 30 499</code>", chat_id, msg_id, parse_mode="HTML")
        bot.register_next_step_handler(call.message, add_plan)
    elif data == "admin_del_plan":
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT p.name, pl.id, pl.days, pl.price FROM plans pl JOIN products p ON pl.product_id=p.id")
        plans = cursor.fetchall()
        cursor.close()
        conn.close()
        if not plans:
            bot.edit_message_text("No plans.", chat_id, msg_id)
            return
        markup = InlineKeyboardMarkup()
        for pl in plans:
            markup.add(InlineKeyboardButton(f"🗑️ {pl[0]} - {pl[2]}d ₹{pl[3]}", callback_data=f"delplan_{pl[1]}"))
        markup.add(InlineKeyboardButton("◀️ Cancel", callback_data="admin_panel"))
        bot.edit_message_text("Delete plan:", chat_id, msg_id, reply_markup=markup)
    elif data == "admin_add_keys":
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT id, name FROM products")
        prods = cursor.fetchall()
        cursor.close()
        conn.close()
        if not prods:
            bot.edit_message_text("No products.", chat_id, msg_id)
            return
        markup = InlineKeyboardMarkup()
        for p in prods:
            markup.add(InlineKeyboardButton(f"🔑 {p[1]}", callback_data=f"addkeys_prod_{p[0]}"))
        markup.add(InlineKeyboardButton("◀️ Cancel", callback_data="admin_panel"))
        bot.edit_message_text("Select product:", chat_id, msg_id, reply_markup=markup)
    elif data == "admin_list_keys":
        list_all_keys(call)
    elif data == "admin_del_key":
        bot.edit_message_text("🔑 Send key to delete:", chat_id, msg_id)
        bot.register_next_step_handler(call.message, delete_key)
    elif data == "admin_add_balance":
        bot.edit_message_text("💰 Send: <code>user_id amount</code>", chat_id, msg_id, parse_mode="HTML")
        bot.register_next_step_handler(call.message, add_balance_admin)
    elif data == "admin_remove_balance":
        bot.edit_message_text("💰 Send: <code>user_id amount</code>", chat_id, msg_id, parse_mode="HTML")
        bot.register_next_step_handler(call.message, remove_balance_admin)
    elif data == "admin_ban_user":
        bot.edit_message_text("🚫 Send user ID to ban:", chat_id, msg_id)
        bot.register_next_step_handler(call.message, ban_user_cmd)
    elif data == "admin_unban_user":
        bot.edit_message_text("✅ Send user ID to unban:", chat_id, msg_id)
        bot.register_next_step_handler(call.message, unban_user_cmd)
    elif data == "admin_stats":
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM users")
        users = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM license_keys")
        keys = cursor.fetchone()[0]
        cursor.execute("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE type='purchase'")
        sales = cursor.fetchone()[0] or 0
        cursor.execute("SELECT COUNT(*) FROM users WHERE banned=1")
        banned = cursor.fetchone()[0]
        cursor.close()
        conn.close()
        bot.edit_message_text(f"📊 <b>Stats</b>\n\n👥 Users: {users}\n🔑 Keys: {keys}\n💰 Sales: ₹{sales}\n🚫 Banned: {banned}", chat_id, msg_id, parse_mode="HTML")

def add_product(message):
    name = message.text.strip()
    if name:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO products (name) VALUES (?)", (name,))
        conn.commit()
        cursor.close()
        conn.close()
        bot.reply_to(message, f"✅ Product '{name}' added.")
    else:
        bot.reply_to(message, "❌ Invalid name.")

def edit_product_name(message, prod_id):
    name = message.text.strip()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE products SET name=? WHERE id=?", (name, prod_id))
    conn.commit()
    cursor.close()
    conn.close()
    bot.reply_to(message, f"✅ Product updated to '{name}'.")

def add_plan(message):
    parts = message.text.strip().split()
    if len(parts) != 3:
        bot.reply_to(message, "Format: product_id days price")
        return
    pid, days, price = parts
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO plans (product_id, days, price) VALUES (?,?,?)", (pid, days, price))
    conn.commit()
    cursor.close()
    conn.close()
    bot.reply_to(message, f"✅ Plan added: product {pid}, {days} days, ₹{price}")

def add_balance_admin(message):
    parts = message.text.strip().split()
    if len(parts) != 2:
        bot.reply_to(message, "Format: user_id amount")
        return
    uid, amt = parts
    amt = int(amt)
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET balance = balance + ? WHERE id = ?", (amt, uid))
    if cursor.rowcount == 0:
        cursor.execute("INSERT INTO users (id, balance) VALUES (?,?)", (uid, amt))
    conn.commit()
    cursor.close()
    conn.close()
    bot.reply_to(message, f"✅ Added ₹{amt} to {uid}")
    try:
        bot.send_message(int(uid), f"🎉 Admin added ₹{amt} to your balance!")
    except:
        pass

def remove_balance_admin(message):
    parts = message.text.strip().split()
    if len(parts) != 2:
        bot.reply_to(message, "Format: user_id amount")
        return
    uid, amt = parts
    amt = int(amt)
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET balance = balance - ? WHERE id = ? AND balance >= ?", (amt, uid, amt))
    if cursor.rowcount == 0:
        bot.reply_to(message, "❌ User not found or insufficient balance.")
    else:
        conn.commit()
        bot.reply_to(message, f"✅ Removed ₹{amt} from {uid}")
        try:
            bot.send_message(int(uid), f"⚠️ Admin removed ₹{amt} from your balance.")
        except:
            pass
    cursor.close()
    conn.close()

def ban_user_cmd(message):
    try:
        uid = int(message.text.strip())
        ban_user(uid)
        bot.reply_to(message, f"✅ User {uid} banned.")
        try:
            bot.send_message(uid, "⛔ You have been banned. Contact support.")
        except:
            pass
    except:
        bot.reply_to(message, "❌ Invalid ID.")

def unban_user_cmd(message):
    try:
        uid = int(message.text.strip())
        unban_user(uid)
        bot.reply_to(message, f"✅ User {uid} unbanned.")
        try:
            bot.send_message(uid, "✅ You have been unbanned. Use /start again.")
        except:
            pass
    except:
        bot.reply_to(message, "❌ Invalid ID.")

def receive_keys(message):
    user_id = message.from_user.id
    state = user_states.get(user_id, {})
    if state.get("action") != "add_keys_final":
        bot.reply_to(message, "Session expired. Start over.")
        return
    prod_id = state.get("prod_id")
    plan_id = state.get("plan_id")
    if not prod_id or not plan_id:
        bot.reply_to(message, "Error: missing data.")
        return
    keys = [k.strip() for k in message.text.split('\n') if k.strip()]
    if not keys:
        bot.reply_to(message, "No keys provided.")
        return
    conn = get_db()
    cursor = conn.cursor()
    inserted = 0
    for k in keys:
        try:
            cursor.execute("INSERT INTO license_keys (product_id, plan_id, license_key) VALUES (?,?,?)", (prod_id, plan_id, k))
            inserted += 1
        except sqlite3.IntegrityError:
            bot.send_message(message.chat.id, f"Duplicate: {k}")
    conn.commit()
    cursor.close()
    conn.close()
    bot.reply_to(message, f"✅ {inserted} keys added.")
    user_states.pop(user_id, None)

def delete_key(message):
    key_str = message.text.strip()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM license_keys WHERE license_key = ?", (key_str,))
    if cursor.rowcount:
        conn.commit()
        bot.reply_to(message, "✅ Key deleted.")
    else:
        bot.reply_to(message, "❌ Key not found.")
    cursor.close()
    conn.close()

def list_all_keys(call):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT lk.license_key, p.name, pl.days, lk.used, lk.used_by
        FROM license_keys lk
        JOIN products p ON lk.product_id=p.id
        JOIN plans pl ON lk.plan_id=pl.id
        ORDER BY lk.id DESC LIMIT 30
    """)
    keys = cursor.fetchall()
    cursor.close()
    conn.close()
    if not keys:
        bot.edit_message_text("No keys found.", call.message.chat.id, call.message.message_id)
        return
    text = "🔑 <b>Keys</b>\n\n"
    for k in keys:
        status = "✅ Active" if not k[3] else "❌ Used"
        text += f"📦 {k[1]} ({k[2]}d)\n🔑 <code>{k[0]}</code>\nStatus: {status}\n"
        if k[3]:
            text += f"👤 Used by: {k[4]}\n"
        text += "\n"
    bot.edit_message_text(text, call.message.chat.id, call.message.message_id, parse_mode="HTML")
@bot.message_handler(commands=['broadcast'])
def broadcast(message):
    if message.from_user.id != ADMIN_USER_ID:
        return

    if not message.reply_to_message:
        return bot.reply_to(message, "❌ Reply to message")

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM users")
    users = cursor.fetchall()
    conn.close()

    sent = 0

    for u in users:
        try:
            bot.copy_message(u[0], message.chat.id, message.reply_to_message.message_id)
            sent += 1
        except:
            pass

    bot.reply_to(message, f"✅ Sent to {sent} users")

# ======================= MAIN =======================
if __name__ == "__main__":
    init_db()
    threading.Thread(target=check_payments, daemon=True).start()
    print("🚀 Bot is running with phone verification + all features...")
    while True:
        try:
         bot.infinity_polling(
    skip_pending=True,
    none_stop=True,
    interval=2,
    timeout=20,
    long_polling_timeout=20
)
        except Exception as e:
            print(f"Polling error: {e}")
            time.sleep(5)