import base64
import hmac
import json
import os
import re
import sqlite3
import ssl
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Thread
from urllib.parse import parse_qs, urlsplit

from board import Board, env_file
from catalog import search_catalog
from crypto_carry import scan_carry
from crypto_funding_gap import scan_funding_gap
from crypto_gap import GapMonitor
from crypto_paper import CryptoPaper
from crypto_stream import scan_stream
from ln_replay import replay as lnmarkets_replay
from lnmarkets import LnPaper
from scan_service import ScanStore

WEB = Path(__file__).resolve().parent / "web"
STATIC = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/i18n.js": ("i18n.js", "text/javascript"), "/en.js": ("en.js", "text/javascript"),
          "/style.css": ("style.css", "text/css"), "/scanner.js": ("scanner.js", "text/javascript"),
          "/tradingboard-icon.png": ("tradingboard-icon.png", "image/png")}


class Handler(BaseHTTPRequestHandler):
    def send(self, body, media, status=200):
        if isinstance(body, str):
            body = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{media}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if status == 401:
            self.send_header("WWW-Authenticate", 'Basic realm="Trading Board"')
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        if media == "text/csv":
            self.send_header("Content-Disposition", 'attachment; filename="optionsscheine.csv"')
        self.end_headers()
        self.wfile.write(body)

    def json(self, value, status=200):
        self.send(json.dumps(value, ensure_ascii=False, allow_nan=False), "application/json", status)

    def check_access(self):
        if self.headers.get("Host") != self.server.public_address:
            self.json({"error": "Adresse aus der Startausgabe verwenden."}, 403)
            return False
        token = self.server.authorization
        if token and not hmac.compare_digest(self.headers.get("Authorization", "").encode(), token):
            self.json({"error": "Anmeldung am Trading-Board erforderlich."}, 401)
            return False
        return True

    def do_GET(self):
        if not self.check_access():
            return
        url = urlsplit(self.path)
        try:
            if url.path in STATIC:
                file, media = STATIC[url.path]
                return self.send((WEB / file).read_bytes(), media)
            if url.path == "/api/state":
                mode = parse_qs(url.query).get("mode", ["replay"])[0]
                if mode in ("live", "replay"):
                    return self.json(self.server.board.state(mode))
            if url.path == "/api/scanner":
                return self.json(self.server.scanner.scanner_state())
            if url.path == "/api/scanner-report":
                return self.json(self.server.scanner.report())
            if url.path == "/api/swing":
                return self.json(self.server.scanner.refresh_swing())
            if url.path == "/api/swing-report":
                return self.json(self.server.scanner.swing_report())
            if url.path == "/api/crypto-paper":
                return self.json(self.server.crypto_paper.state())
            if url.path == "/api/lnmarkets":
                try:
                    return self.json(self.server.ln_paper.view())
                except (OSError, ValueError, TypeError, KeyError, IndexError) as error:
                    message = str(error) if type(error) is ValueError else "LN-Markets- oder BTC/EUR-Daten fehlen."
                    return self.json({"error":message},503)
            if url.path == "/api/lnmarkets-replay":
                try:
                    return self.json(lnmarkets_replay())
                except (OSError, ValueError, TypeError, KeyError, IndexError):
                    return self.json({"error":"Historische LN-Markets- oder BTC/EUR-Daten fehlen."},503)
            if url.path == "/api/crypto-gap":
                return self.json(self.server.crypto_gap.state())
            if url.path == "/api/crypto-carry":
                try:
                    return self.json(scan_carry())
                except (OSError,ValueError,TypeError,KeyError,IndexError):
                    return self.json({"error":"Kurse oder Funding-Historie derzeit nicht vollständig."},503)
            if url.path == "/api/crypto-funding-gap":
                try:
                    return self.json(scan_funding_gap())
                except (OSError,ValueError,TypeError,KeyError,IndexError):
                    return self.json({"error":"Kurse oder Funding-Historie derzeit nicht vollständig."},503)
            if url.path == "/api/swing-journal":
                page = parse_qs(url.query).get("page", ["0"])[0]
                if not page.isascii() or not page.isdigit() or len(page)>6:
                    return self.json({"error":"Ungültige Journalseite."},400)
                return self.json(self.server.scanner.swing_journal(int(page)))
            if url.path == "/api/scanner-context":
                symbol = parse_qs(url.query).get("symbol", [""])[0]
                return self.json(self.server.scanner.context(symbol))
            if url.path == "/api/ranking":
                return self.json(self.server.board.ranking_report())
            if url.path == "/api/export":
                return self.send(self.server.board.export(), "text/csv")
        except sqlite3.Error:
            return self.json({"error": "SQLite konnte die Anfrage nicht abschließen."}, 503)
        self.json({"error": "Seite nicht gefunden."}, 404)

    def do_POST(self):
        if not self.check_access():
            return
        origin = self.headers.get("Origin")
        if ((origin and origin != f"{self.server.scheme}://{self.server.public_address}")
                or self.headers.get_content_type() != "application/json"):
            return self.json({"error": "Lokale JSON-Anfrage erforderlich."}, 403)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 1_000_000 or not self.path.startswith("/api/"):
                raise ValueError("Anfrage zu groß oder ungültig.")
            payload = json.loads(self.rfile.read(size))
            if not isinstance(payload, dict):
                raise ValueError("JSON-Objekt erwartet.")
            action = self.path.removeprefix("/api/")
            if action == "lnmarkets":
                try:
                    return self.json(self.server.ln_paper.change(payload))
                except OSError:
                    return self.json({"error":"LN-Markets- oder Wechselkursdaten fehlen."},503)
            if action == "lnmarkets-review":
                try:
                    return self.json(self.server.ln_paper.review(payload))
                except OSError:
                    return self.json({"error":"LN-Markets-Daten für die Prüfung fehlen."},503)
            if action == "crypto-gap-stream":
                return self.json(scan_stream())
            if action == "crypto-gap":
                return self.json(self.server.crypto_gap.control(payload))
            if action == "crypto-paper":
                try:
                    return self.json(self.server.crypto_paper.control(payload))
                except (OSError, KeyError, TypeError):
                    return self.json({"error":"USDC/EUR-Kurs derzeit nicht verfügbar."},503)
            scanner_actions = {"scanner-config":self.server.scanner.configure, "scanner-watch":self.server.scanner.watch,
                               "scanner-instrument":self.server.scanner.watch_instrument,
                               "scanner-wkn":self.server.scanner.lookup_wkn,
                               "scanner-mark":self.server.scanner.save_mark, "scanner-products":self.server.scanner.products,
                               "scanner-replay":self.server.scanner.playback, "scanner-paper":self.server.scanner.paper_trade,
                               "swing-event":self.server.scanner.save_swing_event,
                               "swing-products":self.server.scanner.swing_products,
                               "swing-ai":self.server.scanner.swing_ai}
            if action in scanner_actions:
                return self.json(scanner_actions[action](payload))
            self.json(search_catalog(payload) if action == "catalog" else self.server.board.mutate(action, payload))
        except (ValueError, TypeError, KeyError, OverflowError) as error:
            self.json({"error": str(error) if isinstance(error, ValueError)
                       else "Pflichtfelder oder Datenformat prüfen."}, 400)
        except sqlite3.Error:
            self.json({"error": "SQLite konnte die Änderung nicht speichern."}, 503)


