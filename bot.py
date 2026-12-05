import os
import time
import discord
from discord import app_commands
from discord.ext import commands
from google import genai

# 讀取環境變數
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# 初始化 Gemini AI
ai_client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None

# 開啟所有必要權限 (Intents)
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

# 防炸紀錄：記錄每位使用者最近發訊息的時間戳記
user_messages = {}
SPAM_LIMIT = 5       # 幾秒內發超過幾則算洗版
SPAM_SECONDS = 4.0   # 時間窗口（秒）


@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"✅ 機器人已上線：{bot.user} (ID: {bot.user.id})")


# 1. 防炸與防洗版監聽
@bot.event
async def on_message(message: discord.Message):
    if message.author.bot or not message.guild:
        return

    # 跳過管理員
    if message.author.guild_permissions.administrator:
        await bot.process_commands(message)
        return

    now = time.time()
    uid = message.author.id
    history = user_messages.get(uid, [])
    # 只保留最近幾秒內的紀錄
    history = [t for t in history if now - t <= SPAM_SECONDS]
    history.append(now)
    user_messages[uid] = history

    # 觸發洗版防炸保護
    if len(history) >= SPAM_LIMIT:
        try:
            await message.delete()
            await message.channel.send(
                f"🛡️ **防炸警報**：{message.author.mention} 發送訊息過快，已自動攔截！",
                delete_after=5,
            )
        except discord.Forbidden:
            pass
        return

    # 攔截惡意伺服器邀請連結（非管理員貼 discord.gg）
    if "discord.gg/" in message.content.lower() or "discord.com/invite/" in message.content.lower():
        try:
            await message.delete()
            await message.channel.send(
                f"🛡️ **防炸攔截**：{message.author.mention} 禁止未經允許張貼其他伺服器邀請連結！",
                delete_after=5,
            )
        except discord.Forbidden:
            pass
        return

    await bot.process_commands(message)


# 2. 繁體中文 AI 聊天斜線指令 (/chat)
@bot.tree.command(name="chat", description="與福瑞一防炸 AI 聊天 (繁體中文)")
@app_commands.describe(訊息="你想對 AI 說的話")
async def chat(interaction: discord.Interaction, 訊息: str):
    if not ai_client:
        await interaction.response.send_message(
            "⚠️ 尚未設定 `GEMINI_API_KEY`，請管理員至 Railway Variables 設定。"
        )
        return

    await interaction.response.defer()
    try:
        models_to_try = [
            "gemini-3.5-flash-lite",
            "gemini-3.1-flash-lite",
            "gemini-4-hydrogen",
        ]
        response = None
        last_err = None

        for model_name in models_to_try:
            try:
                response = ai_client.models.generate_content(
                    model=model_name,
                    contents=f"請一律使用自然、親切的繁體中文回覆以下內容（不要使用簡體字）：\n{訊息}",
                    config={"thinking_config": {"thinking_budget": 0}},
                )
                break
            except Exception as err:
                last_err = err
                if "503" not in str(err) and "UNAVAILABLE" not in str(err):
                    raise

        if response is None:
            raise last_err

        reply_text = (response.text or "")[:1900]  # 避免超過 Discord 2000 字上限
        await interaction.followup.send(reply_text or "⚠️ AI 沒有回傳文字內容。")
    except Exception as e:
        await interaction.followup.send(f"❌ AI 回覆時發生錯誤：{e}")


# 3. 連線狀態與延遲檢查 (/ping)
@bot.tree.command(name="ping", description="檢查福瑞一防炸機器人連線狀態與延遲")
async def ping(interaction: discord.Interaction):
    latency = round(bot.latency * 1000)
    await interaction.response.send_message(f"🟢 **福瑞一防炸運作中！** 延遲：`{latency}ms`")


if __name__ == "__main__":
    if not DISCORD_TOKEN:
        raise ValueError("找不到 DISCORD_TOKEN 環境變數！")
    bot.run(DISCORD_TOKEN)
