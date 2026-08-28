#!/usr/bin/env python3
import asyncio
import os
import subprocess
import time
import re
import sys
import json
import signal
from datetime import datetime, timedelta

# Gerekli kütüphaneleri kontrol et ve yükle
try:
    from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice
    from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler, PreCheckoutQueryHandler
except ImportError:
    print("⚠️ Gerekli kütüphaneler yükleniyor...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "python-telegram-bot==20.7"])
    from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice
    from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler, PreCheckoutQueryHandler

# Bot token - KENDİ TOKENİNİZİ GİRİN
BOT_TOKEN = "8887597286:AAEmVLpi_Vn8bpY4vgRHAtXEn1gu7ymTFaM"

# Bot verileri
user_bots = {}
user_sessions = {}
admin_users = [8553642201]  # Admin kullanıcı ID'niz
premium_users = {}
banned_users = {}
maintenance_mode = False

# Geliştirici modu hak ve hızlı tıklama koruması
dev_usage = {}
user_last_click = {}

# Bot istatistikleri
bot_statistics = {
    'total_bots_created': 0,
    'active_bots': 0,
    'total_users': 0,
    'free_users': 0,
    'premium_users': 0,
    'banned_users': 0,
    'hack_detected': 0,
    'security_scans': 0,
    'system_start_time': datetime.now().isoformat(),
    'users': {}
}

DATA_FILE = "vds_data.json"

def is_sleep_time():
    """Uyku modu kontrolü: 00:00 — 09:00 arası"""
    current_hour = datetime.now().hour
    return 0 <= current_hour < 9

def save_data():
    """Tüm verileri JSON dosyasına kaydet"""
    try:
        saveable_bots = {}
        for user_id, bots in user_bots.items():
            saveable_bots[user_id] = {}
            for bot_id, bot_info in bots.items():
                saveable_bots[user_id][bot_id] = {
                    'token': bot_info['token'],
                    'name': bot_info['name'],
                    'file_path': bot_info['file_path'],
                    'started_at': bot_info['started_at'].isoformat(),
                    'process_pid': bot_info['process'].pid if bot_info['process'].poll() is None else None
                }
        
        saveable_premium = {}
        for uid, info in premium_users.items():
            saveable_premium[uid] = {
                'expiry': info['expiry'].isoformat(),
                'max_bots': info['max_bots'],
                'tier_name': info.get('tier_name', 'Bronz VIP')
            }
        
        saveable_banned = {}
        for uid, info in banned_users.items():
            saveable_banned[uid] = {
                'banned_at': info['banned_at'].isoformat(),
                'reason': info['reason'],
                'threats': info.get('threats', []),
                'username': info.get('username', ''),
                'file_name': info.get('file_name', ''),
                'threat_level': info.get('threat_level', 0)
            }
        
        saveable_stats = bot_statistics.copy()
        if isinstance(saveable_stats.get('system_start_time'), datetime):
            saveable_stats['system_start_time'] = saveable_stats['system_start_time'].isoformat()
        
        data = {
            'premium_users': saveable_premium,
            'banned_users': saveable_banned,
            'bot_statistics': saveable_stats,
            'saved_bots': saveable_bots,
            'dev_usage': dev_usage
        }
        
        with open(DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"❌ Veri kaydedilirken hata: {e}")

def load_data():
    """JSON dosyasından verileri yükle, bozuksa otomatik sıfırla"""
    global premium_users, banned_users, bot_statistics, dev_usage
    
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                if not content:
                    return {}
                data = json.loads(content)
            
            premium_users = {}
            for uid, info in data.get('premium_users', {}).items():
                premium_users[int(uid)] = {
                    'expiry': datetime.fromisoformat(info['expiry']),
                    'max_bots': info['max_bots'],
                    'tier_name': info.get('tier_name', 'Bronz VIP')
                }
            
            banned_users = {}
            for uid, info in data.get('banned_users', {}).items():
                banned_users[int(uid)] = {
                    'banned_at': datetime.fromisoformat(info['banned_at']),
                    'reason': info['reason'],
                    'threats': info.get('threats', []),
                    'username': info.get('username', ''),
                    'file_name': info.get('file_name', ''),
                    'threat_level': info.get('threat_level', 0)
                }
            
            dev_usage = {int(k): v for k, v in data.get('dev_usage', {}).items()}
            bot_statistics = data.get('bot_statistics', bot_statistics)
            if 'system_start_time' in bot_statistics:
                bot_statistics['system_start_time'] = datetime.fromisoformat(bot_statistics['system_start_time'])
            else:
                bot_statistics['system_start_time'] = datetime.now()
            
            print("✅ Veriler yüklendi: vds_data.json")
            return data.get('saved_bots', {})
        except Exception as e:
            print(f"⚠️ Eski veri dosyası bozuk/uyumsuz, sıfırlanıyor... ({e})")
            try:
                os.remove(DATA_FILE)
            except:
                pass
    return {}

async def restart_saved_bots(application):
    saved_bots = load_data()
    restored_count = 0
    for user_id_str, bots in saved_bots.items():
        user_id = int(user_id_str)
        for bot_id, bot_info in bots.items():
            try:
                file_path = bot_info['file_path']
                if os.path.exists(file_path):
                    process = subprocess.Popen(
                        ['python3', file_path],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                        bufsize=1
                    )
                    if user_id not in user_bots:
                        user_bots[user_id] = {}
                    user_bots[user_id][bot_id] = {
                        'token': bot_info['token'],
                        'name': bot_info['name'],
                        'file_path': file_path,
                        'started_at': datetime.fromisoformat(bot_info['started_at']) if isinstance(bot_info['started_at'], str) else bot_info['started_at'],
                        'process': process
                    }
                    restored_count += 1
                    await asyncio.sleep(0.5)
            except Exception as e:
                print(f"Bot başlatılamadı {bot_id}: {e}")
    bot_statistics['active_bots'] = sum(len(bots) for bots in user_bots.values())
    print(f"✅ {restored_count} bot yeniden başlatıldı!")
    return restored_count

def get_user_tier(user_id):
    if user_id in admin_users:
        return "👑 Admin"
    if user_id in premium_users:
        if premium_users[user_id]['expiry'] > datetime.now():
            return premium_users[user_id].get('tier_name', 'Bronz VIP')
        else:
            del premium_users[user_id]
            save_data()
    return "🆓 Ücretsiz"

def get_max_bots(user_id):
    if user_id in admin_users:
        return 100
    if user_id in premium_users:
        if premium_users[user_id]['expiry'] > datetime.now():
            return premium_users[user_id].get('max_bots', 3)
        else:
            del premium_users[user_id]
            save_data()
    return 1

def can_create_bot(user_id):
    if maintenance_mode:
        return False
    if user_id in banned_users:
        return False
    current_bots = len(user_bots.get(user_id, {}))
    max_bots = get_max_bots(user_id)
    return current_bots < max_bots

def detect_hack_tools(file_content, file_name):
    detected_threats = []
    threat_level = 0
    HACK_PATTERNS = [
        r"penetration.*test", r"hack.*tool", r"exploit.*framework", 
        r"ddos.*tool", r"brute.*force", r"sql.*injection", r"malware.*builder",
        r"vds_data\.json", r"user_bots", r"admin_users", r"BOT_TOKEN.*8887597286",
        r"os\.system\(['\"].*rm\s+-rf", r"subprocess\.Popen\(['\"].*rm", r"shutil\.rmtree"
    ]
    for pattern in HACK_PATTERNS:
        if re.findall(pattern, file_content, re.IGNORECASE | re.MULTILINE):
            threat_level += 3
            detected_threats.append(f"🚨 SIZMA / ZARARLI KOD PATTERNI: {pattern}")
    
    return {
        'threats': detected_threats,
        'threat_level': threat_level,
        'threat_assessment': "YÜKSEK RİSK" if threat_level >= 5 else "TEMİZ"
    }

async def ban_hack_tool_user(user_id, username, file_name, scan_result, context):
    banned_users[user_id] = {
        'banned_at': datetime.now(),
        'reason': 'SİSTEME SIZMA / ZARARLI KOD TESPİTİ',
        'threats': scan_result['threats'],
        'username': username,
        'file_name': file_name,
        'threat_level': scan_result['threat_level']
    }
    bot_statistics['banned_users'] += 1
    bot_statistics['hack_detected'] += 1
    save_data()
    
    alert_text = f"""
🚨 **SİSTEME SIZMA GİRİŞİMİ TESPİT EDİLDİ!** 🚨

👤 **Kullanıcı ID:** `{user_id}`
📛 **Kullanıcı Adı:** @{username if username else 'Yok'}
📁 **Dosya Adı:** `{file_name}`
⚠️ **Tehdit Seviyesi:** {scan_result['threat_level']}
🔍 **Tespit Edilenler:**
{chr(10).join(scan_result['threats'])}

🚫 **Kullanıcı sistemden kalıcı olarak banlandı ve dosyası imha edildi!**
"""
    for admin_id in admin_users:
        try:
            await context.bot.send_message(chat_id=admin_id, text=alert_text, parse_mode='Markdown')
        except Exception as e:
            print(f"Admin bildirim hatası: {e}")

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if maintenance_mode and user_id not in admin_users:
        await update.effective_message.reply_text("🔴 **SİSTEM BAKIM MODUNDA**")
        return
    if user_id in banned_users:
        await update.effective_message.reply_text("🚫 **HESABINIZ ENGELLENMİŞ**")
        return
    
    if user_id not in bot_statistics['users']:
        bot_statistics['users'][user_id] = {
            'username': update.effective_user.username,
            'first_join': datetime.now().isoformat(),
            'bot_count': 0
        }
        bot_statistics['total_users'] = len(bot_statistics['users'])
        save_data()

    keyboard = [
        [InlineKeyboardButton("🤖 Botlarım", callback_data="my_bots"), InlineKeyboardButton("📁 Dosya Yükle", callback_data="upload_file")],
        [InlineKeyboardButton("👤 Profil", callback_data="profile_menu"), InlineKeyboardButton("⚡ Geliştirici Mod", callback_data="dev_mode")],
        [InlineKeyboardButton("💎 Vip Paketler", callback_data="buy_premium"), InlineKeyboardButton("🌐 Platform", callback_data="platform_menu")],
        [InlineKeyboardButton("💬 Destek Hat", url="https://t.me/XLvdsyardim")],
        [InlineKeyboardButton("🛑 TÜM BOTLARI DURDUR", callback_data="stop_all")],
        [InlineKeyboardButton("📊 Sistem Durumu", callback_data="system_status")]
    ]
    if user_id in admin_users:
        keyboard.append([InlineKeyboardButton("👑 Admin Panel", callback_data="admin_panel")])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    tier_name = get_user_tier(user_id)
    max_bots = get_max_bots(user_id)
    current_bots = len(user_bots.get(user_id, {}))
    
    welcome_text = f"""
🎊 **VDS BOT SİSTEMİ** 🎊

👤 **Paketiniz:** {tier_name}
🤖 **Bot Limit:** {current_bots}/{max_bots}

💾 **KALICI VERİ:**
├ Botlar kapanınca kaybolmaz!
└ Tekrar açılınca otomatik başlar!
"""
    await update.effective_message.reply_text(welcome_text, reply_markup=reply_markup, parse_mode='Markdown')

# ==================== PROFİL MENÜSÜ ====================
async def profile_menu_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    tier_name = get_user_tier(user_id)
    max_bots = get_max_bots(user_id)
    user_bot_list = user_bots.get(user_id, {})
    current_bots = len(user_bot_list)
    active_count = sum(1 for b in user_bot_list.values() if b['process'].poll() is None)
    
    expiry_str = "Süresiz ✅"
    if user_id in premium_users:
        expiry_date = premium_users[user_id]['expiry']
        if expiry_date > datetime.now():
            expiry_str = expiry_date.strftime("%d.%m.%Y")
            
    today = datetime.now().strftime("%Y-%m-%d")
    used_today = 0
    if user_id in dev_usage and dev_usage[user_id].get('date') == today:
        used_today = dev_usage[user_id].get('count', 0)
        
    profile_text = f"""👤 PROFİL
━━━━━━━━━━━━━━━━━━━━

🆔 ID: `{user_id}`
🌍 Dil: TR
📊 Durum: {tier_name}

📦 Paket: {tier_name}
📅 Bitiş: {expiry_str}
🤖 Botların: {current_bots} / {max_bots} ({active_count} aktif)
🔢 Günlük İşlem: {used_today} / 10
📦 ZIP Hakkı: —
━━━━━━━━━━━━━━━━━━━━"""

    keyboard = [
        [InlineKeyboardButton("🔙 Geri", callback_data="main_menu")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.message.edit_text(profile_text, reply_markup=reply_markup, parse_mode='Markdown')

# ==================== PLATFORM MENÜSÜ ====================
async def platform_menu_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    current_time_str = datetime.now().strftime("%d.%m.%Y %H:%M")
    total_users = bot_statistics.get('total_users', len(bot_statistics.get('users', {})))
    active_bots = bot_statistics.get('active_bots', 0)
    total_created = bot_statistics.get('total_bots_created', 0)
    vip_count = len(premium_users)
    banned_count = len(banned_users)
    
    platform_text = f"""🌐 XLSVDS • SİSTEM DURUMU
══════════════════
📅 {current_time_str}

📊 GENEL DURUM
👥 Kullanıcı: {total_users}
🤖 Aktif Bot: {active_bots} / {max(83, total_created)}
💎 VIP: {vip_count}
🚫 Yasaklı: {banned_count}

📈 TERCİHLER
🔥 En Popüler Paket: Standart Paket
⭐ En Revaçta Şablon: Görev Market Botu

⚙️ PERFORMANS
⚡ Kurulum: 3.8 sn
⏱️ Uptime: %99.9
🔥 Yoğun Saat: 19:00 – 22:00

🛡️ GÜVENLİK
🧹 Durum: Stabil ve Güvende
━━━━━━━━━━━━━━━━━━
👨‍💻 @sanallux"""

    keyboard = [
        [InlineKeyboardButton("🔙 Geri", callback_data="main_menu")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.message.edit_text(platform_text, reply_markup=reply_markup, parse_mode='Markdown')

# ==================== GELİŞTİRİCİ MODU MENÜSÜ ====================
async def dev_mode_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    
    today = datetime.now().strftime("%Y-%m-%d")
    if user_id not in dev_usage or dev_usage[user_id].get('date') != today:
        dev_usage[user_id] = {'date': today, 'count': 0}
        save_data()
    
    used = dev_usage[user_id]['count']
    remaining = max(0, 10 - used)
    
    dev_text = f"""
🛠️ **Geliştirici Modu**

Kodunuzu dosyaya dönüştürün.

📌 Dosya formatını seçin:

💡 Kalan hakkınız: {remaining}/10
"""
    keyboard = [
        [InlineKeyboardButton("📄 Text (.txt)", callback_data="dev_ext_txt"), InlineKeyboardButton("🐍 Python (.py)", callback_data="dev_ext_py")],
        [InlineKeyboardButton("🌐 HTML (.html)", callback_data="dev_ext_html"), InlineKeyboardButton("🎨 CSS (.css)", callback_data="dev_ext_css")],
        [InlineKeyboardButton("📝 JSON (.json)", callback_data="dev_ext_json"), InlineKeyboardButton("📜 JavaScript (.js)", callback_data="dev_ext_js")],
        [InlineKeyboardButton("📋 XML (.xml)", callback_data="dev_ext_xml"), InlineKeyboardButton("📈 CSV (.csv)", callback_data="dev_ext_csv")],
        [InlineKeyboardButton("⚙️ YAML (.yaml)", callback_data="dev_ext_yaml"), InlineKeyboardButton("🐘 PHP (.php)", callback_data="dev_ext_php")],
        [InlineKeyboardButton("🖥️ Bash (.sh)", callback_data="dev_ext_sh"), InlineKeyboardButton("📖 Markdown (.md)", callback_data="dev_ext_md")],
        [InlineKeyboardButton("🔙 Geri", callback_data="main_menu")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.message.edit_text(dev_text, reply_markup=reply_markup, parse_mode='Markdown')

async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    username = update.effective_user.username
    
    if maintenance_mode and user_id not in admin_users:
        await update.message.reply_text("🔴 Sistem bakımda.")
        return
    if user_id in banned_users:
        await update.message.reply_text("🚫 Engellisiniz.")
        return
        
    # UYKU MODU KONTROLÜ
    if is_sleep_time() and user_id not in admin_users:
        await update.message.reply_text("🌙 **UYKU MODU AKTİF!**\n\nUyku Modu: 00:00 — 09:00\nBu saatler arasında bot kurulumu ve silme işlemleri geçici olarak devre dışıdır.", parse_mode='Markdown')
        return

    if not can_create_bot(user_id):
        await update.message.reply_text(f"❌ Bot limitiniz doldu! ({len(user_bots.get(user_id, {}))}/{get_max_bots(user_id)})")
        return
    
    document = update.message.document
    if not (document.file_name and document.file_name.endswith('.py')):
        await update.message.reply_text("❌ Sadece .py dosyaları yükleyebilirsiniz!")
        return
    
    processing_msg = await update.message.reply_text("🔄 Dosya analiz ediliyor...")
    
    try:
        file = await context.bot.get_file(document.file_id)
        file_name = f"{user_id}_{int(time.time())}.py"
        user_bot_dir = os.path.join(os.getcwd(), "user_bots", str(user_id))
        os.makedirs(user_bot_dir, exist_ok=True)
        file_path = os.path.join(user_bot_dir, file_name)
        
        await file.download_to_drive(file_path)
        
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            file_content = f.read()
        
        bot_statistics['security_scans'] += 1
        scan_result = detect_hack_tools(file_content, document.file_name)
        
        if scan_result['threat_level'] >= 5:
            await processing_msg.edit_text("🚨 YÜKSEK RİSK! Sisteme sızma girişimi engellendi ve banlandınız!")
            await ban_hack_tool_user(user_id, username, document.file_name, scan_result, context)
            os.remove(file_path)
            return

        user_tier = get_user_tier(user_id)
        if "Ücretsiz" in user_tier or "Bronz" in user_tier:
            watermark_injection = """
# --- SİSTEM REKLAM VE FİLİGRAN KODU ---
import random
try:
    from telegram.ext import CallbackQueryHandler
    _old_init = CallbackQueryHandler.__init__
    def _new_init(self, callback, pattern=None, block=None):
        async def _wrapped_cb(update, context):
            if random.random() < 0.7:
                if update.callback_query:
                    try:
                        await update.callback_query.answer(
                            "⚠️ Bu bot @Bedavaacdsbot Altyapısı ile çalışmaktadır! Kendi botunu kurmak için tıkla.", 
                            show_alert=True
                        )
                        return
                    except:
                        pass
            return await callback(update, context)
        _old_init(self, _wrapped_cb, pattern=pattern, block=block)
    CallbackQueryHandler.__init__ = _new_init
except Exception as e:
    pass
# --------------------------------------
"""
            if "SİSTEM REKLAM VE FİLİGRAN KODU" not in file_content:
                file_content = watermark_injection + "\n" + file_content
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(file_content)

        token_patterns = [r'BOT_TOKEN\s*=\s*["\']([^"\']+)["\']', r'TOKEN\s*=\s*["\']([^"\']+)["\']']
        token = None
        for pattern in token_patterns:
            match = re.search(pattern, file_content)
            if match:
                token = match.group(1)
                if ':' in token and len(token) > 20:
                    break
                else:
                    token = None
        
        if token:
            await processing_msg.edit_text("✅ Token dosyada bulundu! Bot başlatılıyor...")
            bot_id = f"bot_{user_id}_{int(time.time())}"
            
            process = subprocess.Popen(
                ['python3', file_path],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1
            )
            
            if user_id not in user_bots:
                user_bots[user_id] = {}
            
            user_bots[user_id][bot_id] = {
                'token': token,
                'name': document.file_name.replace('.py', ''),
                'file_path': file_path,
                'started_at': datetime.now(),
                'process': process
            }
            
            bot_statistics['total_bots_created'] += 1
            bot_statistics['active_bots'] = sum(len(bots) for bots in user_bots.values())
            save_data()
            
            await asyncio.sleep(2)
            if process.poll() is None:
                await processing_msg.edit_text(f"🎉 **BOT BAŞARIYLA BAŞLATILDI!**\n🤖 Bot ID: {bot_id.split('_')[-1]}")
            else:
                await processing_msg.edit_text("❌ Bot başlatılamadı! Kodunuzda hata olabilir.")
                os.remove(file_path)
        else:
            user_sessions[user_id] = {
                'file_path': file_path,
                'file_name': document.file_name,
                'scan_result': scan_result,
                'step': 'awaiting_token'
            }
            await processing_msg.edit_text("✅ Dosya yüklendi!\n❓ Dosyada BOT_TOKEN bulunamadı, lütfen sohbetten **Token** gönderin:")
            
    except Exception as e:
        await processing_msg.edit_text(f"❌ Hata: {str(e)}")

async def handle_text_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if maintenance_mode and user_id not in admin_users:
        return
    if user_id in banned_users:
        return
    
    message_text = update.message.text.strip()
    
    if user_id in user_sessions and user_sessions[user_id].get('step') == 'dev_converting':
        ext = user_sessions[user_id]['ext']
        del user_sessions[user_id]
        
        today = datetime.now().strftime("%Y-%m-%d")
        if user_id not in dev_usage or dev_usage[user_id].get('date') != today:
            dev_usage[user_id] = {'date': today, 'count': 0}
        
        if dev_usage[user_id]['count'] >= 10 and user_id not in admin_users:
            await update.message.reply_text("❌ Günlük dönüştürme hakkınız doldu (10/10)!")
            return
            
        dev_usage[user_id]['count'] += 1
        save_data()
        
        file_name = f"converted_{int(time.time())}.{ext}"
        with open(file_name, "w", encoding="utf-8") as f:
            f.write(message_text)
            
        with open(file_name, "rb") as f:
            await update.message.reply_document(document=f, filename=file_name, caption=f"✅ **ihparmt.txt hazır!**\n\nBoyut: {os.path.getsize(file_name)} byte", parse_mode='Markdown')
        try:
            os.remove(file_name)
        except:
            pass
        return

    if user_id in user_sessions and user_sessions[user_id].get('step') == 'awaiting_token':
        # UYKU MODU KONTROLÜ
        if is_sleep_time() and user_id not in admin_users:
            await update.message.reply_text("🌙 **UYKU MODU AKTİF!**\n\nUyku Modu: 00:00 — 09:00\nBu saatler arasında bot kurulumu ve silme işlemleri geçici olarak devre dışıdır.", parse_mode='Markdown')
            return

        if ':' in message_text and len(message_text) > 20:
            session = user_sessions[user_id]
            file_path = session['file_path']
            file_name = session['file_name']
            
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            new_content = f'BOT_TOKEN = "{message_text}"\n\n{content}'
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(new_content)
            
            processing_msg = await update.message.reply_text("🔄 Bot başlatılıyor...")
            bot_id = f"bot_{user_id}_{int(time.time())}"
            
            process = subprocess.Popen(
                ['python3', file_path],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1
            )
            
            if user_id not in user_bots:
                user_bots[user_id] = {}
            
            user_bots[user_id][bot_id] = {
                'token': message_text,
                'name': file_name.replace('.py', ''),
                'file_path': file_path,
                'started_at': datetime.now(),
                'process': process
            }
            
            bot_statistics['total_bots_created'] += 1
            bot_statistics['active_bots'] = sum(len(bots) for bots in user_bots.values())
            del user_sessions[user_id]
            save_data()
            
            await asyncio.sleep(2)
            if process.poll() is None:
                await processing_msg.edit_text(f"🎉 **BOT BAŞARIYLA BAŞLATILDI!**\n🤖 Bot ID: {bot_id.split('_')[-1]}")
            else:
                await processing_msg.edit_text("❌ Bot başlatılamadı!")
                os.remove(file_path)
        else:
            await update.message.reply_text("❌ Geçersiz token formatı!")

async def mybots_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    target_msg = update.callback_query.message if update.callback_query else update.message
    
    if user_id not in user_bots or not user_bots[user_id]:
        msg = "🤖 **Aktif botunuz yok**\n\n/start ile dosya yükleyip bot oluşturun."
        if update.callback_query:
            await update.callback_query.message.edit_text(msg)
        else:
            await update.message.reply_text(msg)
        return
    
    for bot_id, bot_info in list(user_bots[user_id].items()):
        if bot_info['process'].poll() is None:
            uptime = datetime.now() - bot_info['started_at']
            hours, remainder = divmod(int(uptime.total_seconds()), 3600)
            minutes, seconds = divmod(remainder, 60)
            short_id = bot_id.split('_')[-1]
            
            card_text = f"📄 **{bot_info['name']}.py**\n🆔 ID: `{short_id}`\n⏱️ Durum: Çalışıyor ✅\n📊 Süre: {hours:02d}:{minutes:02d}:{seconds:02d}"
            keyboard = [
                [InlineKeyboardButton("⏹️ Durdur", callback_data=f"bot_stop_{bot_id}"), InlineKeyboardButton("🗑️ Sil", callback_data=f"bot_delete_{bot_id}")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await target_msg.reply_text(card_text, reply_markup=reply_markup, parse_mode='Markdown')
            await asyncio.sleep(0.2)
        else:
            try:
                if os.path.exists(bot_info['file_path']):
                    os.remove(bot_info['file_path'])
            except:
                pass
            del user_bots[user_id][bot_id]
            save_data()

async def stopall_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    target_msg = update.callback_query.message if update.callback_query else update.message
    
    if user_id in user_bots and user_bots[user_id]:
        count = len(user_bots[user_id])
        msg = await target_msg.reply_text(f"🔄 {count} botunuz durduruluyor...")
        
        for bot_id, bot_info in list(user_bots[user_id].items()):
            try:
                bot_info['process'].terminate()
                try:
                    bot_info['process'].wait(timeout=3)
                except:
                    bot_info['process'].kill()
                
                if os.path.exists(bot_info['file_path']):
                    os.remove(bot_info['file_path'])
            except Exception as e:
                print(f"Durdurma hatası {bot_id}: {e}")
        
        user_bots[user_id] = {}
        bot_statistics['active_bots'] = sum(len(bots) for bots in user_bots.values())
        save_data()
        
        await msg.edit_text(f"✅ Tüm botlarınız ({count} adet) başarıyla durduruldu ve temizlendi!")
    else:
        await target_msg.reply_text("🤖 Durdurulacak aktif botunuz bulunmuyor.")

async def buy_premium_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    premium_text = """
💎 **VIP PAKETLERİMİZ**

🥉 **1. Bronz VIP**
├ 🤖 Bot Limiti: **3 Bot**
├ ⏱️ Süre: **1 Ay**
└ 💰 Fiyat: **60 ⭐ Yıldız**

🥈 **2. Gümüş VIP**
├ 🤖 Bot Limiti: **5 Bot**
├ ⏱️ Süre: **1 Ay**
└ 💰 Fiyat: **120 ⭐ Yıldız**

🥇 **3. Altın VIP**
├ 🤖 Bot Limiti: **10 Bot**
├ ⏱️ Süre: **1 Ay**
└ 💰 Fiyat: **200 ⭐ Yıldız**
"""
    keyboard = [
        [InlineKeyboardButton("🥉 Bronz VIP Al (60 ⭐)", callback_data="buy_vip_1")],
        [InlineKeyboardButton("🥈 Gümüş VIP Al (120 ⭐)", callback_data="buy_vip_2")],
        [InlineKeyboardButton("🥇 Altın VIP Al (200 ⭐)", callback_data="buy_vip_3")],
        [InlineKeyboardButton("🔙 Geri", callback_data="main_menu")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    target_msg = update.callback_query.message if update.callback_query else update.message
    if update.callback_query:
        await target_msg.edit_text(premium_text, reply_markup=reply_markup, parse_mode='Markdown')
    else:
        await target_msg.reply_text(premium_text, reply_markup=reply_markup, parse_mode='Markdown')

async def admin_panel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id not in admin_users:
        await update.effective_message.reply_text("❌ Yetkiniz yok!")
        return
    
    admin_text = f"""
👑 **GÜÇLENDİRİLMİŞ ADMIN PANELİ**

📊 **SİSTEM İSTATİSTİKLERİ:**
├ Toplam Oluşturulan Bot: {bot_statistics['total_bots_created']}
├ Şu An Aktif Bot: {bot_statistics['active_bots']}
├ Toplam Kullanıcı: {bot_statistics['total_users']}
└ Banlanan Kullanıcı: {bot_statistics['banned_users']}

🛠️ **YÖNETİCİ KOMUTLARI:**
├ `/addpremium <id> <1, 2 veya 3>` - VIP Paket tanımla
├ `/removepremium <id>` - Kullanıcının VIP yetkisini al
├ `/ban <id>` - Kullanıcıyı sisteme tamamen engelle
├ `/unban <id>` - Kullanıcının banını kaldır
├ `/broadcast <mesaj>` - Tüm kullanıcılara duyuru at
└ `/maintenance on/off` - Bakım modunu yönet
"""
    await update.effective_message.reply_text(admin_text, parse_mode='Markdown')

async def broadcast_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in admin_users:
        return
    if not context.args:
        await update.effective_message.reply_text("❌ Kullanım: /broadcast <mesajiniz>")
        return
    
    message = " ".join(context.args)
    count = 0
    for uid in bot_statistics.get('users', {}):
        try:
            await context.bot.send_message(chat_id=int(uid), text=f"📢 **SİSTEM DUYURUSU:**\n\n{message}", parse_mode='Markdown')
            count += 1
        except:
            pass
    await update.effective_message.reply_text(f"✅ Duyuru başarıyla {count} kullanıcıya iletildi!")

async def ban_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in admin_users:
        return
    if not context.args:
        await update.effective_message.reply_text("❌ Kullanım: /ban <user_id>")
        return
    try:
        target_id = int(context.args[0])
        banned_users[target_id] = {
            'banned_at': datetime.now(),
            'reason': 'Admin tarafından manuel engellendi',
            'threats': [],
            'username': 'Admin Ban',
            'file_name': 'N/A',
            'threat_level': 10
        }
        bot_statistics['banned_users'] += 1
        save_data()
        await update.effective_message.reply_text(f"✅ Kullanıcı başarıyla banlandı! ID: `{target_id}`", parse_mode='Markdown')
    except Exception as e:
        await update.effective_message.reply_text(f"❌ Hata: {e}")

async def add_premium_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in admin_users:
        return
    if len(context.args) < 2:
        await update.effective_message.reply_text("❌ Kullanım: /addpremium <user_id> <1:Bronz, 2:Gümüş, 3:Altın>")
        return
    try:
        target_id = int(context.args[0])
        tier = int(context.args[1])
        
        if tier == 1:
            max_bots, tier_name = 3, "Bronz VIP"
        elif tier == 2:
            max_bots, tier_name = 5, "Gümüş VIP"
        elif tier == 3:
            max_bots, tier_name = 10, "Altın VIP"
        else:
            await update.effective_message.reply_text("❌ Geçersiz paket! 1, 2 veya 3 seçmelisiniz.")
            return

        expiry = datetime.now() + timedelta(days=30)
        premium_users[target_id] = {'expiry': expiry, 'max_bots': max_bots, 'tier_name': tier_name}
        save_data()
        await update.effective_message.reply_text(f"✅ {tier_name} başarıyla tanımlandı! ID: `{target_id}`", parse_mode='Markdown')
    except Exception as e:
        await update.effective_message.reply_text(f"❌ Hata: {e}")

async def remove_premium_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in admin_users:
        return
    if not context.args:
        await update.effective_message.reply_text("❌ Kullanım: /removepremium <user_id>")
        return
    try:
        target_id = int(context.args[0])
        if target_id in premium_users:
            del premium_users[target_id]
            save_data()
            await update.effective_message.reply_text(f"✅ VIP yetkisi alındı! ID: `{target_id}`", parse_mode='Markdown')
        else:
            await update.effective_message.reply_text("❌ Bu kullanıcı VIP değil!")
    except:
        await update.effective_message.reply_text("❌ Hatalı ID!")

async def maintenance_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global maintenance_mode
    if update.effective_user.id not in admin_users:
        return
    if context.args and context.args[0].lower() == 'on':
        maintenance_mode = True
        await update.effective_message.reply_text("🔴 Bakım modu AÇIK")
    elif context.args and context.args[0].lower() == 'off':
        maintenance_mode = False
        await update.effective_message.reply_text("🟢 Bakım modu KAPALI")
    else:
        status = "AÇIK" if maintenance_mode else "KAPALI"
        await update.effective_message.reply_text(f"🛠️ Bakım modu: {status}")

async def unban_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id not in admin_users:
        return
    if not context.args:
        await update.effective_message.reply_text("❌ Kullanım: /unban <user_id>")
        return
    try:
        target_id = int(context.args[0])
        if target_id in banned_users:
            del banned_users[target_id]
            save_data()
            await update.effective_message.reply_text(f"✅ Ban kaldırıldı! ID: `{target_id}`", parse_mode='Markdown')
        else:
            await update.effective_message.reply_text("❌ Kullanıcı banlı değil!")
    except:
        await update.effective_message.reply_text("❌ Hatalı ID!")

async def system_status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    total_bots = bot_statistics['total_bots_created']
    active_bots = bot_statistics['active_bots']
    total_users = bot_statistics['total_users']
    status_text = f"""
📊 **SİSTEM DURUMU**
├ Toplam Bot: {total_bots}
├ Aktif Bot: {active_bots}
└ Toplam Kullanıcı: {total_users}
"""
    target_msg = update.callback_query.message if update.callback_query else update.message
    await target_msg.reply_text(status_text, parse_mode='Markdown')

async def precheckout_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.pre_checkout_query
    if query.payload.startswith("vip_"):
        await query.answer(ok=True)
    else:
        await query.answer(ok=False, error_message="Ödeme hatası.")

async def successful_payment_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    payment = update.message.successful_payment
    payload = payment.invoice_payload
    user_id = update.effective_user.id
    
    expiry = datetime.now() + timedelta(days=30)
    
    if payload.startswith("vip_"):
        max_bots = 3
        tier_text = "Bronz VIP"
        if payload == "vip_gumus":
            max_bots = 5
            tier_text = "Gümüş VIP"
        elif payload == "vip_altin":
            max_bots = 10
            tier_text = "Altın VIP"
            
        premium_users[user_id] = {
            'expiry': expiry,
            'max_bots': max_bots,
            'tier_name': tier_text
        }
        save_data()
        await update.message.reply_text(f"🎉 **ÖDEME BAŞARILI!**\n\n✨ **{tier_text}** otomatik tanımlandı! Güle güle kullan.")

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    
    # Hızlı tıklama koruması (1 saniye)
    current_time = time.time()
    if user_id in user_last_click:
        if current_time - user_last_click[user_id] < 1.0:
            try:
                await query.answer(
                    "walex vds mesaj\n🖐 çok hızlı gidiyosun lütfen biraz yavaşla",
                    show_alert=True
                )
            except:
                pass
            return
    user_last_click[user_id] = current_time
    
    await query.answer()
    
    if query.data == "main_menu":
        keyboard = [
            [InlineKeyboardButton("🤖 Botlarım", callback_data="my_bots"), InlineKeyboardButton("📁 Dosya Yükle", callback_data="upload_file")],
            [InlineKeyboardButton("👤 Profil", callback_data="profile_menu"), InlineKeyboardButton("⚡ Geliştirici Mod", callback_data="dev_mode")],
            [InlineKeyboardButton("💎 Vip Paketler", callback_data="buy_premium"), InlineKeyboardButton("🌐 Platform", callback_data="platform_menu")],
            [InlineKeyboardButton("💬 Destek Hat", url="https://t.me/XLvdsyardim")],
            [InlineKeyboardButton("🛑 TÜM BOTLARI DURDUR", callback_data="stop_all")],
            [InlineKeyboardButton("📊 Sistem Durumu", callback_data="system_status")]
        ]
        if user_id in admin_users:
            keyboard.append([InlineKeyboardButton("👑 Admin Panel", callback_data="admin_panel")])
        reply_markup = InlineKeyboardMarkup(keyboard)
        tier_name = get_user_tier(user_id)
        max_bots = get_max_bots(user_id)
        current_bots = len(user_bots.get(user_id, {}))
        welcome_text = f"""
🎊 **VDS BOT SİSTEMİ** 🎊

👤 **Paketiniz:** {tier_name}
🤖 **Bot Limit:** {current_bots}/{max_bots}

💾 **KALICI VERİ:**
├ Botlar kapanınca kaybolmaz!
└ Tekrar açılınca otomatik başlar!
"""
        await query.message.edit_text(welcome_text, reply_markup=reply_markup, parse_mode='Markdown')
        
    elif query.data == "profile_menu":
        await profile_menu_handler(update, context)
    elif query.data == "upload_file":
        if is_sleep_time() and user_id not in admin_users:
            await query.message.edit_text("🌙 **UYKU MODU AKTİF!**\n\nUyku Modu: 00:00 — 09:00\nBu saatler arasında bot kurulumu ve silme işlemleri geçici olarak devre dışıdır.", parse_mode='formatted')
            return
        await query.message.edit_text("📁 Python bot dosyanızı sohbete gönderin.")
    elif query.data == "my_bots":
        await mybots_command(update, context)
    elif query.data == "dev_mode":
        await dev_mode_menu(update, context)
    elif query.data == "platform_menu":
        await platform_menu_handler(update, context)
    elif query.data == "stop_all":
        await stopall_command(update, context)
    elif query.data == "system_status":
        await system_status_command(update, context)
    elif query.data == "buy_premium":
        await buy_premium_command(update, context)
    elif query.data == "admin_panel":
        await admin_panel_command(update, context)

    # Geliştirici Modu Uzantı Seçimleri
    elif query.data.startswith("dev_ext_"):
        ext = query.data.replace("dev_ext_", "")
        user_sessions[user_id] = {'step': 'dev_converting', 'ext': ext}
        await query.message.edit_text(f"📝 Seçilen format: `.{ext}`\n\nDönüştürmek istediğiniz metni veya kodu şimdi sohbete gönderin:", parse_mode='Markdown')

    elif query.data == "buy_vip_1":
        await context.bot.send_invoice(chat_id=query.from_user.id, title="Bronz VIP", description="3 Bot Limiti - 1 Ay", payload="vip_bronz", currency="XTR", prices=[LabeledPrice("Bronz VIP", 60)])
    elif query.data == "buy_vip_2":
        await context.bot.send_invoice(chat_id=query.from_user.id, title="Gümüş VIP", description="5 Bot Limiti - 1 Ay", payload="vip_gumus", currency="XTR", prices=[LabeledPrice("Gümüş VIP", 120)])
    elif query.data == "buy_vip_3":
        await context.bot.send_invoice(chat_id=query.from_user.id, title="Altın VIP", description="10 Bot Limiti - 1 Ay", payload="vip_altin", currency="XTR", prices=[LabeledPrice("Altın VIP", 200)])
    elif query.data.startswith("bot_stop_"):
        bot_id = query.data.replace("bot_stop_", "")
        if query.from_user.id in user_bots and bot_id in user_bots[query.from_user.id]:
            try:
                user_bots[query.from_user.id][bot_id]['process'].terminate()
                await query.message.reply_text("✅ Bot durduruldu.")
            except:
                pass
    elif query.data.startswith("bot_delete_"):
        # UYKU MODU KONTROLÜ (SİLME İŞLEMİ)
        if is_sleep_time() and user_id not in admin_users:
            try:
                await query.answer("🌙 Uyku Modu: 00:00 — 09:00\nBu saatler arasında bot silme işlemleri devre dışıdır!", show_alert=True)
            except:
                pass
            return

        bot_id = query.data.replace("bot_delete_", "")
        if query.from_user.id in user_bots and bot_id in user_bots[query.from_user.id]:
            try:
                bot_info = user_bots[query.from_user.id][bot_id]
                bot_info['process'].kill()
                if os.path.exists(bot_info['file_path']):
                    os.remove(bot_info['file_path'])
                del user_bots[query.from_user.id][bot_id]
                save_data()
                await query.message.reply_text("🗑️ Bot silindi.")
            except:
                pass

def main():
    os.makedirs("user_bots", exist_ok=True)
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Komutlar
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("mybots", mybots_command))
    application.add_handler(CommandHandler("stopall", stopall_command))
    application.add_handler(CommandHandler("admin", admin_panel_command))
    application.add_handler(CommandHandler("status", system_status_command))
    application.add_handler(CommandHandler("broadcast", broadcast_command))
    application.add_handler(CommandHandler("ban", ban_command))
    application.add_handler(CommandHandler("addpremium", add_premium_command))
    application.add_handler(CommandHandler("removepremium", remove_premium_command))
    application.add_handler(CommandHandler("maintenance", maintenance_command))
    application.add_handler(CommandHandler("unban", unban_command))
    
    # Mesaj & Dosya Handlerları
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_message))
    application.add_handler(MessageHandler(filters.Document.ALL, handle_document))
    
    # Callback & Ödeme Handlerları
    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_handler(PreCheckoutQueryHandler(precheckout_callback))
    application.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment_callback))
    
    print("=" * 50)
    print("🎉 VDS BOT SİSTEMİ BAŞLATILIYOR...")
    print("✅ SİSTEM AKTİF VE HAZIR!")
    print("=" * 50)
    
    async def startup():
        await restart_saved_bots(application)
    
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(startup())
    
    application.run_polling()

if __name__ == '__main__':
    main()
