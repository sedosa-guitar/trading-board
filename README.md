# Market Scanner

**Deutsch** · [English](README.en.md)

![Swing-Ansicht im Market Scanner mit CALL- und PUT-Beobachtungskarten](docs/market-scanner-swing.png)

Market Scanner ist ein lokales Analyse- und Übungsboard für Swing-Trades über mehrere Handelstage. Es scannt US-Aktien und zeigt dir, welche Aufwärts- oder Abwärtsideen du beobachten kannst, warum sie auf der Liste stehen und welcher Kurs einen möglichen Einstieg bestätigt. Die Karten zeigen auch Stop, Ziel und geplante Haltedauer. Mit historischen Beispielen und dem Paper-Konto kannst du Abläufe nachvollziehen und üben.

**Trade Republic ist optional.** Für den Scanner, den historischen Durchlauf und das Paper-Trading brauchst du weder ein Trade-Republic-Konto noch einen anderen Broker-Zugang. Wenn du eine Idee mit einem Derivat umsetzen möchtest, kann dir die Produktsuche passende Optionsscheine mit ISIN und Emittentenlink anzeigen. Ob das Produkt bei deinem Broker verfügbar ist, prüfst du dort. Echte Orders gibst du selbst bei deinem Broker auf.

## Schnellstart

### 1. Voraussetzungen prüfen

- **Python 3.10 oder neuer** mit der Standardbibliothek und SQLite-Unterstützung (`sqlite3`). Für den normalen Start brauchst du keine Pakete aus PyPI, kein `requirements.txt` und keinen Frontend-Build.
- **`curl`** im Suchpfad für Nasdaq-Tagesdaten und die Société-Générale-Produktsuche. Für Anfragen an öffentliche Datenanbieter ist eine Internetverbindung erforderlich.
- **IANA-Zeitzonen** `America/New_York` und `Europe/Berlin`. macOS und die üblichen Linux-Distributionen bringen sie mit. Wenn Python `ZoneInfoNotFoundError` meldet, installiere die Zeitzonendaten des Betriebssystems oder das Paket `tzdata` in derselben Python-Umgebung.

```sh
python3 --version
curl --version
```

### 2. Projekt holen und eigene Zugangsdaten eintragen

```sh
git clone https://github.com/sedosa-guitar/trading-board.git
cd trading-board
cp .env.example .env
```

Öffne `.env` in einem Editor und trage in der vorhandenen Zeile deinen eigenen Schlüssel ein. Das Beispiel ist ein Platzhalter.

```dotenv
TWELVE_DATA_API_KEY=dein_eigener_twelve_data_api_key
```

| Einstellung | Wann du sie brauchst |
| --- | --- |
| `TWELVE_DATA_API_KEY` | Persönlicher API-Key aus deinem Twelve-Data-Konto. Er aktiviert die Twelve-Data-Kursabfragen, darunter 5-Minuten-Kerzen für die Swing-Einstiegsprüfung. |
| `SCANNER_REQUESTS_PER_MINUTE`, `SCANNER_DAILY_CREDITS` | Optional. Passe die Abrufgrenzen an dein tatsächliches Twelve-Data-Kontingent an. |
| `SCANNER_SEC_CONTACT` | Optional. Eigene Kontaktadresse für Abrufe bei SEC EDGAR. |

Mit leerem `TWELVE_DATA_API_KEY` kannst du die App starten, den historischen Beispieldurchlauf öffnen und Swing-Tagesdaten von Nasdaq abrufen. Für die Beispiele und das Paper-Konto brauchst du keinen Broker-Login. Der API-Key wird vom Python-Server gelesen. Trage private Werte ausschließlich in `.env` ein. Im Git-Repository liegt die Vorlage `.env.example`.

### 3. App initialisieren und starten

```sh
python3 app.py
```

