import os
import re
import json
import telebot
# from telebot import apihelper
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
from dotenv import load_dotenv
from agent import run_instagram_agent

# Load environment variables
load_dotenv()

# Configure Telebot to route directly through your local v2rayN proxy (Port 10808)
# This prevents ReadTimeout errors and stabilizes the Telegram connection 100%
# apihelper.proxy = {
#     'http': 'http://127.0.0.1:10808',
#     'https': 'http://127.0.0.1:10808'
# }

# Fetch Telegram Token securely
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
bot = telebot.TeleBot(TELEGRAM_BOT_TOKEN)


@bot.message_handler(commands=['start', 'help'])
def send_welcome(message):
    welcome_text = (
        "سلام! 🤖 من ایجنت هوشمند اینستاگرام شما هستم.\n\n"
        "دکمه زیر یا دستور /generate را ارسال کنید تا من جدیدترین اخبار هوش مصنوعی را پیدا کنم، "
        "پست و کپشن اینستاگرام را بنویسم و تصویر گرافیکی آن را با مدل‌های انویدیا طراحی کنم."
    )
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("🚀 شروع تولید پست جدید", callback_data="generate_post"))
    bot.send_message(message.chat.id, welcome_text, reply_markup=markup)


@bot.message_handler(commands=['generate'])
def trigger_generation_command(message):
    start_generation(message.chat.id)


def markdown_to_html(text: str) -> str:
    """
    Format standard markdown to clean Telegram HTML.
    Prevents formatting crash errors by escaping special characters.
    """
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r'^(#{1,6})\s+(.+)$', r'<b>\2</b>', text, flags=re.MULTILINE)
    text = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', text)
    text = re.sub(r'\*(.*?)\*|_(.*?)_', r'<i>\1\2</i>', text)
    text = re.sub(r'`(.*?)`', r'<code>\1</code>', text)
    text = re.sub(r'^(\s*[-*_]\s*){3,}$', r'━━━━━━━━━━━━━━━━━━━━━━━━', text, flags=re.MULTILINE)
    return text


def send_formatted_report(chat_id, report_text):
    """
    Safely split and send the report using Telegram HTML formatting.
    """
    html_report = markdown_to_html(report_text)
    max_length = 4000
    chunks = []
    
    while len(html_report) > 0:
        if len(html_report) <= max_length:
            chunks.append(html_report)
            break
        split_index = html_report.rfind('\n', 0, max_length)
        if split_index == -1:
            split_index = max_length
        chunks.append(html_report[:split_index])
        html_report = html_report[split_index:]

    for chunk in chunks:
        try:
            bot.send_message(chat_id, chunk, parse_mode="HTML", disable_web_page_preview=True)
        except Exception as e:
            print(f"HTML Parsing failed, sending raw text: {e}")
            raw_chunk = re.sub('<[^<]+?>', '', chunk)
            bot.send_message(chat_id, raw_chunk, disable_web_page_preview=True)


