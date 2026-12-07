# Market Scanner

[Deutsch](README.md) · **English**

Market Scanner is a local analysis and practice tool for swing trades over several trading days. It scans US stocks and shows bullish and bearish setups to watch, why they made the list and what price level would confirm a possible entry. Setup cards also show the stop, target and planned holding period. You can use historical examples and the paper account to review and practice the workflow.

**Trade Republic is optional.** The scanner, historical replay and paper trading work without a Trade Republic account or any other broker login. If you want to explore a setup using a derivative, the product lookup can show related warrants with their ISINs and issuer links. Check availability with your own broker and place any real orders there yourself.

## Quick start

### 1. Check the requirements

- **Python 3.10 or later**, including the standard library and SQLite support (`sqlite3`). The core app requires no packages from PyPI, no `requirements.txt` and no frontend build.
- **`curl`** on your PATH for Nasdaq daily data and Société Générale product lookups. External data sources require an internet connection.
- **IANA time zone data** for `America/New_York` and `Europe/Berlin`. macOS and most Linux distributions include them. If Python raises `ZoneInfoNotFoundError`, install the operating system's time zone data or the `tzdata` package in the Python environment running the app.

```sh
python3 --version
curl --version
```

### 2. Clone the repository and configure your own key

```sh
git clone https://github.com/sedosa-guitar/trading-board.git
cd trading-board
cp .env.example .env
```

Open `.env` in a text editor. Replace the placeholder below with the API key from your Twelve Data account.

```dotenv
TWELVE_DATA_API_KEY=your_own_twelve_data_api_key
```

| Setting | When to use it |
| --- | --- |
| `TWELVE_DATA_API_KEY` | Enables Twelve Data requests, including five-minute candles for the Swing entry check. |
| `SCANNER_REQUESTS_PER_MINUTE`, `SCANNER_DAILY_CREDITS` | Optional. Set these to match your Twelve Data quota. |
| `SCANNER_SEC_CONTACT` | Optional. Use your own contact email for SEC EDGAR requests. |

With the key left empty, you can start the app, open the historical example and fetch daily Swing data from Nasdaq. The server reads the API key from `.env`. Keep your keys and contact details in that local file. Use `.env.example` as the shareable template.

### 3. Initialize and start the app

From the repository directory, run:

```sh
python3 app.py
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/). The app opens **Market Scanner → Swing**. Select **English** in the language picker and use **Historical Replay** to try the example data.

On first launch the app creates `trading-board.sqlite3` automatically. It stores settings, watchlists, market data and journal entries in that file. Stop the server with `Ctrl+C`. Restart it after editing `.env`.

If port 8000 is in use, set `TRADING_BOARD_PORT=8001` in `.env` and open [http://127.0.0.1:8001/](http://127.0.0.1:8001/). Use `TRADING_BOARD_DB` to choose another SQLite file. The default server listens on the local computer. The German README describes [optional HTTPS access on your local network](README.md#zugang-vom-smartphone-im-eigenen-wlan).

## Using the app

- **Swing.** The scanner compares daily price action across 44 US stocks from several sectors and uses QQQ as a benchmark. A watch card shows CALL or PUT direction, an entry level, the latest observed price and a planned holding period. The entry check uses a fresh five-minute close. Calendar events and company news appear alongside the setup as context.
- **Derivatives.** The product lookup can show warrant ISINs and issuer links on the setup card. Check the ISIN, tradability and executable bid and ask with your broker. If the lookup yields no candidate, the card shows which type of warrant to look for.
- **Replay and journal.** Historical Replay lets you step through stored sessions. The journal stores observations and simulated trades. An underlying stock move and a hypothetical warrant result are different measurements.
- **LN Markets.** The BTC/USD paper account starts with €100 in virtual funds. You record paper entries and exits in the app. It uses public quotes and funding data for the simulation and requires no LN Markets credentials.

## Optional dependencies

The Kraken 15-second WebSocket scan needs `websockets` version 15 or 16 in the same Python environment as the server. On macOS or Linux:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install 'websockets>=15,<17'
.venv/bin/python app.py
```

Local Qwen review requires a llama.cpp server and a GGUF model. Set `SWING_LLAMA_SERVER` and `SWING_QWEN_GGUF` in `.env` to override the default paths in `.env.example`. See [Swing in the German README](README.md#swing) for the default layout and review workflow.

## Run the tests

```sh
python3 -m unittest discover -s tests -v
```

The [German README](README.md) also contains the detailed scanner rules, data-source notes and historical evaluation results.
