import requests
import json
import asyncio
import re
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler
from telegram.error import NetworkError

# --- KONFIGURASI ---
TELEGRAM_BOT_TOKEN = '8285257860:AAEGQV13PPrbGzV-zzZ2TLzpvbOxevs9wxo'
RAPIDAPI_KEY = '1dda0d29d3mshc5f2aacec619c44p16f219jsn99a62a516f98' 
# -----------------

async def fetch_media_data(url: str):
    api_url = 'https://auto-download-all-in-one.p.rapidapi.com/v1/social/autolink'
    payload = {"url": url}
    headers = {
        'x-rapidapi-key': RAPIDAPI_KEY,
        'x-rapidapi-host': 'auto-download-all-in-one.p.rapidapi.com',
        'content-type': 'application/json'
    }
    
    try:
        loop = asyncio.get_running_loop()
        response = await loop.run_in_executor(None, lambda: requests.post(api_url, json=payload, headers=headers, timeout=20))
        
        if response.status_code != 200:
            return None
            
        return response.json()
    except:
        return None

def get_quality_score(quality_str):
    if not quality_str:
        return 0
        
    quality_str = quality_str.lower()
    if '1080' in quality_str:
        return 1000
    elif '720' in quality_str:
        return 900
    elif 'hd' in quality_str or 'high' in quality_str:
        return 800
    elif '480' in quality_str:
        return 400
    elif '360' in quality_str:
        return 300
    
    numbers = re.findall(r'\d+', quality_str)
    if numbers:
        return int(numbers[0])
    
    return 0

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text('Hello! Send me a URL from social media (TikTok, Instagram, etc.)')
    
async def handle_url_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message_text = update.message.text
    if not message_text.startswith(('http://', 'https://')):
        await update.message.reply_text('Please send a valid URL.')
        return

    url = message_text
    
    # Hapus pesan URL user
    try:
        await context.bot.delete_message(chat_id=update.effective_chat.id, message_id=update.message.message_id)
    except:
        pass
    
    waiting_message = await update.message.reply_text('⏳ Processing...')
    
    try:
        data = await fetch_media_data(url)
        
        # Hapus pesan tunggu
        try:
            await context.bot.delete_message(chat_id=update.effective_chat.id, message_id=waiting_message.message_id)
        except:
            pass
        
        if not data or 'medias' not in data or not data['medias']:
            await update.message.reply_text('❌ Failed to get content from URL.')
            return
            
        medias = data['medias']
        
        # Cari media terbaik berdasarkan type
        best_video = None
        best_photo = None
        best_audio = None
        
        for media in medias:
            media_type = media.get('type', '')
            media_url = media.get('url')
            
            if not media_url:
                continue
                
            if media_type == 'video':
                quality = media.get('quality', '')
                score = get_quality_score(quality)
                if not best_video or score > get_quality_score(best_video.get('quality', '')):
                    best_video = media
            elif media_type in ['photo', 'image']:
                if not best_photo:
                    best_photo = media
            elif media_type == 'audio':
                if not best_audio:
                    best_audio = media
        
        # Prioritaskan video -> photo -> audio
        selected_media = best_video or best_photo or best_audio or medias[0]
        media_url = selected_media.get('url')
        media_type = selected_media.get('type', '')
        
        if not media_url:
            await update.message.reply_text('❌ No downloadable media found.')
            return
        
        # Buat tombol untuk kualitas alternatif (hanya video)
        buttons = []
        if best_video and media_type == 'video':
            # Cari kualitas alternatif
            alt_videos = []
            for media in medias:
                if (media.get('type') == 'video' and media.get('url') != media_url and 
                    any(q in media.get('quality', '').lower() for q in ['1080', '720', 'hd'])):
                    alt_videos.append(media)
            
            # Batasi maksimal 3 tombol
            if alt_videos:
                row_buttons = []
                for alt_media in alt_videos[:3]:
                    quality = alt_media.get('quality', 'HD')
                    row_buttons.append(InlineKeyboardButton(f"📥 {quality}", url=alt_media.get('url')))
                buttons.append(row_buttons)
        
        # Tambahkan tombol owner
        buttons.append([InlineKeyboardButton("🌟 Owner", url="https://facebook.com/Datxzzfx")])
        
        keyboard = InlineKeyboardMarkup(buttons)
        
        # Kirim media sesuai type
        caption = f"✅ Success!\nQuality: {selected_media.get('quality', 'Best')}"
        
        try:
            if media_type == 'video':
                await update.message.reply_video(
                    video=media_url,
                    caption=caption,
                    reply_markup=keyboard,
                    parse_mode='Markdown'
                )
            elif media_type in ['photo', 'image']:
                await update.message.reply_photo(
                    photo=media_url,
                    caption=caption,
                    reply_markup=keyboard,
                    parse_mode='Markdown'
                )
            elif media_type == 'audio':
                await update.message.reply_audio(
                    audio=media_url,
                    caption=caption,
                    reply_markup=keyboard,
                    parse_mode='Markdown'
                )
            else:
                await update.message.reply_document(
                    document=media_url,
                    caption=caption,
                    reply_markup=keyboard,
                    parse_mode='Markdown'
                )
                
        except Exception as send_error:
            print(f"Send error: {send_error}")
            # Fallback: kirim sebagai text dengan link
            await update.message.reply_text(
                f"✅ Download available!\n\n"
                f"Type: {media_type}\n"
                f"Quality: {selected_media.get('quality', 'Best')}\n"
                f"URL: {media_url}",
                reply_markup=keyboard,
                parse_mode='Markdown'
            )
            
    except Exception as e:
        print(f"Error: {e}")
        try:
            await update.message.reply_text('❌ Failed to process URL. Please try again.')
        except:
            pass

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer("Opening link...")

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    error = context.error
    print(f"Error: {error}")
    
    if isinstance(error, NetworkError):
        return
        
    if update and hasattr(update, 'message') and update.message:
        try:
            await update.message.reply_text('⚠️ Temporary error. Please try again.')
        except:
            pass

def main() -> None:
    try:
        application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
        application.add_handler(CommandHandler("start", start))
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & filters.Regex(r'https?://'), handle_url_message))
        application.add_handler(CallbackQueryHandler(button_handler))
        application.add_error_handler(error_handler)

        print("Bot is running and ready to receive URLs...")
        application.run_polling()
        
    except Exception as e:
        print(f"Main error: {e}")

if __name__ == '__main__':
    main()