def start_generation(chat_id):
    """
    Triggers the agent pipeline, handles status logs and sends final draft.
    """
    status_msg = bot.send_message(chat_id, "📥 درخواست دریافت شد. در حال فعال کردن ایجنت محتوا...")
    
    # Real-time status update to Telegram chat
    def update_status(status_text):
        try:
            bot.edit_message_text(f"⏳ **وضعیت کارکرد ایجنت:**\n\n`{status_text}`", chat_id, status_msg.message_id)
        except Exception:
            pass

    try:
        # Run autonomous content creator agent
        result = run_instagram_agent(status_callback=update_status)
        
        # Save the raw draft locally to bypass Telegram 1024-character caption limits and ensure data integrity
        with open("last_draft.json", "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=4)
        
        # Delete progress status message
        bot.delete_message(chat_id, status_msg.message_id)
        
        # Create control buttons
        markup = InlineKeyboardMarkup()
        markup.row(
            InlineKeyboardButton("✅ تایید و انتشار", callback_data="approve_post"),
            InlineKeyboardButton("🔄 بازسازی مجدد", callback_data="generate_post")
        )
        
        # To bypass Telegram's 1024-character caption limit, we send a short preview as the photo caption
        preview_caption = (
            "📌 **پیش‌نویس پست اینستاگرام شما آماده گردید!**\n\n"
            "گزارش کامل و کپشن نهایی در پیام متنی زیر ارسال شده است. "
            "برای تایید و انتشار زنده روی پیج اینستاگرام خود، دکمه تایید زیر را فشار دهید."
        )
        
        # Send photo with the clean short preview and control buttons
        with open(result["image_path"], 'rb') as photo:
            bot.send_photo(
                chat_id, 
                photo, 
                caption=preview_caption, 
                parse_mode="HTML", 
                reply_markup=markup
            )
            
        # Send the detailed, beautiful full report as a separate text message
        send_formatted_report(chat_id, result["caption"])
            
    except Exception as e:
        bot.send_message(chat_id, f"❌ خطایی رخ داد:\n`{str(e)}`", parse_mode="Markdown")


# Helper to generate a public download URL for a Telegram File ID
def get_telegram_file_url(file_id: str) -> str:
    """
    Gets the public direct download URL of a Telegram file.
    This acts as our free CDN hosting for the generated Instagram image.
    """
    file_info = bot.get_file(file_id)
    file_path = file_info.file_path
    return f"https://api.telegram.org/file/bot{TELEGRAM_BOT_TOKEN}/{file_path}"


# Handle inline button callbacks (Approve & Regenerate)
@bot.callback_query_handler(func=lambda call: True)
def handle_callbacks(call):
    chat_id = call.message.chat.id
    
    if call.data == "generate_post":
        bot.answer_callback_query(call.id, "ایجنت کار خود را برای پست جدید آغاز کرد...")
        start_generation(chat_id)
        
    elif call.data == "approve_post":
        bot.answer_callback_query(call.id, "در حال بارگذاری و انتشار روی اینستاگرام...")
        
        # Edit caption to show processing state
        bot.edit_message_caption(
            chat_id=chat_id,
            message_id=call.message.message_id,
            caption="⏳ **در حال آپلود و انتشار زنده در پیج اینستاگرام شما...**\n\n" + call.message.caption,
            parse_mode="HTML"
        )
        
        try:
            # Load the original raw draft from local file (prevents any data truncation or HTML corruption)
            if not os.path.exists("last_draft.json"):
                raise FileNotFoundError("Could not find last_draft.json on disk.")
                
            with open("last_draft.json", "r", encoding="utf-8") as f:
                draft = json.load(f)
            
            clean_caption = draft["caption"]
            
            # 1. Retrieve the Telegram File ID of the sent image
            file_id = call.message.photo[-1].file_id
            
            # 2. Convert it to a public URL that Meta's servers can download
            public_image_url = get_telegram_file_url(file_id)
            
            # 3. Import and run the actual publishing function from agent.py using the full original caption
            from agent import publish_to_instagram
            success = publish_to_instagram(public_image_url, clean_caption)
            
            # 4. Success! Update Telegram caption to notify the user
            if success:
                bot.edit_message_caption(
                    chat_id=chat_id,
                    message_id=call.message.message_id,
                    caption=f"✅ **پست با موفقیت روی پیج اینستاگرام شما منتشر شد!** 🎉\n\n" + call.message.caption,
                    parse_mode="HTML"
                )
            else:
                raise Exception("Webhook returned a failed status.")
            
        except Exception as e:
            # Handle publishing errors gracefully
            print(f"Error publishing to Instagram: {e}")
            bot.send_message(chat_id, f"❌ خطا در انتشار خودکار اینستاگرام:\n`{str(e)}`", parse_mode="Markdown")


if __name__ == "__main__":
    print("🤖 Instagram Agent Bot is running and polling...")
    bot.infinity_polling()