def make_server(board, port, mobile_host="", cert="", key="", password=""):
    authorization, tls = None, None
    if mobile_host:
        if not re.fullmatch(r"[A-Za-z0-9.-]+", mobile_host) or not password.isascii() or len(password) < 16:
            raise ValueError("Für HTTPS sind ein gültiger Host und ein mindestens 16-stelliges ASCII-Passwort nötig.")
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.minimum_version = ssl.TLSVersion.TLSv1_2
        tls.load_cert_chain(cert, key)
        authorization = b"Basic " + base64.b64encode(f"board:{password}".encode())
    server = ThreadingHTTPServer(("0.0.0.0" if tls else "127.0.0.1", port), Handler)
    server.board = board
    server.scanner = ScanStore(board)
    server.crypto_paper = CryptoPaper(board)
    server.ln_paper = LnPaper(board)
    server.crypto_gap = GapMonitor(board)
    server.scheme = "https" if tls else "http"
    address = mobile_host or "127.0.0.1"
    default_port = 443 if tls else 80
    server.public_address = address if server.server_port == default_port else f"{address}:{server.server_port}"
    server.authorization = authorization
    if tls:
        server.socket = tls.wrap_socket(server.socket, server_side=True)
    return server


def monitor_swing(scanner, stop):
    while not stop.is_set():
        try:
            scanner.refresh_swing()
        except (sqlite3.Error, OSError, ValueError) as exc:
            print(f"Swing-Abruf wird wiederholt ({type(exc).__name__}).", flush=True)
        stop.wait(60)


def monitor_crypto(paper, stop, interval=30):
    while not stop.is_set():
        try:
            paper.tick()
        except sqlite3.Error:
            print("Paper-Datenbank vorübergehend nicht verfügbar.", flush=True)
        stop.wait(interval)


if __name__ == "__main__":
    env_file()
    board = Board(os.environ.get("TRADING_BOARD_DB", "trading-board.sqlite3"), datetime.now(timezone.utc))
    with make_server(board, int(os.environ.get("TRADING_BOARD_PORT", "8000")),
                     os.environ.get("TRADING_BOARD_HTTPS_HOST", ""),
                     os.environ.get("TRADING_BOARD_TLS_CERT", ""),
                     os.environ.get("TRADING_BOARD_TLS_KEY", ""),
                     os.environ.get("TRADING_BOARD_LAN_PASSWORD", "")) as server:
        print(f"Trading-Board läuft auf {server.scheme}://{server.public_address}", flush=True)
        stop = Event()
        Thread(target=monitor_swing,args=(server.scanner,stop),daemon=True,name="swing-monitor").start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            stop.set()