Öffne [http://127.0.0.1:8000/](http://127.0.0.1:8000/). Die Startansicht ist **Marktscanner → Swing**. Zum Ausprobieren mit Beispieldaten öffnest du **Historischer Durchlauf**.

Beim ersten Start legt die App `trading-board.sqlite3` automatisch an. Dort speichert sie Einstellungen, Watchlist, Kursdaten und das Journal. Eine vorherige Datenbankinstallation oder ein manuelles Importskript ist nicht nötig. Mit `Ctrl+C` stoppst du den Server im Terminal. Nach Änderungen an `.env` startest du ihn neu.

Falls Port 8000 belegt ist, ändere `TRADING_BOARD_PORT` in `.env`, beispielsweise auf `8001`, und öffne anschließend die entsprechende lokale Adresse. Der optionale HTTPS-Modus weiter unten beschreibt den Zugang im eigenen WLAN.

### Optionale Python-Pakete

Der 15-Sekunden-Schnellscan für Kraken benötigt `websockets` 15 oder 16 in derselben Python-Umgebung wie der Server. Du kannst ihn in einer virtuellen Umgebung installieren. Die folgenden Befehle gelten für macOS und Linux.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install 'websockets>=15,<17'
.venv/bin/python app.py
```

Die lokale Qwen-Auswertung benötigt separat einen llama.cpp-Server und eine GGUF-Modelldatei. Die Einrichtung steht unter [Swing](#swing).

## Swing

Im Marktscanner ist **Swing** die Startansicht. Für die Swing-Ideen lädt der Scanner abgeschlossene US-Tageskerzen von Nasdaq, Twelve Data oder Yahoo Finance. Die Tagesanalyse umfasst 44 Aktien aus mehreren Branchen sowie QQQ als Vergleichswert. Die 5-Minuten-Prüfung nutzt Twelve Data und kann auf vorhandene reguläre Yahoo-Finance-Kerzen zurückgreifen. Solange der Server läuft, prüft der Swing-Modus auch bei geschlossenem Browser regelmäßig Kursdaten und Meldungen. Der Swing-Tab lädt die aktuelle Bewertung im Minutenrhythmus. Die Kursidee entsteht aus 21 lückenlosen Tageskerzen (20 Handelstage Rendite), 20-Tage-Mittel und 14-Tage-ATR. Mindestens +2 % mit Schluss über dem Mittel begründet eine Call-These, höchstens −2 % und Schluss unter dem Mittel eine Put-These. QQQ und der gleichgewichtete verfügbare Branchenkorb werden über dieselben Handelstage verglichen. Der Branchenkorb und fehlende Vergleichswerte verändern die tatsächliche Abdeckung.

Der Ausbruch über bzw. unter das Extrem der letzten drei Tage wird in der Folgesitzung anhand eines 5-Minuten-Schlusses geprüft. Die zulässige Erweiterung beträgt 0,4 ATR. Der initiale Stop liegt 1 ATR und das Ziel 2,5 ATR vom Trigger entfernt. Das erste Signal gilt bis zu 15 Minuten und braucht eine höchstens acht Minuten alte Kerze. Der Preis muss auf der Ausbruchsseite der Marke liegen. Zum Halten gelten Stop und Ziel ab dem Einstieg. Das Zeitlimit liegt abhängig vom Fünftagesmomentum und vom bekannten Ereigniskalender beim Schluss des dritten, vierten oder fünften Handelstags inklusive Einstiegstag. Die Karte nennt den nächsten Prüfzeitpunkt und das späteste Ausstiegsdatum. Eröffnet die Aktie jenseits von Stop oder Ziel, verwendet der Replay die beobachtete Eröffnung. Sind bei derselben Kerze beide Berührungen möglich, bleibt der Ausgang unbekannt.

**Termine und Meldungen.** Die App ruft FOMC-Entscheidungstage aus dem Fed-Kalender ab und versucht US-Verbraucherpreise, Erzeugerpreise und den Arbeitsmarktbericht vom BLS abzurufen. Der BLS-Direktabruf lieferte bei der Abnahme HTTP 403. Für den Dezemberkalender stehen belegte Termine für den Arbeitsmarktbericht, den Verbraucherpreisindex und den Erzeugerpreisindex bereit. Der Fed-Monatskalender liefert verfügbare Uhrzeiten für Zinsentscheid und Pressekonferenz. Weitere Branchen- und Makrotermine sowie Earnings lassen sich mit offiziellem Quelllink erfassen. Ist der nächste Earnings-Termin unbekannt, zeigt die Karte das als fehlende Grundlage. Bei verfügbarem Twelve-Data-Zugang lässt sich der Earnings-Kalender mit `SWING_TWELVE_EARNINGS=1` zuschalten. Er benötigt 40 Credits je Abruf und entsprechendes Minutenkontingent. Unternehmenskontext kommt aus den offiziellen Newsrooms von Apple und NVIDIA und der optionalen SEC-Anbindung, mit optionaler Ollama-Zusammenfassung. Bei einer wesentlichen, in den letzten drei Tagen veröffentlichten Meldung hält die Nachrichtenvariante einen Neueinstieg zur Prüfung zurück. Sie schätzt keine Erwartungen aus Ist-Zahlen. Die tatsächliche erste Beobachtung im Board wird gespeichert. Historische öffentliche Archivbelege haben separat einen konservativen Zeitpunkt der öffentlichen Verfügbarkeit. [BLS-Kalender](https://www.bls.gov/help/hlpiCAL.htm) · [Fed-Kalender](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm) · [Twelve Data Earnings-Kalender](https://twelvedata.com/docs/fundamentals/earnings-calendar).

**Produktprüfung.** Für unterstützte Aktien liefert die vorhandene Emittentensuche klassische Optionsscheine. Spread und beide Gebühren werden für das Budget in Euro berechnet. Mit frischem Aktien- und Produktkurs sowie einem eingegebenen beobachteten USD-je-EUR-Kurs schätzt ein europäisches Modell den Produktpreis nach drei und fünf Handelstagen. Es rechnet mit 3 % USD-Zins, konstantem Wechselkurs, ohne Dividendenabzug, mit dem beobachteten halben Spread am Ausstieg und einmal mit zehn Prozentpunkten niedrigerer impliziter Volatilität. Die implizite Volatilität wird aus dem Emittenten-Mittelkurs geschätzt. Die Rechnung setzt eine normale USD-zu-EUR-Umrechnung des konkreten Produkts voraus. Die Anzeige am Produkt nennt Modellgrenzen und Kosten. Die Handelbarkeit und Ausführung werden in TR geprüft. Paper-Positionen protokollieren den beobachteten Brief und Geld sowie die Gebühren je ISIN. Frische EUR-Emittentenquotes aus der Produktsuche bleiben pro Setup und ISIN mit Quell- und Empfangszeit im Beobachtungsarchiv. Die Produktsuche zeigt bis zu sechs dieser Beobachtungen je Treffer. Ein Emittentenquote im Archiv löst keinen Paper-Ein- oder Ausstieg aus.

**Lokale Prüfung einer Swing-Idee.** Die Swing-Karte bietet **Mit Qwen prüfen**. Das Board verwendet dafür dieselbe llama.cpp- und Qwen-Version wie der NAMplified-Preset-Builder, aus einem eigenen Ordner `local-ai` im Trading-Projekt. `runtime/` enthält den ausführbaren Server samt Bibliotheken. `model/` enthält die GGUF-Datei. Beide Ordner sind vom Git-Repository ausgeschlossen. Beim Klick startet kurz ein Server, der nur auf dem eigenen Rechner erreichbar ist. Qwen wählt aus nummerierten, bereits in der Karte belegten Messwerten und Meldungen, was dafür, dagegen oder als fehlend auffällt. Die Ausgabe hat keinen Einfluss auf Status, Alarme oder Orders. [llama.cpp-Server](https://github.com/ggml-org/llama.cpp/tree/master/tools/server).

### Historische Swing-Abnahme

Twelve Data lieferte 228 Tageskerzen je Symbol für zwölf Aktien und QQQ. Der getrennte Test verwendet Thesen vom **9.–19.11.2026** mit verfügbaren 5-Minuten-Einstiegen und Ausstiegen bis spätestens 27.11.2026. Der frühere Vergleichsabschnitt enthält Thesen vom **28.–30.10.2026**. Dazwischen liegen fünf Sitzungen für den Ausgang früherer Thesen. Alle Zahlen sind gerichtete Bewegungen des Basiswerts. Der Drawdown ist der Rückgang der kumulierten Signalreihe in Prozentpunkten.

| Basisregel | Trades | Ø Gewinn | Ø Verlust | Ø je Trade | Max. Drawdown | Schlechtester Trade |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Call-Richtung | 10 | – | −2,73 % | −2,73 % | 27,34 Pp. | QCOM −5,90 % |
| Put-Richtung | 23 | +4,98 % | −4,84 % | +1,14 % | 21,07 Pp. | NVDA −12,38 % |

Die beiden Kontextvarianten gaben bei der verfügbaren historischen Abdeckung keinen Einstieg frei. Die Kursregel verlor bei allen zehn ausgelassenen Call-Fällen. Bei den 23 ausgelassenen Put-Fällen waren 14 Gewinner und neun Verlierer. Das ist kein belastbarer Vergleich der Filterwirkung. Insbesondere fehlten zeitgerechte Earnings-Aufzeichnungen für 33 von 33 Einstiegen. Historische Optionsschein-Quotes und eine unabhängige Kalibrierung von Gewinnwahrscheinlichkeiten fehlen.

- **Costco, Call-These im Kurs-Replay.** Am 13.11. um 22:00 Uhr lag die 20-Tage-Bewegung bei +11,84 %, QQQ bei −4,21 %. Am 16.11. um 15:35 Uhr bestätigte die Aktie den Trigger von 1.109,50 USD. Die Folgekerze begann bei 1.114,47 USD. Am 19.11. berührte die erste 5-Minuten-Kerze den Stop bei 1.087,93 USD. Ergebnis −2,38 %. Der Kontextfilter hätte den Einstieg ausgelassen, weil der Branchenvergleich fehlte.
- **Apple, charttechnisch gültig mit belegtem Terminrisiko.** Am 10.11. um 22:00 Uhr lag Apple über dem 20-Tage-Mittel. Über 20 Handelstage lag Apple bei +2,12 %, QQQ bei −9,25 % und der verfügbare Branchenvergleich bei −1,89 %. Am 11.11. um 17:25 Uhr bestätigte die Aktie den Trigger von 353,87 USD. Die Folgekerze begann bei 354,23 USD. Der bereits am 03.11. dokumentierte BLS-Kalender zeigte die Veröffentlichung des US-Erzeugerpreisindex am 13.11. im Haltefenster. Die reine Kursregel endete am 17.11. um 22:00 Uhr bei 351,90 USD bzw. −0,66 %. Ein kalenderbedingtes Auslassen hätte diesen Aktienverlust vermieden. Der Termin stammt aus einer öffentlich datierten Quelle. Eine damalige Beobachtung durch die App liegt dafür nicht vor. [Offizieller BLS-Kalender November 2026](https://www.bls.gov/schedule/2026/11_sched.htm).

**Archiv-Nachprüfung.** In neun Call-Fällen mit einem belegten Termin im Haltefenster lag das Ergebnis der Kursregel im Mittel bei −2,43 %. Alle neun waren Verluste. Bei den 15 Put-Fällen mit belegtem Termin waren zwölf Gewinner, im Mittel +3,10 %. Ein pauschales Meiden dieser Termine hätte in dieser Stichprobe deshalb je nach Richtung sehr unterschiedlich gewirkt. Die übrigen Fälle können weitere, im Archiv fehlende Ereignisse enthalten. Ein Put-Fall folgte innerhalb von drei Tagen auf NVIDIA-Quartalszahlen, die zu diesem Zeitpunkt schon öffentlich waren. Die reine Kursregel verlor dort 12,38 % im Basiswert. Das Board hatte die Veröffentlichung damals nicht erfasst. Ein einzelner Fall reicht für keinen Wirksamkeitsnachweis. [Fed-Terminbeleg](https://www.federalreserve.gov/monetarypolicy/fomcpresconf20261028.htm) · [NVIDIA-Originalmeldung](https://investor.nvidia.com/news/press-release-details/2026/NVIDIA-Announces-Financial-Results-for-Third-Quarter-Fiscal-2027/).

**Zusätzliche Messwerte und Modellprüfung.** Die Swing-Details zeigen die 5-Tage-Bewegung, das Tagesvolumen relativ zum Median von mindestens zehn vergleichbaren Sitzungen, die durchschnittliche Handelsspanne in Prozent und die größte beobachtete Kurslücke. Die Kursregeln verwenden diese zusätzlichen Werte derzeit als Kontext. Im gemessenen Replay änderte der versuchsweise 5-Tage-Richtungsfilter keinen der zehn Call-Einstiege. Bei Put-Ideen ließ er zwei von 23 Trades aus, beide Gewinner. Die Werte entstehen aus den vorhandenen Kurs- und Volumendaten ohne separate Indikatorabrufe.

Wenn Ollama lokal läuft und beide Modelle installiert sind, kannst du in `.env` mit `SCANNER_NEWS_MODEL` etwa Qwen und mit `SCANNER_NEWS_REVIEW_MODEL` etwa Llama wählen. Das erste Modell ordnet neue Meldungen ein. Das zweite sieht bei wesentlichen Meldungen dieselbe Originalüberschrift und nennt unabhängig einen möglichen positiven Aspekt, ein Risiko und fehlende Informationen. Keine Modellantwort ändert die Handelsregel. [Ollama Generate API](https://docs.ollama.com/api/generate).

**Gemeinsame Stichprobe.** Der Swing-Replay weist zusätzlich eine Vergleichsgruppe aus, in der alle drei Strategien dieselben Ausgangsfälle erhalten. Voraussetzung sind zeitgerechte Kursvergleiche, ein belegter Earnings-Zeitstand und ein erfolgreicher SEC-Abruf höchstens 15 Minuten vor Einstieg. Erfolgreiche Earnings-Abfragen speichern ihren Empfangszeitpunkt und das Ende des abgefragten Fensters. Eine leere Anbieterantwort innerhalb der letzten 24 Stunden kann die Kalenderprüfung für dieses Fenster belegen. Das tatsächliche Earnings-Datum bleibt unbekannt. Ausfälle und Antworten am Anbieterlimit liefern keinen Abdeckungsnachweis. Die gemeinsame historische Stichprobe umfasst derzeit null Fälle. Die reine Archivauswertung hat einen Replay-Fall mit öffentlich belegtem Earnings-Zeitstand. Die später vom Board erfassten Termine erhöhen die historische Abdeckung nicht. [Broadcom-Terminankündigung](https://investors.broadcom.com/news-releases/news-release-details/broadcom-inc-announce-fourth-quarter-and-fiscal-year-2026).

## Marktscanner

### Abdeckung und Regeln

Der frühere Marktmodus rief ausschließlich die persönliche Watchlist aus einer festen Dreierliste ab. Die Startseite im Replay zeigte zusätzlich das Apple-Testsignal. Der ursprüngliche Katalog hatte eine eigene kleine Basiswertliste. Der Scanner wählt jetzt standardmäßig zwölf liquide Nasdaq-100-Aktien. Unter **Scan konfigurieren** lässt sich das Universum aus 16 geprüften Nasdaq-Namen zusammenstellen und bei Bedarf mit einer eigenen Watchlist schneiden. Die Merkliste für Optionsscheine ist unabhängig davon. Ranking erfolgt nach der Auswertung aller bis dahin verfügbaren Aktien. Der Scanner zeigt Universum, Zielzahl, auswertbare Daten, frische Daten, Zeitpunkt des letzten vollständigen Durchlaufs und Fehler je Symbol.

- **Beobachten** beginnt, wenn ein abgeschlossener 5-Minuten-Schluss in die Nähe des Hochs bzw. Tiefs der 30-minütigen Eröffnungsspanne kommt. Der Startwert 1,5 ATR erlaubt einen Vorlauf vor dem Einstieg. ATR ist der Mittelwert der True Ranges der letzten fünf Kerzen inklusive Gap zum vorigen Schluss.
- **Einstieg bestätigt** verlangt einen späteren Schluss mindestens 0,15 ATR über bzw. unter der Ausbruchsmarke und auf der passenden Seite des Mittels der sechs vorherigen Schlüsse. Der Abstand soll kleine Überschreitungen der Marke ausfiltern. Relatives Volumen vergleicht die Ausbruchskerze mit den vorigen sechs Kerzen derselben Quelle. Standardmäßig zeigt das Board es als Kontext. Optional verlangt die Regel 1,2×, bei fehlendem Volumen bleibt diese Bedingung offen.
- **Verfallen** tritt bei einem vorzeitigen Schluss jenseits der Invalidierung, bei einer Datenlücke vor dem Einstieg oder nach Ablauf des Einstiegsfensters ein. Standard sind 60 Minuten nach Abschluss der Spanne. Die Invalidierung liegt um 0,8 ATR auf der Gegenseite der Ausbruchsmarke.
- **Ausstieg ausgelöst** zeigt Ziel, Stop, Zeitlimit oder Mehrdeutigkeit. Das Ziel liegt 1,5-mal den Abstand vom beobachteten Einstieg zum Stop entfernt. Das Zeitlimit liegt 45 Minuten nach dem Trigger und spätestens am regulären Handelsschluss. Bei Stop-Gaps wird die ungünstigere Kerzeneröffnung verwendet. Berührt eine Kerze Stop und Ziel, bleibt der Ausgang ohne berechneten Ausstiegspreis. Der Stop liegt im Aktienchart. Den eigenen Ausführungskurs und die ISIN oder das Kürzel kannst du separat markieren.
- **Aktualität.** Kursdaten, die innerhalb der Sitzung älter als acht Minuten sind, schalten keine Einstiege frei. Beim Serverstart werden bereits vorher abgeschlossene Trigger nicht erneut als frisch angeboten. Bei einem offenen bestätigten Setup bleibt die ursprüngliche Triggerzeit sichtbar. Zum Aktienanstieg gehört ein möglicher Call, zum Aktienrückgang ein Put; ein Put-Ausstieg schließt die bestehende Idee. Die Regeln sind konfigurierbar. Die Live-Regelparameter werden nach der Eröffnungsphase für die laufende Sitzung festgehalten.

### So liest du eine bestätigte Idee

1. **Einstieg** zeigt, ob das Board die Idee gerade freigibt, pausiert oder abgeschlossen hat. Die Ausbruchsmarke ist das Hoch oder Tief der Eröffnungsspanne. Der Einstiegstrigger enthält den ATR-Puffer. Der bestätigte Schlusskurs und der zuletzt beobachtete Aktienkurs stehen mit ihren eigenen Zeitstempeln daneben. Der Geld-/Briefkurs des Produkts steht an der jeweiligen ISIN.
2. **Chance und Risiko** rechnet das Board vom jeweiligen Aktienkurs bis zum Ziel und Stop. Bei weniger als 1,50 zu 1, einem Schluss zurück jenseits der Ausbruchsmarke oder nach Ablauf von höchstens acht Minuten ab Signal schließt das Einstiegsfenster. Die frühere Sitzungsfrist gilt weiterhin. Wenn QQQ oder die verfügbaren Nasdaq-Vergleichsaktien aus derselben Branche gegen die Richtung laufen, pausiert der Neueinstieg. Fehlende Vergleichsdaten bleiben als fehlend sichtbar. Das Volumen vergleicht das Board zusätzlich mit dem Median derselben Uhrzeit aus bis zu fünf vorigen Sitzungen, sobald mindestens drei Vergleichswerte aus derselben Quelle vorliegen.
3. **Gehaltene Position** hat ihre eigenen Ausstiegsregeln. Zuerst prüft das Board Kurslücken an der Kerzeneröffnung, danach Ziel- und Stop-Berührungen anhand von Hoch und Tief. Wenn beide Marken in derselben Kerze liegen und die Eröffnung die Frage offenlässt, bleibt die Reihenfolge unbekannt. Falls vorher keine Marke getroffen wurde, löst der Schlusskurs der fälligen Kerze den Zeitausstieg aus. Das Journal speichert den Auslöser samt Zeitpunkt und Kursbeleg.
4. **Paper-Trading** findest du unter **Kerzenchart, Regeln und Kontext**. Erfasse beim Einstieg und Ausstieg für dieselbe ISIN die beobachteten Geld-/Briefkurse, Quelle, Uhrzeit und die jeweilige Gebühr. Der Eurobetrag ergibt sich aus Ausstiegs-Geldkurs minus Einstiegs-Briefkurs, mal Stückzahl, abzüglich beider Gebühren.

Für eine optionale Einordnung neuer Meldungen kannst du in der lokalen `.env` mit `SCANNER_NEWS_MODEL` ein installiertes Ollama-Modell wie Qwen wählen. Die Meldung behält Quelle, Zeitangabe des Herausgebers und Zeitpunkt der ersten Beobachtung durch das Board. Die Chartregeln laufen bei fehlenden Meldungen oder bei Modellausfall weiter. [Ollama API](https://docs.ollama.com/api/generate).

### Die drei Produktarten in TR

Bei einem frischen Einstieg zeigt die Karte **Warrants · Optionsscheine**, **Knock-outs** und **Faktor-Zertifikate**. Warrants liefern automatisch gefundene Call- oder Put-ISINs. Die beiden anderen Ansichten zeigen die Suchrichtung Long bzw. Short und das entscheidende Produktmerkmal für die manuelle Suche in TR. Der Aktien-Stop des Scanners und die Knock-out-Schwelle des Produkts sind getrennte Werte. Bei Faktorprodukten gilt der Faktor für die Tagesbewegung. [Trade Republic zu den Produktarten](https://support.traderepublic.com/de-lu/1572-Que-sont-les-Turbos-les-certificats-et-les-warrants-).

### Quellen und Limits

| Aufgabe | Quelle und überprüfte Grenzen |
| --- | --- |
| OHLCV | Twelve Data über den vorhandenen persönlichen Schlüssel. 5-Minuten-Kerzen in USD aus dem US-Teilfeed, Nasdaq-Listing XNGS, reguläre Handelssitzung. Laut Anbieter deckt der Teilfeed rund 5 % des konsolidierten US-Handelsvolumens ab. Das Board verwendet Volumen nur aus diesem Feed und zeigt Listing, Abruf- bzw. Kerzenstand. Bei einem langsameren Anbieter kann die Kerzenfrische allein keine Latenzmessung ersetzen. |
| Nachrichten | Apple Newsroom Atom für Apple, mit Titel, Direktlink und vom Feed gelieferten Zeitstempel. Zusätzlich SEC EDGAR für unterstützte US-Emittenten, wenn `SCANNER_SEC_CONTACT` mit einer Kontaktadresse für den offiziellen User-Agent gesetzt ist. EDGAR liefert den Annahmezeitpunkt; Apple liefert für einige Artikel nur die Aktualisierungszeit. Nachrichten sind Kontext. Twelve-Data-Presseantworten wurden geprüft; die beobachteten Datensätze enthielten keinen verlässlichen Direktlink zum Artikel. |
| Produktsuche | Société Générale für Apple, Microsoft und Nvidia. Vontobels öffentlicher deutscher Finder ist zusätzlich für Apple angebunden und benötigt `curl` auf dem Rechner. Beide werden bei Apple gemeinsam abgefragt. Der Scanner prüft exakten Basiswert, Ausrichtung, Produktklasse und Handelstermine, dedupliziert ISINs und zeigt höchstens drei Scheine. Emittentenkurse sind indikativ und stehen mit Zeit und Quelle am Treffer. TR-Status ohne persönliche Bestätigung bleibt **In TR prüfen**. Vontobel-Scheine mit fehlendem TR-Kennzeichen werden nachrangig angezeigt. Bei der Abnahme am Apple-Einstieg wurden nach der Korrektur der Vontobel-Filtergrenzen beide Kataloge mit dem echten Referenzkurs erfolgreich abgefragt. |

Das Abrufkontingent beginnt bei 8 Preisabrufen pro UTC-Minute und 800 pro UTC-Tag. Die Standardrunde braucht bei zwölf Aktien mindestens zwei Minutenfenster. Während der regulären Sitzung beginnt eine neue Runde frühestens nach sieben Minuten, außerhalb frühestens nach zwei Stunden. Das offene Scanner-Tab prüft einmal pro Minute. Bei einem 429 bleiben betroffene Symbole zur Wiederholung in der Runde. Weitere Programme mit demselben Schlüssel können dasselbe Provider-Kontingent verbrauchen. Einstellungen: `SCANNER_REQUESTS_PER_MINUTE` und `SCANNER_DAILY_CREDITS`.

Quellen: [Nasdaq-100](https://www.nasdaq.com/articles/global-indexes/nasdaq-100-index) · [Twelve Data US-Aktien](https://support.twelvedata.com/en/articles/9935903-us-equities-market-data) · [Twelve Data Limits](https://twelvedata.com/pricing) · [Apple Newsroom](https://www.apple.com/newsroom/) · [SEC EDGAR](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data) · [Vontobel-Produktfinder](https://markets.vontobel.com/de-de/produkte/hebel/optionsscheine) · [SG-Produktfinder](https://www.sg-zertifikate.de/product-search/Optionsscheine/all-assettypes/product-search).

### Historischer Beispieldurchlauf und Abnahme

Unter **Historischer Durchlauf** ist Apple vom **23.11.2026** als echtes Beispiel vorausgewählt. Nach **Schritt für Schritt starten** und ab der **7. Kerze (16:05 Uhr Berlin)** beobachtet die Regel den Call. **16:25 Uhr** bestätigt der Schluss bei **351,0050 USD** den Einstieg. Um **17:10 Uhr** löst das Zeitlimit bei **348,8200 USD** den Ausstieg aus. Das entspricht rund **−0,62 % im Basiswert**. Das zweite Beispiel verfolgt einen AVGO-Put am **20.11.2026** von **16:05 Uhr** bis zum Ziel um **16:40 Uhr**. Die 156 zugehörigen Kerzen der beiden vollständigen Sitzungen wurden am 30.11.2026 um 09:52 Uhr für diese persönliche Installation abgerufen und stehen in `data/replay_examples.json`. Beide Beispiele laufen ohne Live-Zugang und verwenden die Standardregeln.

Echter Rundentest am 30.11.2026 vor der Nasdaq-Eröffnung: zunächst **8/12** Aktien, nach der tatsächlichen Credit-Erneuerung um **09:53 Uhr Berlin 12/12 ausgewertet**. Es lagen noch keine aktuellen Handelskerzen für diese Sitzung vor. Aus den geladenen historischen Sitzungen ergeben sich für die Basiswerte folgende Ergebnisse:

| Zeitfenster 2026 | Beobachtet | Einstiege / messbare Ausstiege | Positiv / negativ | Ø gerichtete Aktienbewegung | Größte Verlustphase der Signalreihe |
| --- | ---: | ---: | ---: | ---: | ---: |
| 19.–23. November | 30 | 6 / 6 | 3 / 3 | +0,494 % | 1,564 Prozentpunkte |
| 24.–27. November | 52 | 4 / 4 | 2 / 2 | −0,245 % | 1,478 Prozentpunkte |

Die Zeitfenster verwenden dieselben Regeln. Die Verlustphase ist der Rückgang von einem bisherigen Hoch der kumulierten gerichteten Einzelbewegungen. Das ist eine beschreibende Signalreihe mit überlappenden Aktien. Ausgaben zum Optionsscheingewinn setzen weiterhin ein historisch geeignetes Quote-Paar und Ausführungskosten voraus.

### Vergleich der Entscheidungsregeln

Der Vergleich verwendet Twelve-Data-Kerzen für zwölf Nasdaq-Aktien und QQQ als Marktreferenz. Entwicklungszeitraum waren zehn Sitzungen vom **29.10. bis 11.11.2026**. Die festgelegte Chartregel `chart-v1` wurde an elf getrennten Sitzungen vom **12. bis 27.11.2026** mit der bisherigen Ausbruchsregel verglichen. Einstiegskurs ist die erste beobachtbare 5-Minuten-Kerzeneröffnung ab dem Signal bzw. ab fünf Minuten danach. Die Tabelle zeigt gerichtete Aktienbewegungen. Der maximale Drawdown misst die kumulierte Signalreihe in Prozentpunkten.

| Variante | Verzögerung | Trades | Ø Gewinn | Ø Verlust | Ø je Trade | Max. Drawdown |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ausbruch | 0 Min. | 30 | +1,059 % | −0,549 % | +0,255 % | 3,765 Pp. |
| Fortlaufender Chart | 0 Min. | 9 | +1,338 % | −0,492 % | +0,728 % | 0,982 Pp. |
| Ausbruch | 5 Min. | 30 | +0,788 % | −0,485 % | +0,109 % | 3,546 Pp. |
| Fortlaufender Chart | 5 Min. | 5 | +1,104 % | −0,403 % | +0,200 % | 0,763 Pp. |

Der Chartfilter ließ ohne Verzögerung 21 Baseline-Trades aus, darunter neun Gewinner und zwölf Verlierer mit im Mittel +0,052 % je ausgelassenem Trade. Mit fünf Minuten Verzögerung ließ er 25 aus, darunter zwölf Gewinner und 13 Verlierer mit im Mittel +0,091 %. Die kleine Stichprobe macht das Ergebnis empfindlich gegenüber einzelnen Trades. Für die Variante **Chart + Nachrichtenpause** fehlte eine nachweisbare Abdeckung zum damaligen Entscheidungszeitpunkt für alle 30 Signale. Für historische Produktresultate fehlen beobachtete Quote-Paare.

**Apple am 23.11.2026.** Am Ausbruchsniveau von 349,76 USD beträgt das rechnerische Verhältnis 3,74 zu 1. Am gepufferten Einstiegstrigger von 350,02 USD beträgt es 2,99 zu 1. Der bestätigte Schluss um 16:25 Uhr (351,0050 USD) lässt rund 1,50 zu 1 übrig. Im erweiterten Datensatz pausiert der Chartfilter den Neueinstieg zunächst wegen des gegenläufigen Branchenvergleichs. Um 16:30 Uhr schließt das Einstiegsfenster mit rund 1,35 zu 1. Für eine bereits gehaltene Position war das erste Ausstiegsereignis das Zeitlimit um 17:10 Uhr bei 348,82 USD. Die letzte Kerze lag mit 348,63 bis 349,35 USD zwischen Stop (348,37 USD) und Ziel (354,96 USD). Auch die früheren Kerzen nach dem Signal berührten diese Marken nicht.

## Automatische Optionsscheinsuche

Diese Beschreibung betrifft das **bisherige Board**. Im Marktscanner öffnest du einen frischen bestätigten Einstieg und wählst **Passende Scheine suchen**. Für einen sofortigen Test außerhalb der Börsenzeiten gibt es unter **Gelegenheiten → Apple-Testsignal** je einen synthetischen Call- und Put-Suchanlass mit ausdrücklich gekennzeichneten 360 USD Referenzkurs. Auch dort stammen die Treffer aus der aktuellen Emittentensuche. Eine leere persönliche Liste genügt.

Quelle ist der öffentliche Produktfinder von **Société Générale** für AAPL, MSFT und NVDA. Die Anfrage identifiziert die zugrunde liegende Aktie und Produktklasse ohne eine bekannte Optionsschein-ISIN. Der Katalog gleicht Aktien-ISIN, Standard-Call/-Put, Emittentenstatus, USD-Basispreis und wichtige Termine ab. Standardfilter sind 14–120 Kalendertage bis zum finalen Bewertungstag und höchstens 10 % absoluter Basispreisabstand zum angegebenen USD-Referenzkurs. Das Board verifiziert eine nach Basispreisabstand sortierte Vorauswahl in den Produktdetails. Vergleichbar frische Kurse innerhalb von zwei Minuten werden nach relativer Geld-Brief-Spanne priorisiert. Andernfalls entscheidet der Basispreisabstand, gefolgt vom Bewertungstag und der ISIN.

SG gibt den letzten Börsenhandelstag für Aktienprodukte als einen Bankarbeitstag vor dem Bewertungstag an. Wenn die Quelle kein separates Datum liefert, berechnet das Board diesen Tag mit dem Frankfurter Bankkalender für 2026 und 2027 und kennzeichnet die Ableitung. Ab Beginn dieses Tages erscheint der Schein konservativ nicht mehr als neuer Treffer. Bewertung und Auszahlung bleiben getrennt sichtbar. Die Produktkarte zeigt einen indikativen Emittentenkurs mit Zeitstempel, wenn er höchstens fünf Minuten alt ist. Sonst steht dort **Kein aktueller Kurs**. Bei leeren Filtern und einem Ausfall zeigt das Board jeweils eine eigene Meldung.

Mit **Merken** übernimmst du den Katalogtreffer in die persönliche Produktliste. **In TR prüfen** bedeutet, dass für diese ISIN noch keine persönliche Bestätigung vorliegt. Die Emittentenseite liefert die Produktdetails. Deinen ausführbaren Preis und die Verfügbarkeit prüfst du in Trade Republic.

Quellen: [SG-Produktsuche](https://www.sg-zertifikate.de/product-search/Optionsscheine/all-assettypes/product-search) · [SG-Regel zum Börsenhandelstag](https://www.sg-zertifikate.de/wissen/wissenswertes/faq-hebelprodukte) · [Bundesbank-Feiertagskalender 2026 und 2027](https://www.bundesbank.de/de/bundesbank/organisation/agb-und-regelungen/agb-und-regelungen-604028).

### Zugang vom Smartphone im eigenen WLAN

Für den direkten Zugang braucht der Rechner ein HTTPS-Zertifikat samt Schlüssel, das zum im WLAN erreichbaren Hostnamen oder zur IP-Adresse passt und dem das Smartphone vertraut. HTTPS ermöglicht die Zwischenablage im mobilen Browser. In der lokalen `.env` setzen:

```dotenv
TRADING_BOARD_HTTPS_HOST=<Hostname-oder-IPv4-Adresse-des-Rechners>
TRADING_BOARD_TLS_CERT=<Pfad-zur-Zertifikatskette-im-PEM-Format>
TRADING_BOARD_TLS_KEY=<Pfad-zum-privaten-Schlüssel-im-PEM-Format>
TRADING_BOARD_LAN_PASSWORD=<eigenes-ASCII-Passwort-mit-mindestens-16-Zeichen>
```

App neu starten und die ausgegebene HTTPS-Adresse im Smartphone-Browser öffnen. Der Benutzername ist `board`. Der HTTPS-Modus schützt die gesamte App mit dem eingerichteten Passwort. Ohne `TRADING_BOARD_HTTPS_HOST` startet die App wie gewohnt lokal auf dem Rechner.

## Datenquellen

| Daten | Quelle und Status |
| --- | --- |
| Basiswerte | Twelve Data `/time_series`, AAPL, MSFT und NVDA als Nasdaq-Stammaktien (XNGS, USD), 5-Minuten-OHLC. Kein Index- oder Proxy-Symbol. |
| Produktdaten | Öffentlicher SG-Produktfinder und persönliche Merkliste. Die TR-Prüfung erfolgt je ISIN. CSV arbeitet mit UTF-8 und Komma. Der Export enthält bei leerer Liste eine Spaltenvorlage. |
| Produktquotes | Indikative SG-Quotes am Katalogtreffer, wenn Zeitstempel und Preise aktuell sind. Manuelle Beobachtungen aus TR unterstützen weiterhin die persönliche Kostenansicht und das Journal. |

Quellen: [Twelve Data API](https://twelvedata.com/docs/introduction/libraries) · [US-Aktienabdeckung](https://support.twelvedata.com/en/articles/9935903-us-equities-market-data) · [Basic-Preise und Limits](https://twelvedata.com/pricing) · [Frankfurt Emittentenquotes](https://live.deutsche-boerse.com/en/widgets/derivatives/ueber-uns/handelsteilnehmer-emittenten) · [SIX Web API](https://www.six-group.com/en/products-services/financial-information/delivery-methods/api/web.html).

### Twelve-Data-Marktfeed

Die Einrichtung des eigenen Schlüssels und der Abrufgrenzen steht im [Schnellstart](#schnellstart). Mehrere Programme mit demselben Schlüssel teilen sich das Anbieterkontingent.

Twelve Data beschreibt die US-Standarddaten als Echtzeit-Teilfeed mit ungefähr 5 % des US-Handelsvolumens. Die Listing-Börse identifiziert das Instrument. Der Feed kann Kerzen aus mehreren Handelsplätzen enthalten. Das Board nutzt kein Volumen. Es verarbeitet abgeschlossene Kerzen der regulären Nasdaq-Sitzung, im Normalfall 09:30–16:00 Uhr New York. Der Kalender enthält Nasdaq-Feiertage und verkürzte Sitzungen für 2026 und 2027. Sommerzeit folgt IANA-Zeitzonen. Ab 2028 braucht der Feed einen aktualisierten Kalender. [Nasdaq 2026](https://www.nasdaqtrader.com/trader.aspx?id=calendar) · [Nasdaq 2027](https://www.nasdaq.com/docs/2027-trading-calendar).

**Live**, **Verzögert** und **Veraltet** beziehen sich auf das gemessene Alter des jüngsten Kerzenschlusses innerhalb der Sitzung: bis 5½ Minuten, bis 7 Minuten, danach veraltet. Abruffehler stufen vorhandene Daten ebenfalls als veraltet ein. Außerhalb der Sitzung markiert das Board gespeicherte Kurse als historisch. Der Empfangszeitpunkt steht in der Datenherkunft. Der Anbieter gibt für einzelne Kerzen keinen Veröffentlichungszeitpunkt oder individuellen Delay an. Nach dem Start gibt es nur für danach abgeschlossene Kerzen neue Live-Einträge. Ein Login in TR, Depotzugriff und Orderanbindung sind für dieses Board überflüssig.

### Hyperliquid

Die öffentliche Info-API bietet u. a. 5-Minuten-Kerzen zu Perpetuals ohne Wallet. HIP-3-Märkte verwenden einen vom Betreiber definierten Oracle. Die Perpetual-OHLC stammen aus dem jeweiligen Kontrakt und eignen sich allenfalls als separat beschriftete Beobachtung. Die Signalniveaus dieser App brauchen den tatsächlichen Basiswert in USD. Hyperliquid liefert dafür keinen verifizierten Ersatz und keine Geld-/Briefkurse zu den persönlichen TR-ISINs. [Candle Snapshot](https://hyperliquid.gitbook.io/Hyperliquid-docs/for-developers/api/info-endpoint) · [HIP-3](https://hyperliquid.gitbook.io/hyperliquid-docs/hyperliquid-improvement-proposals-hips/hip-3-builder-deployed-perpetuals).

## Regeln, Produktauswahl und Auswertung

- **Eröffnungsausbruch.** Das Hoch und Tief der ersten 30 Minuten stehen nach sechs lückenlosen Kerzen fest. Ein späterer Schluss, der die Grenze erstmals kreuzt, löst den entsprechenden Call- oder Put-Trigger aus. Die gebrochene Grenze ist das Invalidierungsniveau.
- **Trendrücksetzer.** Sechs lückenlose, strikt gleichgerichtete Schlüsse bilden den Trend. Die folgende Kerze schließt mindestens 0,15 % entgegen der Richtung. Die nächste Kerze muss jenseits des Hochs bzw. Tiefs der Rücksetzerkerze schließen. Das gegenüberliegende Extrem der Rücksetzerkerze ist die Invalidierung.
- **Lebenszyklus.** Vor dem Trigger beobachtet das Board. Ein Trigger bleibt bis Ziel, Invalidierung, Datenlücke oder Ablauf aktiv, sofern der Feed frisch ist. Das Ziel liegt einen Invalidierungsabstand, mindestens 0,5 % des Signalschlusses, in Signalrichtung. Der Standardhorizont beträgt 30 Minuten. Aktive Ideen stehen in der Reihenfolge ihres Signal-Scores. Bei Gleichstand entscheidet die Signalzeit, danach die Signal-ID. Pro Regel, Richtung, Basiswert und Sitzung zählt der erste Trigger. Treffen Ziel und Invalidierung in derselben Kerze, ist das Ergebnis uneindeutig. Ohne Treffer zeigt das Journal bei Horizontende die gerichtete prozentuale Bewegung des Basiswerts.
- **Produkte.** Nur zum Basiswert und zur Richtung passende klassische Scheine mit TR-Bestätigungsdatum kommen infrage. Formale ISIN-Prüfung und Nutzerbestätigung sind separate Eingaben. Als konservative Tagesgrenze verwendet das Board den Beginn des bekannten letzten Handelstags bzw. den Beginn des Fälligkeitstags. Zusätzlich gilt ein einstellbarer Laufzeitpuffer ab Horizontende. Ein frischer Quote über der Spreadgrenze schließt den Schein aus. Sind alle verbleibenden Quotes frisch und höchstens zwei Minuten auseinander, sortiert das Board nach relativem Spread und dann nach Restlaufzeit. Sonst sortiert es nach Restlaufzeit. Die ISIN entscheidet bei Gleichstand. Pro Signal erscheinen bis zu drei Kandidaten.
- **Kosten.** Ganze Stücke zum Brief unter Einbezug der Kaufkosten, unmittelbarer Verkauf zum Geld abzüglich Verkaufskosten. Der relative Spread ist (Brief − Geld) / Brief. Bei 500 € und 1,00 € Brief, 0,95 € Geld sowie 0 € Gebühren ergeben sich 500 Stück, 475 € Nettoerlös und −25 € bzw. −5 %.
- **Szenarien.** Vor Fälligkeit zeigt die Oberfläche Basiswert-Szenarien und die beobachtete Spreadbelastung. Eine Euro-Auszahlung bei Fälligkeit kommt für dokumentierte klassische, linear bar abgerechnete Produkte mit USD-Basiswert und EUR-Produktwährung infrage. Wähle die Standardumrechnung in der Produktverwaltung nur bei passenden Bedingungen. Der Nutzer gibt EUR je USD für den Abrechnungskurs ein. Das Ergebnis je Stück ist der positive innere Wert × Bezugsverhältnis × EUR je USD, vor Gebühren. Quanto und abweichende Produktbedingungen werden nicht bewertet.
- **Journal.** Der Snapshot speichert den Entscheidungszeitpunkt, Score-Komponenten, Signalregeln, Produktfilter, damaligen Quote-Stand und Gebühren. Er protokolliert die Gründe für die Auswahl und den Ausschluss aller geprüften Produkte desselben Basiswerts. Ältere Einträge bleiben lesbar und haben nur ihre ursprünglich gespeicherten Felder. Ein hypothetisches Euro-Ergebnis verwendet den ersten beobachteten Brief ab Entscheidung und vor dem Horizont. Der erste beobachtete Geldkurs ab Horizontende liefert den Ausstieg. Beide Beobachtungen müssen im konfigurierten Zeitfenster liegen. Stückzahl und Nettoergebnis verwenden das damalige Budget und beide Gebühren. Ohne Quote-Paar bleibt das Ergebnis unbekannt. Nachträglich erfasste Beobachtungen können offene Ergebnisse ergänzen. Ein abweichender Zweitkurs zur gleichen ISIN und Beobachtungszeit wird abgelehnt. Beim Entfernen eines Produkts bleiben seine Beobachtungen für das Journal gespeichert. Außerhalb des aktiven Marktfeed-Tabs erfolgt kein autonomes Monitoring. Später nachgeladene Kerzen können offene Journaleinträge auswerten.

## Ranking und Replay-Auswertung

Unter **Gelegenheiten** stehen Rang, Score und in den Details die drei Teilwerte. Die Gewichte sind fest und in Version 1.0 für Call und Put spiegelbildlich:

| Kriterium | Punkte |
| --- | --- |
| Aktualität | 40 bei Auslösung, linear bis 0 nach 30 Minuten |
| Bestätigung | 0 bis 35, linear bis der Signalschluss mindestens 0,50 % jenseits des Triggers liegt |
| Abstand zur Invalidierung | 25 bei null Abstand, linear bis 0 bei 1,00 % Abstand. Die Distanz bezieht sich auf den Signalschluss. |

Der Score ist ein Prioritätsmaß. Produktpreise beeinflussen ihn nicht. Die Produktauswahl bleibt eine zweite Stufe. EUR-Scheine mit frischem Quote zeigen die sofortige Kostendifferenz inklusive beider Gebühren für das konfigurierte Budget.

Unter **Replay-Auswertung** werden alte Aktualitätssortierung und neuer Score nebeneinandergestellt. Die App verwendet bei jedem neuen Trigger dieselbe Gruppe tatsächlich gleichzeitig beobachtbarer, aktiver Signale. Nur Gruppen mit mindestens zwei Kandidaten zählen. Je Methode wird Platz 1 gewählt. Eine aktive Idee kann später erneut zur Auswahl stehen. Gemessen wird die gerichtete Kursänderung vom Entscheidungsschluss bis zum eingestellten Horizont. Fehlt eine Kerze bei einer der beiden Auswahlen, fällt das gesamte Paar aus dem Ergebnis. Angezeigt werden Stichprobengröße, Anzahl unterschiedlicher Auswahlen, Datenlücken, mittlere Kursänderung und Anzahl richtiger Kursrichtungen.

Die Sitzungen werden chronologisch in einen früheren Referenzzeitraum und einen späteren Prüfzeitraum geteilt. Beide laufen mit denselben festen Regeln und aktuellen Einstellungen. Der Marktvergleich nutzt bis zu 90 Kalendertage der lokal gespeicherten Twelve-Data-Historie für die Watchlist. Der synthetische Funktionstest nutzt separat acht konstruierte Sitzungen für alle drei Symbole. Diese Zahlen sind ein Test der Auswertung und erlauben keine Aussage über realen Handel. Euro-Ergebnisse je ISIN stehen getrennt im Marktfeed-Journal.

## Verifikation

```sh
python3 -m unittest discover -s tests -v
node --check web/app.js  # optional, für die JavaScript-Syntaxprüfung
```

Der echte Adapter wurde am 30.11.2026 mit Twelve Datas öffentlichem Demo-Key auf `AAPL` getestet. Die Antwort enthielt 400 reguläre 5-Minuten-Kerzen. Die jüngste Kerze endete am 27.11.2026 um 18:00 UTC (verkürzte Freitagssitzung) und wurde am 30.11. gegen 07:24 UTC empfangen. Das Kerzenalter von rund 3.684 Minuten entstand zwischen Sitzungen. Eine Messung der Verzögerung im laufenden Handel und API-Antworten für MSFT und NVDA mit einem persönlichen Schlüssel stehen aus. Das Board kann für reale Vorschläge erst nach einer persönlichen TR-Bestätigung konkrete ISINs zuordnen.

Im Browser geprüft: Replay-Ausbruch, Kandidatenzeilen, Kopieren einer Demo-Kennung, Trendrücksetzer, Journal, synthetischer Testeintrag in einer temporären Produktliste, TR-Bestätigungsaktion und manueller Quote samt 500-€-Rechnung. Die automatisierten Tests decken zusätzlich fehlende Zukunftsdaten, den Feed-Parser, Kalender, falsche/abgelaufene Produkte, Quote-Alter, Vergleichbarkeit, Gebühren, CSV-Transaktion und Neustart ab.

### Abnahme der Katalogsuche

Am 30.11.2026 lieferte der Adapter mit leerer Merkliste und 360 USD Testreferenz je drei Calls und Puts. Dynamische Beispieltreffer: [SG Apple-Call DE000SY28380](https://www.sg-zertifikate.de/product-details/sy2838), abgerufen um 09:27:03 Berlin, und [SG Apple-Put DE000FG2N5C8](https://www.sg-zertifikate.de/product-details/fg2n5c), um 09:27:05 Berlin. Beide haben 360 USD Basispreis und den finalen Bewertungstag am 18.12.2026. Nach der SG-Regel fällt der letzte Börsenhandelstag auf den 17.12.2026. Die Emittentenquotes waren beim Abruf veraltet. Die Detailabfragen des Emittenten bestätigten ISIN, Apple-Basiswert, Basispreis und Termine. In der Browserabnahme wurden Call, Put, Kopieren, Merken und die Kartenansicht bei 390 CSS-Pixeln geprüft. Die automatisierten Tests decken außerdem fehlende, alte und unplausible Quotes, einen nicht abgedeckten Basiswert, Kurswährung, Status, Produkttyp, letzten Handelstag und einen Quellausfall ab.

Weitere Live-Prüfungen am 30.11.2026: Offizielle Katalogantworten für Apple, Microsoft und Nvidia in beiden Richtungen mit übereinstimmender Aktien-ISIN. Bei 390 CSS-Pixeln ließ sich die ISIN kopieren, und ein extrem enges Laufzeitfenster zeigte bei der echten Suche „Keine passenden Scheine“. Der optionale HTTPS-Modus wurde lokal mit Zertifikatsprüfung, abgewiesener Anfrage ohne Anmeldung und erfolgreichem Katalog-POST nach Anmeldung getestet. Ein physisches Smartphone war beim Test nicht verbunden.
