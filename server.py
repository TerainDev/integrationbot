import asyncio
import sqlite3
from fastapi import FastAPI, HTTPException, Request
import uvicorn
import discord
from discord.ext import commands

# CONFIGURATION
DISCORD_TOKEN = "YOUR_BOT_TOKEN_HERE"
GUILD_ID = 1505584461587284018  # Your Discord Server ID
API_SECRET = "ChangeMeSuperSecret123!" # Must match your Lua script

ROLE_MAP = {
    "Citizen": 111111111111111111,
    "Police Officer": 222222222222222222,
    "Mayor": 333333333333333333
}

def init_db():
    conn = sqlite3.connect("gmod_data.db")
    cursor = conn.cursor()
    cursor.execute("CREATE TABLE IF NOT EXISTS links (steamid TEXT PRIMARY KEY, discord_id TEXT)")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS players (
            steamid TEXT PRIMARY KEY,
            rp_name TEXT,
            rank TEXT,
            current_job TEXT,
            playtime_mins INTEGER DEFAULT 0
        )
    """)
    conn.commit()
    conn.close()

init_db()

intents = discord.Intents.default()
intents.members = True  
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)
app = FastAPI()

@bot.event
async def on_ready():
    print(f"🤖 Discord Bot connected as {bot.user}")

@app.post("/api/gmod-sync")
async def sync_gmod_data(request: Request):
    if request.headers.get("Authorization") != API_SECRET:
        raise HTTPException(status_code=401, detail="Unauthorized")
        
    data = await request.json()
    steamid = data.get("steamid")
    rp_name = data.get("rp_name")
    rank = data.get("rank")
    job = data.get("job")
    time_add = data.get("time_added", 0)

    conn = sqlite3.connect("gmod_data.db")
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO players (steamid, rp_name, rank, current_job, playtime_mins)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(steamid) DO UPDATE SET
            rp_name=excluded.rp_name,
            rank=excluded.rank,
            current_job=excluded.current_job,
            playtime_mins=playtime_mins + excluded.playtime_mins
    """, (steamid, rp_name, rank, job, time_add))
    
    cursor.execute("SELECT discord_id FROM links WHERE steamid = ?", (steamid,))
    row = cursor.fetchone()
    conn.commit()
    conn.close()

    if row:
        discord_id = int(row[0])
        asyncio.run_coroutine_threadsafe(update_discord_member(discord_id, rp_name, job), bot.loop)

    return {"status": "success"}

async def update_discord_member(discord_id, rp_name, job):
    await bot.wait_until_ready()
    guild = bot.get_guild(GUILD_ID)
    if not guild: return

    try:
        member = await guild.fetch_member(discord_id)
        if not member: return

        new_nick = f"[{job}] {rp_name}"[:32]
        if member.nick != new_nick and guild.owner_id != member.id:
            await member.edit(nick=new_nick)

        target_role_id = ROLE_MAP.get(job)
        if target_role_id:
            target_role = guild.get_role(target_role_id)
            if target_role and target_role not in member.roles:
                roles_to_remove = [guild.get_role(rid) for j, rid in ROLE_MAP.items() if guild.get_role(rid) in member.roles]
                if roles_to_remove:
                    await member.remove_roles(*[r for r in roles_to_remove if r])
                await member.add_roles(target_role)
    except Exception as e:
        print(f"❌ Failed to sync Discord member {discord_id}: {e}")

@bot.command()
async def link(ctx, steamid: str):
    conn = sqlite3.connect("gmod_data.db")
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO links (steamid, discord_id) VALUES (?, ?)", (steamid, str(ctx.author.id)))
    conn.commit()
    conn.close()
    await ctx.send(f"✅ Your Discord has been linked to SteamID: `{steamid}`.")

async def main():
    config = uvicorn.Config(app, host="0.0.0.0", port=8000, log_level="info")
    server = uvicorn.Server(config)
    await asyncio.gather(bot.start(DISCORD_TOKEN), server.serve())

if __name__ == "__main__":
    asyncio.run(main())
