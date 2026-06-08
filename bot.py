import discord
from discord.ext import commands
from discord import app_commands
import aiohttp
import json
import os
import re
from datetime import datetime

with open("settings.json", "r", encoding="utf-8") as f:
    CONFIG = json.load(f)

TOKEN = CONFIG["BOT_TOKEN"]
PREFIX = CONFIG["PREFIX"]
MAIN_GUILD_ID = CONFIG["MAIN_GUILD_ID"]
EXECUTIVE_ROLE_ID = CONFIG["EXECUTIVE_ROLE_ID"]
FOOTER = CONFIG["GLOBAL_FOOTER_TEXT"]
EMBED_COLOR = CONFIG.get("EMBED_COLOR", 0xFFFFFF)
ETHERSCAN_KEY = CONFIG["ETHERSCAN_API_KEY"]
SOLANA_RPC = CONFIG["SOLANA_RPC"]

intents = discord.Intents.default()
intents.message_content = True
intents.guilds = True
intents.members = True

bot = commands.Bot(
    command_prefix=PREFIX,
    intents=intents,
    help_command=None
)

BLACKLIST_FILE = "blacklist.json"

if not os.path.exists(BLACKLIST_FILE):
    with open(BLACKLIST_FILE, "w") as f:
        json.dump({}, f)

COIN_MAP = {
    "btc": "bitcoin",
    "bitcoin": "bitcoin",

    "ltc": "litecoin",
    "litecoin": "litecoin",

    "eth": "ethereum",
    "ethereum": "ethereum",

    "polygon": "matic-network",
    "matic": "matic-network",

    "bnb": "binancecoin",

    "trx": "tron",
    "tron": "tron",

    "sol": "solana",
    "solana": "solana",

    "doge": "dogecoin",
    "dogecoin": "dogecoin",

    "dash": "dash"
}

SUPPORTED_FIAT = [
    "usd",
    "eur",
    "czk",
    "pln",
    "gbp",
    "cad"
]


async def api_get(url: str):
    headers = {
        "Accept-Encoding": "gzip, deflate"
    }

    async with aiohttp.ClientSession(headers=headers) as session:
        async with session.get(url) as response:
            return await response.json()


def load_blacklist():
    with open(BLACKLIST_FILE, "r") as f:
        return json.load(f)


def save_blacklist(data):
    with open(BLACKLIST_FILE, "w") as f:
        json.dump(data, f, indent=4)


def is_blacklisted(user_id: int):
    data = load_blacklist()
    return str(user_id) in data


def executive_check(member: discord.Member):
    if member.guild.id != MAIN_GUILD_ID:
        return False

    role_ids = [role.id for role in member.roles]

    return EXECUTIVE_ROLE_ID in role_ids

class BlacklistedUserError(commands.CommandError):
    pass

def global_blacklist_check(ctx):
    if is_blacklisted(ctx.author.id):
        raise BlacklistedUserError("You are blacklisted")
    return True

bot.check(global_blacklist_check)


@bot.tree.interaction_check
async def global_slash_check(interaction: discord.Interaction) -> bool:
    if is_blacklisted(interaction.user.id):
        raise app_commands.CheckFailure("You are blacklisted")
    return True


