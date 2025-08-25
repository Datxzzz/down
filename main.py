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
        response = await loop.run_in_executor(None, lambda: requests.post(api_url, json=payload, headers=headers, timeout=15))
        
        if response.status_code != 200:
            print(f"API Error: {response.status_code}")
            return None
            
        return response.json()
    except Exception as e:
        print(f"API Request Error: {e}")
        return None

def get_quality_score(quality_str):
    if not quality_str:
        return 0
        
    quality_str = str(quality_str).lower()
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
            await update.message.reply_text('❌ Failed to get content from URL. Try another URL.')
            return
            
        medias = data['medias']
        print(f"Media found: {len(medias)} items")  # Debug info
        
        # Cari media terbaik
        best_media = None
        best_score = 0
        
        for media in medias:
            media_url = media.get('url')
            if not media_url:
                continue
                
            media_type = media.get('type', '')
            quality = media.get('quality', '')
            
            # Prioritaskan video
            if media_type == 'video':
                score = get_quality_score(quality)
                if score > best_score:
                    best_score = score
                    best_media = media
            elif not best_media:
                best_media = media
        
        if not best_media:
            best_media = medias[0]
            
        media_url = best_media.get('url')
        media_type = best_media.get('type', 'video')  # Default to video
        quality = best_media.get('quality', 'HD')
        
        if not media_url:
            await update.message.reply_text('❌ No valid download URL found.')
            return
        
        print(f"Selected media: {media_type}, Quality: {quality}, URL: {media_url[:50]}...")  # Debug
        
        # Buat tombol untuk kualitas alternatif
        buttons = []
        alt_qualities = []
        
        for media in medias:
            alt_url = media.get('url')
            alt_type = media.get('type')
            alt_quality = media.get('quality', '')
            
            if (alt_url and alt_url != media_url and alt_type == 'video' and
                any(q in str(alt_quality).lower() for q in ['1080', '720', 'hd', 'high'])):
                alt_qualities.append(media)
        
        # Tambahkan tombol kualitas alternatif
        if alt_qualities:
            row_buttons = []
            for alt_media in alt_qualities[:3]:
                alt_quality = alt_media.get('quality', 'HD')
                row_buttons.append(InlineKeyboardButton(f"📥 {alt_quality}", url=alt_media.get('url')))
            buttons.append(row_buttons)
        
        # Tambahkan tombol owner
        buttons.append([InlineKeyboardButton("🌟 Owner", url="https://facebook.com/Datxzzfx")])
        
        keyboard = InlineKeyboardMarkup(buttons)
        
        # Kirim media
        caption = f"✅ Success!\nQuality: {quality}"
        
        try:
            # Coba kirim sebagai video dulu
            if media_type == 'video':
                await update.message.reply_video(
                    video=media_url,
                    caption=caption,
                    reply_markup=keyboard,
                    parse_mode='Markdown',
                    read_timeout=30,
                    write_timeout=30,
                    connect_timeout=30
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
                # Default: coba sebagai video
                await update.message.reply_video(
                    video=media_url,
                    caption=caption,
                    reply_markup=keyboard,
                    parse_mode='Markdown'
                )
                
        except Exception as send_error:
            print(f"Send error: {send_error}")
            # Fallback: kirim sebagai document
            try:
                await update.message.reply_document(
                    document=media_url,
                    caption=f"✅ Download available!\n\nType: {media_type}\nQuality: {quality}",
                    reply_markup=keyboard,
                    parse_mode='Markdown'
                )
            except:
                # Final fallback: kirim link saja
                await update.message.reply_text(
                    f"✅ Download available!\n\n"
                    f"Type: {media_type}\n"
                    f"Quality: {quality}\n"
                    f"URL: {media_url}",
                    reply_markup=keyboard,
                    parse_mode='Markdown'
                )
            
    except Exception as e:
        print(f"Error: {e}")
        try:
            await update.message.reply_text('❌ Failed to process URL. Please try again with a different URL.')
        except:
            pass

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer("Opening link...")

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    error = context.error
    print(f"Error: {error}")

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
