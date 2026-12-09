import os
import io
import logging
import asyncio

import imageio_ffmpeg
from pydub import AudioSegment
from telegram import Update
from telegram.ext import (
    Application,
    MessageHandler,
    ContextTypes,
    filters,
)

TOKEN = os.environ["BOT_TOKEN"]
CHANNEL_ID = "@DELAVAJF"
DEMO_SECONDS = 30
MARKER = "DELAVAJF_AUTO_DEMO"

AudioSegment.converter = imageio_ffmpeg.get_ffmpeg_exe()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def create_demo(data):
    audio = AudioSegment.from_file(io.BytesIO(data))

    if len(audio) < DEMO_SECONDS * 1000:
        return None

    best_start = 0
    best_rms = -1

    for start in range(
        0,
        len(audio) - DEMO_SECONDS * 1000 + 1,
        2000
    ):
        section = audio[start:start + DEMO_SECONDS * 1000]

        if section.rms > best_rms:
            best_rms = section.rms
            best_start = start

    demo = audio[
        best_start:best_start + DEMO_SECONDS * 1000
    ]

    output = io.BytesIO()
    demo.export(output, format="mp3", bitrate="128k")
    output.seek(0)
    output.name = "DELAVAJF_DEMO.mp3"

    return output


async def process_song(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    post = update.channel_post

    if not post:
        return

    if post.caption and MARKER in post.caption:
        return

    media = post.audio

    if not media and post.document:
        if (
            post.document.mime_type
            and post.document.mime_type.startswith("audio/")
        ):
            media = post.document

    if not media:
        return

    if media.file_size and media.file_size > 20 * 1024 * 1024:
        logger.warning("Audio is too large")
        return

    try:
        telegram_file = await context.bot.get_file(media.file_id)

        audio_data = io.BytesIO()
        await telegram_file.download_to_memory(audio_data)

        demo = await asyncio.to_thread(
            create_demo,
            audio_data.getvalue()
        )

        if demo is None:
            logger.info("Audio is shorter than 30 seconds")
            return

        await context.bot.send_audio(
            chat_id=CHANNEL_ID,
            audio=demo,
            caption=f"🎧 دمو آهنگ\n{MARKER}",
            title="DELAVAJF Demo",
            read_timeout=120,
            write_timeout=120
        )

        logger.info("Demo published successfully")

    except Exception:
        logger.exception("Could not process audio")


def main():
    app = Application.builder().token(TOKEN).build()

    app.add_handler(
        MessageHandler(
            filters.AUDIO | filters.Document.AUDIO,
            process_song
        )
    )

    hostname = os.environ["RENDER_EXTERNAL_HOSTNAME"]
    port = int(os.environ.get("PORT", 10000))

    app.run_webhook(
        listen="0.0.0.0",
        port=port,
        url_path="telegram",
        webhook_url=f"https://{hostname}/telegram",
        allowed_updates=Update.ALL_TYPES
    )


if __name__ == "__main__":
    main()