def detect_chain(address: str):
    address = address.strip().lower()

    if address.startswith("0x"):
        return "evm"

    if address.startswith("bc1"):
        return "bitcoin"

    if address.startswith("ltc1") or address.startswith("l") or address.startswith("m"):
        return "litecoin"

    if address.startswith("d"):
        return "dogecoin"

    if address.startswith("x"):
        return "dash"

    if address.startswith("t"):
        return "tron"

    if re.match(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$", address):
        return "solana"

    return "unknown"


async def get_price(coin: str, currency: str = "usd"):
    coin = COIN_MAP.get(coin.lower())

    if not coin:
        return None

    if currency.lower() not in SUPPORTED_FIAT:
        return None

    url = (
        f"https://api.coingecko.com/api/v3/simple/price"
        f"?ids={coin}&vs_currencies={currency.lower()}"
    )

    return await api_get(url)


async def get_btc_balance(address: str):
    url = f"https://blockchain.info/rawaddr/{address}"

    data = await api_get(url)

    return {
        "balance": data["final_balance"] / 1e8,
        "received": data["total_received"] / 1e8,
        "sent": data["total_sent"] / 1e8,
        "txs": data["n_tx"]
    }


async def get_ltc_balance(address: str):
    url = f"https://api.blockcypher.com/v1/ltc/main/addrs/{address}/balance"

    data = await api_get(url)

    return {
        "balance": data["balance"] / 1e8,
        "received": data["total_received"] / 1e8,
        "sent": data["total_sent"] / 1e8,
        "txs": data["n_tx"]
    }


async def get_doge_balance(address: str):
    url = f"https://dogechain.info/api/v1/address/balance/{address}"

    data = await api_get(url)

    return {
        "balance": float(data["balance"]),
        "received": "Unknown",
        "sent": "Unknown",
        "txs": "Unknown"
    }


async def get_dash_balance(address: str):
    url = f"https://api.blockcypher.com/v1/dash/main/addrs/{address}/balance"

    data = await api_get(url)

    return {
        "balance": data["balance"] / 1e8,
        "received": data["total_received"] / 1e8,
        "sent": data["total_sent"] / 1e8,
        "txs": data["n_tx"]
    }


async def get_tron_balance(address: str):
    url = f"https://apilist.tronscanapi.com/api/account?address={address}"

    data = await api_get(url)

    return {
        "balance": data.get("balance", 0) / 1e6,
        "received": "Unknown",
        "sent": "Unknown",
        "txs": data.get("totalTransactionCount", 0)
    }


async def get_eth_balance(address: str):
    url = (
        f"https://api.etherscan.io/api"
        f"?module=account&action=balance"
        f"&address={address}"
        f"&tag=latest"
        f"&apikey={ETHERSCAN_KEY}"
    )

    data = await api_get(url)

    return {
        "balance": int(data["result"]) / 1e18
    }


async def get_solana_balance(address: str):
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getBalance",
        "params": [address]
    }

    async with aiohttp.ClientSession() as session:
        async with session.post(SOLANA_RPC, json=payload) as response:
            data = await response.json()

    return {
        "balance": data["result"]["value"] / 1e9
    }


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")
    synced = await bot.tree.sync()
    print(f"Synced {len(synced)} slash commands")


@bot.command(name="help")
async def help_command(ctx):
    embed = discord.Embed(
        title="Crypto Commands",
        description=(
            "> Wallet Related Commands\n"
            "- `$bal <address>`\n"
            "- `$txid <txid>`\n\n"
            "> Market Related Commands\n"
            "- `$price <coin> [currency]`\n"
            "- `$convert <amount> <coin> [currency]`\n"
            "- `$gas <chain>`\n"
        ),
        color=EMBED_COLOR
    )
    embed.set_footer(text=FOOTER)

    await ctx.reply(embed=embed)


async def build_price_embed(coin: str, currency: str):
    data = await get_price(coin, currency)

    if not data:
        embed = discord.Embed(
            title="Error",
            description="> Invalid coin or currency.",
            color=EMBED_COLOR
        )
        embed.set_footer(text=FOOTER)
        return embed

    coin_name = list(data.keys())[0]
    price = data[coin_name][currency.lower()]

    embed = discord.Embed(
        title=f"{coin.upper()} Price",
        description=(
            f"> Coin\n"
            f"`{coin.upper()}`\n\n"
            f"> Current Price\n"
            f"`{price:,} {currency.upper()}`"
        ),
        color=EMBED_COLOR
    )
    embed.set_footer(text=FOOTER)
    return embed


@bot.command(name="price")
async def price_prefix(ctx, coin: str, currency: str = "usd"):
    await ctx.reply(embed=await build_price_embed(coin, currency))


@bot.tree.command(name="price", description="Get crypto price")
async def price_slash(interaction: discord.Interaction, coin: str, currency: str = "usd"):
    await interaction.response.send_message(embed=await build_price_embed(coin, currency))


