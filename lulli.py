import os
import re
import logging
import requests
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler

# Enable logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# Bot token from BotFather
BOT_TOKEN = os.environ.get("BOT_TOKEN", "8154137312:AAG4gvjqJH_VKYSybFPlXIuBONCaQYcCKxo")

# Terabox API endpoints (these are examples - may need to be updated)
TERABOX_API_INFO = "https://www.terabox.com/api/shorturlinfo"
TERABOX_API_DOWNLOAD = "https://www.terabox.com/sharing/linktransfer"

class TeraboxBot:
    def __init__(self):
        self.session = requests.Session()
        # Set common headers to mimic a browser
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'en-US,en;q=0.9',
            'Connection': 'keep-alive',
        }
        self.session.headers.update(self.headers)

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Send a message when the command /start is issued."""
        user = update.effective_user
        welcome_message = (
            f"Hello {user.mention_html()}! 👋\n\n"
            "I am a Terabox Video Downloader Bot. 🚀\n\n"
            "Just send me a Terabox link and I'll help you download the video.\n\n"
            "Example Terabox links:\n"
            "• https://www.terabox.com/s/1abc2def3ghi4\n"
            "• https://teraboxapp.com/s/1abc2def3ghi4"
        )
        await update.message.reply_html(welcome_message)

    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Send a message when the command /help is issued."""
        help_text = (
            "🤖 <b>Terabox Video Downloader Bot</b>\n\n"
            "📌 <b>How to use:</b>\n"
            "1. Send me a Terabox share link\n"
            "2. I'll process the link and extract download information\n"
            "3. You can then download the video through the provided links\n\n"
            "⚠️ <b>Note:</b> This bot is for educational purposes only. Please respect copyright laws."
        )
        await update.message.reply_html(help_text)

    def extract_terabox_info(self, url):
        """
        Extract information from a Terabox URL.
        Returns surl and possibly other parameters needed for API calls.
        """
        pattern = r'terabox(?:app)?\.com/s/([a-zA-Z0-9_-]+)'
        match = re.search(pattern, url)
        if match:
            return match.group(1)
        return None

    async def get_download_info(self, surl):
        """
        Get download information from Terabox API.
        This is a simplified version and might need adjustments based on Terabox changes.
        """
        try:
            # First request to get file information
            payload = {
                'shorturl': surl,
                'root': '1'
            }
            
            response = self.session.post(TERABOX_API_INFO, data=payload)
            data = response.json()
            
            if data.get('errno') == 0:
                file_data = data['data']
                file_info = {
                    'filename': file_data.get('server_filename'),
                    'size': file_data.get('size'),
                    'fs_id': file_data.get('fs_id'),
                    'sign': file_data.get('sign'),
                    'timestamp': file_data.get('timestamp'),
                    'shareid': file_data.get('shareid'),
                }
                
                # Second request to get download link
                dl_payload = {
                    'fs_id': file_info['fs_id'],
                    'shareid': file_info['shareid'],
                    'sign': file_info['sign'],
                    'timestamp': file_info['timestamp'],
                }
                
                dl_response = self.session.post(TERABOX_API_DOWNLOAD, data=dl_payload)
                dl_data = dl_response.json()
                
                if dl_data.get('errno') == 0:
                    file_info['dlink'] = dl_data.get('dlink', '')
                    return file_info
                
            return None
        except Exception as e:
            logger.error(f"Error getting download info: {e}")
            return None

    async def handle_terabox_link(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle Terabox links sent by users."""
        message = update.message
        url = message.text
        
        # Check if the message contains a Terabox link
        surl = self.extract_terabox_info(url)
        if not surl:
            await message.reply_text("This doesn't appear to be a valid Terabox link. Please send a valid Terabox sharing URL.")
            return
        
        # Send processing message
        processing_msg = await message.reply_text("⏳ Processing your Terabox link...")
        
        # Get download information
        file_info = await self.get_download_info(surl)
        
        if not file_info or 'dlink' not in file_info:
            await processing_msg.edit_text("❌ Sorry, I couldn't process this link. It might be invalid or the file may not be accessible.")
            return
        
        # Format file size
        size = int(file_info['size'])
        if size > 1024**3:  # GB
            file_size = f"{size / (1024**3):.2f} GB"
        elif size > 1024**2:  # MB
            file_size = f"{size / (1024**2):.2f} MB"
        elif size > 1024:  # KB
            file_size = f"{size / 1024:.2f} KB"
        else:
            file_size = f"{size} bytes"
        
        # Create response message
        response_text = (
            f"📁 <b>File Name:</b> {file_info['filename']}\n"
            f"📊 <b>Size:</b> {file_size}\n\n"
            f"⬇️ <b>Download Link:</b>\n<code>{file_info['dlink']}</code>\n\n"
            "⚠️ <i>Note: Download links may expire after some time.</i>"
        )
        
        # Create inline keyboard with download button
        keyboard = [
            [InlineKeyboardButton("📥 Download Video", url=file_info['dlink'])],
            [InlineKeyboardButton("🔄 Refresh Link", callback_data=f"refresh_{surl}")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # Edit the processing message with the results
        await processing_msg.edit_text(
            response_text, 
            reply_markup=reply_markup,
            parse_mode='HTML'
        )

    async def handle_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle callback queries from inline buttons."""
        query = update.callback_query
        await query.answer()
        
        if query.data.startswith('refresh_'):
            surl = query.data.split('_', 1)[1]
            
            # Update message to show refreshing
            await query.edit_message_text(
                text="🔄 Refreshing download link...",
                reply_markup=None
            )
            
            # Get updated download information
            file_info = await self.get_download_info(surl)
            
            if not file_info or 'dlink' not in file_info:
                await query.edit_message_text("❌ Failed to refresh link. Please try again later.")
                return
            
            # Format file size
            size = int(file_info['size'])
            if size > 1024**3:  # GB
                file_size = f"{size / (1024**3):.2f} GB"
            elif size > 1024**2:  # MB
                file_size = f"{size / (1024**2):.2f} MB"
            elif size > 1024:  # KB
                file_size = f"{size / 1024:.2f} KB"
            else:
                file_size = f"{size} bytes"
            
            # Create updated response message
            response_text = (
                f"📁 <b>File Name:</b> {file_info['filename']}\n"
                f"📊 <b>Size:</b> {file_size}\n\n"
                f"⬇️ <b>Download Link:</b>\n<code>{file_info['dlink']}</code>\n\n"
                "🔄 <i>Link refreshed!</i>"
            )
            
            # Create updated inline keyboard
            keyboard = [
                [InlineKeyboardButton("📥 Download Video", url=file_info['dlink'])],
                [InlineKeyboardButton("🔄 Refresh Link", callback_data=f"refresh_{surl}")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            # Edit message with refreshed information
            await query.edit_message_text(
                text=response_text,
                reply_markup=reply_markup,
                parse_mode='HTML'
            )

    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle all other messages."""
        message = update.message
        await message.reply_text(
            "Please send a Terabox link to get started.\n\n"
            "Example: https://www.terabox.com/s/1abc2def3ghi4\n\n"
            "Use /help for more information."
        )

def main():
    """Start the bot."""
    # Create the Application
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Initialize our bot class
    terabox_bot = TeraboxBot()
    
    # Add handlers
    application.add_handler(CommandHandler("start", terabox_bot.start))
    application.add_handler(CommandHandler("help", terabox_bot.help_command))
    application.add_handler(MessageHandler(filters.Regex(r'terabox(?:app)?\.com/s/'), terabox_bot.handle_terabox_link))
    application.add_handler(CallbackQueryHandler(terabox_bot.handle_callback))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, terabox_bot.handle_message))
    
    # Start the Bot
    print("Bot is running...")
    application.run_polling()

if __name__ == "__main__":
    main()