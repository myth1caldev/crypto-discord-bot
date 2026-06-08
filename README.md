# Crypto Discord Bot

A simple cryptocurrency utility bot for Discord built with Python and discord.py.

## Features

* Cryptocurrency price lookup
* Crypto to fiat conversion
* Wallet balance checker
* Multi-chain address detection
* Transaction lookup
* Prefix and slash command support
* User blacklist system
* Custom embed styling through configuration

## Supported Networks

* Bitcoin (BTC)
* Ethereum (ETH)
* Litecoin (LTC)
* Dogecoin (DOGE)
* Solana (SOL)
* Tron (TRX)
* Dash (DASH)
* Polygon (MATIC)

## Commands

### Market Commands

| Command                    | Description              |
| -------------------------- | ------------------------ |
| `$price <coin>`            | Get current crypto price |
| `$convert <amount> <coin>` | Convert crypto to fiat   |
| `$gas <chain>`             | View gas fee information |

### Wallet Commands

| Command               | Description                    |
| --------------------- | ------------------------------ |
| `$bal <address>`      | Get wallet balance             |
| `$txid <transaction>` | Lookup transaction information |

### Administration (Usefull if you want to use this discord bot publicly)

| Command               | Description           |
| --------------------- | --------------------- |
| `$blacklist <user>`   | Blacklist a user      |
| `$unblacklist <user>` | Remove user blacklist |

## Installation

```bash
git clone https://github.com/myth1caldev/crypto-discord-bot.git
cd crypto-discord-bot
pip install -r requirements.txt
```

Run the bot:

```bash
python bot.py
```

## Disclaimer

This project was created for educational purposes. Cryptocurrency data is provided through third-party APIs and may not always be accurate or up to date.