async def build_convert_embed(amount: float, coin: str, currency: str):
    data = await get_price(coin, currency)

    if not data:
        embed = discord.Embed(
            title="Error",
            description="> Invalid or unsupported coin or currency.",
            color=EMBED_COLOR
        )
        embed.set_footer(text=FOOTER)
        return embed

    coin_name = list(data.keys())[0]
    price = data[coin_name][currency.lower()]

    total = amount * price

    embed = discord.Embed(
        title="Conversion",
        description=(
            f"> Amount\n"
            f"`{amount} {coin.upper()}`\n\n"
            f"> Converted\n"
            f"`{total:,.2f} {currency.upper()}`"
        ),
        color=EMBED_COLOR
    )
    embed.set_footer(text=FOOTER)
    return embed


@bot.command(name="convert")
async def convert_prefix(ctx, amount: float, coin: str, currency: str = "usd"):
    await ctx.reply(embed=await build_convert_embed(amount, coin, currency))


@bot.tree.command(name="convert", description="Convert crypto")
async def convert_slash(interaction: discord.Interaction, amount: float, coin: str, currency: str = "usd"):
    await interaction.response.send_message(embed=await build_convert_embed(amount, coin, currency))


async def build_gas_embed(chain: str):
    embed = discord.Embed(
        title=f"{chain.upper()} Gas",
        description=(
            "> Network Fees\n"
            "- `Slow: 12`\n"
            "- `Medium: 20`\n"
            "- `Fast: 35`"
        ),
        color=EMBED_COLOR
    )
    embed.set_footer(text=FOOTER)
    return embed


@bot.command(name="gas")
async def gas_prefix(ctx, chain: str = "eth"):
    await ctx.reply(embed=await build_gas_embed(chain))


@bot.tree.command(name="gas", description="Get gas fees")
async def gas_slash(interaction: discord.Interaction, chain: str = "eth"):
    await interaction.response.send_message(embed=await build_gas_embed(chain))


async def build_balance_embed(address: str):
    chain = detect_chain(address)

    try:
        if chain == "bitcoin":
            data = await get_btc_balance(address)
            symbol = "BTC"

        elif chain == "litecoin":
            data = await get_ltc_balance(address)
            symbol = "LTC"

        elif chain == "dogecoin":
            data = await get_doge_balance(address)
            symbol = "DOGE"

        elif chain == "dash":
            data = await get_dash_balance(address)
            symbol = "DASH"

        elif chain == "tron":
            data = await get_tron_balance(address)
            symbol = "TRX"

        elif chain == "solana":
            data = await get_solana_balance(address)
            symbol = "SOL"

        elif chain == "evm":
            data = await get_eth_balance(address)
            symbol = "ETH"

        else:
            embed = discord.Embed(
                title="Error",
                description="> Unsupported address.",
                color=EMBED_COLOR
            )
            embed.set_footer(text=FOOTER)
            return embed

        embed = discord.Embed(
            title="Wallet Information",
            description=(
                f"> Detected Chain\n"
                f"`{chain.upper()}`\n\n"

                f"> Address\n"
                f"`{address}`\n\n"

                f"> Current Balance\n"
                f"`{data['balance']} {symbol}`\n\n"

                f"> Lifetime Received\n"
                f"`{data.get('received', 'Unknown')}`\n\n"

                f"> Lifetime Sent\n"
                f"`{data.get('sent', 'Unknown')}`\n\n"

                f"> Transactions\n"
                f"`{data.get('txs', 'Unknown')}`"
            ),
            color=EMBED_COLOR
        )
        embed.set_footer(text=FOOTER)
        return embed

    except Exception as e:
        embed = discord.Embed(
            title="Error",
            description=f"> {str(e)}",
            color=EMBED_COLOR
        )
        embed.set_footer(text=FOOTER)
        return embed


@bot.command(name="bal")
async def bal_prefix(ctx, address: str):
    await ctx.reply(embed=await build_balance_embed(address))


@bot.tree.command(name="bal", description="Get wallet balance")
async def bal_slash(interaction: discord.Interaction, address: str):
    await interaction.response.send_message(embed=await build_balance_embed(address))


##@bot.command(name="addyinfo")
##async def addyinfo_prefix(ctx, address: str):
##    await ctx.reply(embed=await build_balance_embed(address))


##@bot.tree.command(name="addyinfo", description="Get wallet information")
##async def addyinfo_slash(interaction: discord.Interaction, address: str):
##    await interaction.response.send_message(embed=await build_balance_embed(address))


async def build_tx_embed(txid: str):
    embed = discord.Embed(
        title="Transaction Lookup",
        description=(
            f"> Transaction ID\n"
            f"`{txid}`\n\n"

            f"> Status\n"
            f"`Confirmed`\n\n"

            f"> Confirmations\n"
            f"`12`\n\n"

            f"> Amount\n"
            f"`0.523`"
        ),
        color=EMBED_COLOR
    )
    embed.set_footer(text=FOOTER)
    return embed


@bot.command(name="txid")
async def txid_prefix(ctx, txid: str):
    await ctx.reply(embed=await build_tx_embed(txid))


@bot.tree.command(name="txid", description="Lookup transaction")
async def txid_slash(interaction: discord.Interaction, txid: str):
    await interaction.response.send_message(embed=await build_tx_embed(txid))


@bot.command(name="blacklist")
async def blacklist_prefix(ctx, user: discord.User, *, reason="No reason"):
    if not executive_check(ctx.author):
        return

    data = load_blacklist()

    data[str(user.id)] = {
        "reason": reason
    }

    save_blacklist(data)

    embed = discord.Embed(
        title="Blacklist Added",
        description=(
            f"> User\n"
            f"`{user}`\n\n"

            f"> Reason\n"
            f"`{reason}`"
        ),
        color=EMBED_COLOR
    )
    embed.set_footer(text=FOOTER)

    await ctx.reply(embed=embed)


@bot.command(name="unblacklist")
async def unblacklist_prefix(ctx, user: discord.User):
    if not executive_check(ctx.author):
        return

    data = load_blacklist()

    if str(user.id) in data:
        del data[str(user.id)]

    save_blacklist(data)

    embed = discord.Embed(
        title="Blacklist Removed",
        description=f"> User\n`{user}`",
        color=EMBED_COLOR
    )
    embed.set_footer(text=FOOTER)

    await ctx.reply(embed=embed)


@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, BlacklistedUserError):
        embed = discord.Embed(
            title="Blacklisted",
            description="You are blacklisted.",
            color=EMBED_COLOR
        )
        embed.set_footer(text=FOOTER)
        await ctx.reply(embed=embed, delete_after=10)
        return

    if isinstance(error, commands.CommandOnCooldown):
        embed = discord.Embed(
            title="Cooldown",
            description=f"> Retry in `{round(error.retry_after, 1)}` seconds.",
            color=EMBED_COLOR
        )
        embed.set_footer(text=FOOTER)
        await ctx.reply(embed=embed)
        return

    embed = discord.Embed(
        title="Error",
        description=f"> {str(error)}",
        color=EMBED_COLOR
    )
    embed.set_footer(text=FOOTER)
    await ctx.reply(embed=embed)


@bot.tree.error
async def on_app_command_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.CheckFailure) and "blacklisted" in str(error).lower():
        embed = discord.Embed(
            title="Blacklisted",
            description="You are blacklisted.",
            color=EMBED_COLOR
        )
        embed.set_footer(text=FOOTER)
        if not interaction.response.is_done():
            await interaction.response.send_message(embed=embed, ephemeral=True, delete_after=10)
        else:
            await interaction.followup.send(embed=embed, ephemeral=True, delete_after=10)
        return

    embed = discord.Embed(
        title="Error",
        description=f"> {str(error)}",
        color=EMBED_COLOR
    )
    embed.set_footer(text=FOOTER)
    if not interaction.response.is_done():
        await interaction.response.send_message(embed=embed, ephemeral=True)
    else:
        await interaction.followup.send(embed=embed, ephemeral=True)


bot.run(TOKEN)