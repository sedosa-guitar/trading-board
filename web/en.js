// German source strings and their English UI equivalents.
// Longer entries take precedence so domain phrases keep their meaning.
export const english=Object.fromEntries(`
Trading-Board · Optionsscheine|Trading Board · Warrants
Market Scanner · Derivate|Market Scanner · Derivatives
Füge ein Derivat aus Trade Republic hinzu. Bei einer passenden Swing-Idee findest du es auf der Karte unter Derivate bei Trade Republic.|Add a derivative from Trade Republic. When a matching swing setup appears, find it under Derivatives on Trade Republic on the card.
Im geplanten Handelsfenster|Within scheduled trading hours
Außerhalb des geplanten Handelsfensters|Outside scheduled trading hours
Handelszeiten beim Emittenten prüfen|Check trading hours with the issuer
Handelszeiten unbekannt|Trading hours unknown
US-Hauptsitzung geöffnet|US regular session open
US-Vorbörse|US pre-market
Vor der US-Vorbörse|Before the US pre-market
US-Hauptsitzung beendet|US regular session closed
Kein US-Handelstag|No US trading session
US-Kalender nicht verfügbar|US calendar unavailable
Trade Republic · Derivate|Trade Republic · Derivatives
Optionsscheine, Knockouts und Faktor-Zertifikate · regulär 08:00–22:00 Uhr (Berlin)|Warrants, knockouts and factor certificates · normally 08:00–22:00 Berlin time
Für die konkrete ISIN aktuelle Geld- und Briefkurse sowie die Handelbarkeit in TR prüfen.|Check current bid and ask prices and tradability for the ISIN in TR.
Frankfurter Handelskalender|Frankfurt trading calendar
Handelszeiten bei TR|TR trading hours
US-Referenzsitzung · Nasdaq|US reference session · Nasdaq
Verkürzte Sitzung bis|Shortened session until
Sitzung bis|Session until
Nächste reguläre Öffnung|Next regular session open
Neue Swing-Einstiege setzen einen bestätigten 5-Minuten-Schluss in der US-Hauptsitzung voraus.|New swing entries require a confirmed five-minute close in the US regular session.
Nasdaq-Handelskalender|Nasdaq trading calendar
Geplantes TR-Handelsfenster|Scheduled TR trading window
US-Vor- und Nachbörse · Beobachtung|US extended hours · watch only
Vorbörse gegen US-Hauptsitzung · experimenteller Replay|Premarket versus the regular US session · experimental replay
Verglichen werden dieselben Aktien und Tage. Die Vorbörse zählt ab 04:00 Uhr New Yorker Zeit. Auswertung nur bei lückenloser Kursabdeckung in beiden Zeitfenstern.|The same stocks and days are compared. Premarket starts at 04:00 New York time. Only days with complete quotes in both windows are evaluated.
Testfenster offen|Test window open
Testfenster geschlossen|Test window closed
Aktuell keine Vorbörsen-Idee verfügbar.|No premarket setup is available right now.
Keine belegte Vorbörsenkerze verfügbar.|No verified premarket candle available.
Die Prozentwerte zeigen die modellierte Bewegung im Basiswert vor Kosten. Für diesen Vergleich fehlen zeitlich passende Derivate-Kurse für Einstieg und Ausstieg. Ein Derivate-Nettoergebnis ist damit offen.|Percentages show modelled moves in the underlying before costs. The comparison lacks matching derivative quotes at entry and exit, so net derivative returns are unavailable.
Zeitraum der Thesen|Setup date range
Gemeinsam abgedeckt|Covered in both sessions
Vorbörse fehlt|Missing premarket data
Hauptsitzung fehlt|Missing regular session data
Vorbörse · Basiswert|Premarket · underlying
Hauptsitzung · Basiswert|Regular session · underlying
Späterer Test|Later test period
Wann kann ich einsteigen?|When can I enter?
Einstieg gerade nicht prüfbar|Entry cannot be checked right now
US-Kursregel bestätigt|US price rule confirmed
Die Kacheln zeigen, bis wann das Fenster offen ist und ob ein Optionsschein mit aktuellem Briefkurs vorliegt.|The cards show when the entry window closes and whether a warrant has a current ask quote.
Nächster Einstiegskandidat|Next entry candidate
oder darüber|or above
oder darunter|or below
Kein Einstieg in Sicht|No entry in sight
Aktuell gibt es keine Aktie mit einer klaren Swing-Richtung und ausreichenden Tagesdaten.|No stock currently has a clear swing direction and enough daily data.
Jetzt kein Einstieg|No entry now
Häufigster Sperrgrund bei|Most common block across
Nach dem Termin den Scan neu bewerten. Ein Einstieg braucht dann ein frisches Signal.|Scan again after the event. Entry needs a fresh signal.
Ein Einstieg kommt erst infrage, wenn der Sperrgrund entfällt und ein frischer 5-Minuten-Schluss das Signal bestätigt.|Entry requires the block to clear and a fresh five-minute close to confirm the signal.
ISIN ist jetzt in Trade Republic handelbar|ISIN is currently tradable on Trade Republic
Vorbörsen-Paper-Test · beobachtete Derivatekurse|Premarket paper test · observed derivative quotes
Noch keine Vorbörsen-Paper-Einstiege mit Derivatekursen erfasst.|No premarket paper entries with derivative quotes have been recorded.
Vorbörsen-Paper-Test · experimentell|Premarket paper test · experimental
Hier kannst du ein bestätigtes Vorbörsensignal mit tatsächlich beobachteten TR-Geld- und Briefkursen separat testen.|Test a confirmed premarket signal separately using bid and ask quotes actually observed in TR.
Der Vorbörsen-Paper-Test läuft von 07:00 Uhr New Yorker Zeit bis zur regulären US-Öffnung.|The premarket paper test runs from 07:00 New York time until the regular US open.
Paper-Einstieg bis|Paper entry until
Kursmarke außerhalb der Hauptsitzung|Price level reached outside regular hours
Kursüberwachung außerhalb der US-Hauptsitzung|Price monitoring outside regular US hours
Knockout-Preis berührt|Knockout price touched
Produktstatus und Geldkurs in TR prüfen.|Check product status and the bid price in TR.
In den verfügbaren Kerzen wurde keine Kursmarke berührt.|No price level was touched in the available candles.
Keine belegte Vor- oder Nachbörsenkerze seit Einstieg verfügbar.|No verified extended-hours candle is available since entry.
Letzte geprüfte Kerze|Last candle checked
Die Hinweise beziehen sich auf den Basiswert. Prüfe Produktstatus und aktuellen Geldkurs in TR. Ein ausgeführter Verkauf wird separat erfasst.|These alerts apply to the underlying. Check product status and the current bid in TR. Record an executed sale separately.
Aktueller 5-Minuten-Schluss|Current 5-minute close
Veralteter Kurs|Stale quote
Keine belegten Kurse der Vor- oder Nachbörse verfügbar.|No verified extended-hours quotes are available.
Reguläre Einstiegsprüfung ab US-Börsenstart mit abgeschlossenem 5-Minuten-Schluss.|Standard entry checks start at the US open and require a completed five-minute candle.
Anbieterlimit für Vor- und Nachbörse|Provider rate limit for extended hours
Vor- und Nachbörse vom Anbieter nicht verfügbar|Extended hours unavailable from the provider
Paper-Konto · Spielgeld|Paper account · virtual funds
Sofort üben|Practice now
Ohne Scanner-Signal. Stop 1 %, Ziel 2 %, maximal 48 Stunden.|No scanner signal required. Stop 1%, target 2%, 48 hours maximum.
Übungs-Long öffnen|Open practice long
Übungs-Short öffnen|Open practice short
Manueller Übungstrade|Manual practice trade
Paper-Änderung wird gespeichert …|Saving the paper trade …
Aktualisiere die Kurse, um fortzufahren.|Refresh the quotes to continue.
Warte auf die aktuellen LN-Markets-Kurse.|Waiting for current LN Markets quotes.
Es läuft bereits ein Paper-Trade.|A paper trade is already open.
Für dieses Stundensignal wurde bereits ein Paper-Trade erfasst.|A paper trade already used this hourly signal.
Es gibt noch keinen offenen Paper-Trade.|There is no open paper trade yet.
Marktdaten werden geladen …|Loading market data …
BTC-Guthaben ohne offenen Gewinn oder Verlust|BTC balance excluding unrealized profit or loss
Du entscheidest über beide Klicks. Die App simuliert den Trade mit dem dann beobachteten Kurs und schreibt das Ergebnis ins Paper-Journal.|You choose when to click. The app simulates the trade at the observed quote and records the result in the paper journal.
Das Signal ist bestätigt. Ein Klick eröffnet die virtuelle Position.|The signal is confirmed. Click to open the virtual position.
Ein Klick schließt die virtuelle Position und berechnet das Ergebnis.|Click to close the virtual position and calculate the result.
Offener Paper-Trade|Open paper trade
Letzter abgeschlossener Paper-Trade|Last closed paper trade
Noch kein Paper-Trade|No paper trades yet
Signal und Kursmarken|Signal and price levels
Kursdetails, Hebel und Kosten|Quote details, leverage and costs
Paper-Konto · Einstiegs- und Ausstiegszeit|Paper account · entry and exit times
Letzter simulierter Trade · 2 bp Spread · Berliner Zeit|Latest simulated trade · 2 bp spread · Berlin time
Simulierte Einstiege und Ausstiege · Berliner Zeit|Simulated entries and exits · Berlin time
Einstieg · Uhrzeit und Kurs|Entry · time and price
Ausstieg · Uhrzeit und Kurs|Exit · time and price
Ausstiegsgrund|Exit reason
Perpetual netto|Net perpetual P&L
Hebel auf die Position|Position leverage
Hebel für einen neuen Paper-Trade|Leverage for a new paper trade
Vorschau · Kontraktgröße für die Kursabfrage|Preview · contract size used to request the quote
Die gebundene Margin wird zum aktuellen BTC/EUR-Geldkurs bewertet.|Reserved margin is valued at the current BTC/EUR bid.
Margin wird erst beim erfassten Paper-Einstieg gebunden.|Margin is reserved when a paper entry is recorded.
Gebundene Margin|Reserved margin
Voraussichtliche Margin|Estimated margin
Positionswert relativ zum Guthaben|Position value relative to balance
Der Hebel ist im Paper-Modell fest auf 1× eingestellt. Rund die Hälfte des Guthabens bleibt als Reserve. Die Margin wird zum aktuellen BTC/EUR-Geldkurs in Euro angezeigt.|Paper leverage is fixed at 1×. About half the balance stays in reserve. The margin is displayed in EUR at the current BTC/EUR bid.
US-Termine aus dem geprüften BLS-Kalenderstand vom|US events from the verified BLS calendar dated
Live-Abgleich derzeit nicht verfügbar.|Live updates are currently unavailable.
Derivate bei Trade Republic|Derivatives on Trade Republic
Derivate prüfen|Review derivatives
ISIN mit Qwen prüfen|Review ISIN with Qwen
Qwen prüft die ISIN …|Qwen is reviewing the ISIN …
Produktprüfung offen|Product checks pending
Einstieg abgelaufen|Entry expired
Das Zeitfenster im Basiswert ist geschlossen.|The entry window for the underlying is closed.
Ein konkreter Optionsschein fehlt.|A specific warrant is missing.
Das Qwen-Urteil zur ISIN fehlt.|A Qwen assessment of the ISIN is missing.
Die ISIN-Bewertung ist veraltet.|The ISIN assessment is out of date.
Qwen bewertet die Belege zur ISIN eher dagegen.|Qwen finds the evidence for the ISIN mostly unfavourable.
TR-Bestätigung, frischer Kurs oder Spielraum nach Kosten fehlt.|TR confirmation, a fresh quote or room after costs is missing.
Die Belege reichen für ein klares positives Urteil zur ISIN nicht aus.|The evidence does not support a clear positive assessment of the ISIN.
Einstieg in TR prüfen|Review entry in TR
Kursregel und Produktprüfung sind erfüllt. Qwen sieht mehr Argumente dafür.|Price and product checks pass. Qwen finds the evidence mostly favourable.
Qwen-Einschätzung veraltet.|Qwen review is out of date.
Der verwendete Produktkurs ist älter als fünf Minuten.|The product quote used is more than five minutes old.
Die Entscheidungsgrundlage hat sich geändert.|The evidence has changed.
Prüfe die ISIN mit aktuellen Daten erneut.|Review the ISIN again with current data.
Starte die Qwen-Prüfung erneut.|Run the Qwen review again.
Die Einschätzung wird bei laufendem Swing-Scan aktualisiert.|The review refreshes while the Swing scanner is running.
Beobachtete Derivate zur Swing-Idee|Watched derivatives for this swing setup
Weitere aktuelle Meldungen zum Basiswert|More recent news about the underlying
Mit beobachteten TR-Kursen prüfen|Review with observed TR quotes
ISIN und Handelbarkeit in Trade Republic geprüft|I checked the ISIN and tradability on Trade Republic
TR-Kosten und ISIN prüfen|Review TR costs and ISIN
Beobachteter TR-Kurs|Observed TR quote
Handelskosten berechnet. Ob das Kursziel des Basiswerts dafür ausreicht, bleibt offen.|Trading costs calculated. Whether reaching the underlying price target would cover them remains open.
Geldkurs für Kostendeckung|Break-even bid
Basiswert bis Kostendeckung im Modell|Modelled underlying move to break even
Ergebnis am Kursziel im Modell|Modelled result at the price target
Modell über|Model across
Handelstage mit gleichmäßigen Tagesbewegungen. Anpassungsschwellen und laufende Produktkosten fehlen.|trading days with equal daily moves. Adjustment thresholds and ongoing product costs are excluded.
Bitte die Handelbarkeit der ISIN in Trade Republic bestätigen.|Confirm that the ISIN is tradable on Trade Republic.
Das Budget reicht beim beobachteten Briefkurs für kein Stück.|The budget does not buy one unit at the observed ask.
Produktdaten fehlen.|Product data is missing.
Vertragsdaten in Trade Republic prüfen.|Check contract terms on Trade Republic.
Letzter Handelstag oder Laufzeit endet vor oder am geplanten Ausstieg.|The last trading date or expiry falls on or before the planned exit.
Aktueller Geld- und Briefkurs für diese ISIN fehlt|Current bid and ask prices for this ISIN are missing
Handelbarkeit der ISIN in Trade Republic nicht persönlich bestätigt|Tradability of this ISIN on Trade Republic has not been personally confirmed
Haltedauer ab Einstieg|Holding period from entry
Halteplan prüfen|Review holding plan
Signal lesen, Derivat in Trade Republic prüfen und den Ausstieg vor dem Einstieg planen.|Read the signal, check the derivative on Trade Republic, and plan the exit before entering.
Zum Swing-Beispiel|Jump to the swing example
Swing-Beispiel mit einem Call|Swing example with a call
Fiktive Kurse und beispielhaftes Qwen-Urteil|Fictional prices and illustrative Qwen review
Kursregel erfüllt|Price rule satisfied
Warum jetzt?|Why now?
Apple schließt um 16:05 Uhr bei 351 USD. Die Einstiegsmarke bei 350 USD ist erreicht. Markt und Branche stützen die Richtung, der Kalenderfilter meldet kein Hindernis. Das Einstiegsfenster endet um 16:20 Uhr.|Apple closes at USD 351 at 16:05. The USD 350 entry level is met. The market and sector support the direction, and the calendar filter finds no obstacle. The entry window closes at 16:20.
Was prüfe ich in TR?|What do I check in TR?
Öffne Derivate bei Trade Republic und suche die angezeigte ISIN. Bei Optionsscheinen entspricht die Richtung Call, bei Knockouts und Faktor-Zertifikaten Long. Qwen sieht Argumente dafür, aber der Briefkurs fehlt. Warte auf einen aktuellen Geld- und Briefkurs.|Open Derivatives on Trade Republic and search for the displayed ISIN. The direction is Call for warrants and Long for knockouts and factor certificates. Qwen finds supporting evidence, but the ask is missing. Wait for a current bid and ask.
Wie lange?|How long?
Der Einstiegstag zählt mit. Der Plan endet am dritten Handelstag zum US-Börsenschluss. Erreicht Apple vorher 355 USD (Ziel) oder 348 USD (Stop), prüfe den Verkaufskurs des Derivats in TR. Der erste Auslöser zählt.|The entry day counts. The plan ends at the US market close on the third trading day. If Apple reaches USD 355 (target) or USD 348 (stop) first, check the derivative's bid in TR. The first trigger counts.
Was, wenn ein Termin dazwischenkommt?|What if an event comes up?
Meldet der Kalenderfilter vor dem Einstieg einen wichtigen Termin im Haltefenster, zeigt das Board Auslassen. Erfährt das Board bei einer erfassten Paper-Position später davon, erscheint Halteplan prüfen.|If the calendar filter flags a major event during the holding window before entry, the board shows Skip. If the board learns about the event later for a logged paper position, it shows Review holding plan.
Basiswert hat den eingetragenen Knockout-Preis im Tagesverlauf erreicht. Produktstatus in TR prüfen.|The underlying reached the recorded knockout price during the session. Check the product status in TR.
Abstand zum Knockout-Preis|Distance to knockout price
Kerze mit Berührung|Candle that touched the barrier
Warum diese Haltedauer?|Why this holding period?
Zwischenprüfung|Interim review
Spätester geplanter Ausstieg|Latest planned exit
Halteplan beim Einstieg festgelegt.|Holding plan set at entry.
Kursregel|Price rule
Der 5-Minuten-Schluss muss auf oder über|The 5-minute candle must close at or above
Der 5-Minuten-Schluss muss auf oder unter|The 5-minute candle must close at or below
Erstes Signal|First signal
Markt, Termine und Nachrichten|Market, events and news
Kein Hindernis im Markt-, Termin- und Nachrichtenfilter erkannt.|No obstacle detected by the market, event and news filters.
Einstieg bis|Entry until
Qwen prüft diese ISIN anhand von Produktkosten, Terminen und Nachrichten zum Basiswert.|Qwen reviews this ISIN using product costs, scheduled events and news about the underlying.
Produktprüfung offen. Prüfe TR-Handelbarkeit, aktuelle Kurse und Spielraum nach Kosten.|Product checks are pending. Verify TR tradability, fresh quotes and room after costs.
Bitte zuerst die Produktsuche aktualisieren.|Refresh the product search first.
Produktprüfung für diese Swing-Idee nicht verfügbar.|Product review is unavailable for this swing setup.
Steigende Kurse|Rising prices
Fallende Kurse|Falling prices
Knockout-Preis in USD|Knockout price in USD
Call für steigende Kurse, Put für fallende. Prüfe Basispreis, Delta und Laufzeit. Zeit und erwartete Schwankung beeinflussen den Preis.|Call for rising prices, put for falling prices. Check the strike price, delta and expiry date. Time and expected volatility affect the price.
Long für steigende Kurse, Short für fallende. Prüfe Hebel, Knockout-Preis und Laufzeit. Wird der Knockout-Preis erreicht, kann ein Totalverlust entstehen.|Long for rising prices, short for falling prices. Check leverage, knockout price and expiry date. Reaching the knockout price can result in a total loss.
Long für steigende Kurse, Short für fallende. Prüfe Faktor, Verhältnis und Laufzeit. Der Faktor gilt pro Tag. Über mehrere Tage zählt der Kursverlauf.|Long for rising prices, short for falling prices. Check the factor, size and expiry date. The factor applies daily. Over several days, the sequence of price moves matters.
Die Haltedauer im Swing-Board gilt für die Handelsidee. Die Laufzeit in TR gehört zum Derivat.|The Swing board's holding period applies to the trade idea. The expiry date in TR applies to the derivative.
Suche nach der ISIN oder WKN. Alternativ öffne in der Suche den Bereich Derivate.|Search by ISIN or WKN. You can also open Derivatives in Browse.
Prüfe Basiswert, Produktart, Richtung und Handelbarkeit.|Check the underlying, product type, direction and tradability.
ist der Kaufkurs und|is the buy price and
der Verkaufskurs. Die Differenz heißt Spread. Prüfe beide Kurse in TR.|is the sell price. The difference is the spread. Check both prices in TR.
Automatische Suche und Kostenmodell für Optionsscheine. Knockouts und Faktor-Zertifikate kannst du per ISIN oder WKN zur Beobachtung hinzufügen.|Automatic search and cost modelling for warrants. Add knockouts and factor certificates to your watchlist by ISIN or WKN.
Optionsscheine und Kosten prüfen|Check warrants and costs
In TR bestätigt, frischer Kurs und Spielraum im Modell|Confirmed in TR, fresh quote and room after costs in the model
Reihenfolge: persönliche TR-Bestätigung, Spielraum im Modell, frischer Kurs, Kosten im Verhältnis zum Kaufbetrag.|Ranked by personal TR confirmation, room after costs in the model, fresh quotes, and costs as a share of the purchase amount.
Automatische Suche mit 500 € Beispielbudget. Für dein Budget kannst du die Suche anpassen.|Automatic search with an example budget of €500. Adjust the search to use your own budget.
Das Einstiegsfenster ist inzwischen geschlossen.|The entry window has closed.
Produktart und Richtung in Trade Republic prüfen.|Check the product type and direction in Trade Republic.
Die Einstiegsbedingung im Basiswert ist erfüllt. Prüfe das Derivat in TR.|The underlying has met the entry condition. Review the derivative in TR.
Suchhinweis für TR · automatische ISIN-Treffer gibt es hier für Optionsscheine.|TR search hint · automatic ISIN results are available for warrants.
Sprache|Language
Hauptnavigation|Main navigation
Datenmodus|Data mode
Board wird geladen …|Loading board …
Marktscanner|Market scanner
Krypto-Paper|Crypto paper
100 € virtuelles Startkapital|€100 in simulated starting capital
Preislücken bei Kraken|Kraken price gaps
Krypto-Preislücken|Crypto price gaps
15 Sekunden FX-Schnellscan|15-second FX scan
15 Sekunden Schnellscan|15-second scan
Routen im Schnellscan|Fast scan routes
messbare Routenprüfungen|measurable route checks
Beste Route|Best route
Schnellscan läuft …|Scanning …
FX-Schnellscan|Fast FX scan
Kursupdates|Quote updates
messbare Stichproben|measurable samples
im Plus|positive
Für den Schnellscan fehlt das optionale Python-Paket websockets.|The fast scan requires the optional Python websockets package.
Bis zu 50 € Kaufbudget und bis zu 50 € bereits vorhandener Coin-Bestand an der Verkaufsbörse.|Up to €50 in purchase budget and up to €50 in existing coin inventory on the selling exchange.
Preisdifferenz|Price difference
Dreiecksroute im Paper-Test|Triangle execution paper test
Kraken-Mindestgrössen und Stückelung zählen mit.|Kraken minimum orders and size increments are applied.
Rundungsreste werden dem Rückfluss nicht zugerechnet.|Rounding leftovers are excluded from the final return.
Restbeträge|Leftover balances
Erste Messung|First sample
letzte Messung|last sample
Messungen je Route|Samples by route
positive Messungen|positive samples
abgeschlossene Runden|completed cycles
mit Gewinn|profitable
mit offenem Zwischenbestand|with remaining intermediate inventory
netto aus abgeschlossenen Runden|net from completed cycles
Bei einem rechnerischen Plus simuliert das Board pro Abruf einen Tausch mit dem dann beobachteten Orderbuch.|When the estimate is positive, the board simulates one conversion per sample using the newly observed order book.
Zwischenbestand|Intermediate balance
Rücktausch wartet auf ein handelbares Orderbuch|Unwind waiting for an executable order book
Abbruch mit Rücktausch|Aborted and unwound
Abbrüche mit Rücktausch|cycles aborted and unwound
Noch kein abgeschlossener Dreiecks-Test.|No triangle test completed yet.
Zeitfenster für den nächsten Tausch abgelaufen|The next conversion's time window expired
Orderbuch für den nächsten Tausch reicht nicht aus|Insufficient order-book depth for the next conversion
Runde abgeschlossen|Cycle complete
Funding-Chancen · Spot und Perpetual|Funding opportunities · spot and perpetual
Funding prüfen|Check funding
Funding-Differenz · Hyperliquid und dYdX|Funding differential · Hyperliquid and dYdX
Funding-Differenz prüfen|Check funding differential
Handelskosten|Trading costs
Rechnerisch im Plus|Positive in the model
Kein positiver 7-Tage-Kandidat nach Kosten.|No positive seven-day candidate after costs.
Bester Kandidat|Best candidate
Vier getrennte Funding-Wochen|Four separate funding weeks
Historische Funding-Raten unvollständig.|Historical funding rates are incomplete.
28 Tage (historisches Funding)|28 days (historical funding)
Vorherige 28 Tage (heutige Handelskosten)|Previous 28 days (current trading costs)
56 Tage durchgehend|56 days with a single position
mit Euro-Start im Belastungstest|starting in EUR under stress
mit Euro-Start|starting in EUR
im Belastungstest mit vorhandenem USDC|under stress with existing USDC
mit vorhandenem USDC|with existing USDC
im Belastungstest|in the stress test
Kurse oder Funding-Historie derzeit nicht vollständig.|Prices or funding history are incomplete.
Kosten|Costs
netto im Szenario|net in the scenario
Kostendeckung ab|Break-even starts at
Funding je Stunde|hourly funding
Hält die Lücke bis zum nächsten Abruf?|Does the gap survive until the next sample?
Der Test verwendet den früher beobachteten Kaufkurs und bewertet dieselbe Menge zum nächsten verfügbaren Verkaufskurs. Das Ergebnis ist ein Latenztest in der Simulation.|The test uses the earlier purchase quote and reprices the same quantity at the next available sell quote. This is a simulated latency test.
messbaren Nachprüfungen blieben nach Gebühren positiv.|measurable follow-up checks remained positive after fees.
Nachprüfung nicht messbar|Follow-up could not be measured
Rechnung mit 50 € Kaufbudget plus vorhandenem Coin-Bestand an der Verkaufsbörse.|The model uses a €50 purchase budget plus coin inventory already held on the selling exchange.
Ein späterer Bestandsausgleich ist nicht eingerechnet.|Later inventory rebalancing costs are excluded.
messbaren Stichproben mit rechnerischer Lücke.|measurable samples had a theoretical gap.
Lückenscan starten|Start gap monitor
Lückenscan pausieren|Pause gap monitor
Lückenscan läuft|Gap monitor running
Lückenscan pausiert|Gap monitor paused
Messungen|Samples
mit rechnerischer Lücke|with an estimated gap
Bester bisheriger Nettoabstand|Best net gap so far
Orderbuchabfrage|Order-book fetch
100 € im Kreis tauschen. Die Rechnung verwendet die verfügbaren Kauf- und Verkaufskurse.|Convert €100 around a loop using available bid and ask prices.
Rechnerische Lücke nach Gebühren|Estimated gap after fees
Keine profitable Lücke im geprüften Kursbild.|No profitable gap in the sampled quotes.
Sichtbare Orderbuchtiefe reicht nicht aus.|Visible order-book depth is insufficient.
Orderbücher werden geprüft …|Checking order books …
Modellgebühr|Model fee
je Tausch|per conversion
vor Gebühren|before fees
drei Abfragen in|three requests in
Ausführung der drei Schritte kann abweichen.|Actual execution of the three legs may differ.
BTC und ETH auf Hyperliquid · 100 € virtuelles Startkapital|BTC and ETH on Hyperliquid · €100 in simulated starting capital
Position offen|Position open
Pausiert|Paused
Neue Einstiege pausieren|Pause new entries
Paper-Modus starten|Start paper trading
Virtueller Kontowert|Simulated account value
Abstand (Z-Score)|Deviation (z-score)
Letzte Auswertung|Last evaluation
Noch keine Marktdaten ausgewertet.|No market data evaluated yet.
Regeln und simulierte Kosten|Rules and simulated costs
Simulierte Abschlüsse|Simulated closed trades
Noch keine abgeschlossene Position.|No closed positions yet.
Paper-Status wird geladen …|Loading paper account …
Paper-Verlustgrenze erreicht.|Paper loss limit reached.
Marktdaten fehlen oder sind veraltet. Keine neue simulierte Ausführung.|Market data is missing or stale. No new simulated fill.
USDC/EUR-Kurs derzeit nicht verfügbar.|USDC/EUR quote is currently unavailable.
Abstand normalisiert|Spread normalized
Watchlist & Produkte|Watchlist & products
Replay-Auswertung|Replay analysis
Einstellungen|Settings
Marktfeed|Market feed
Swing · 3–5 Tage|Swing · 3–5 days
Swing für 3–5 Handelstage|Swing over 3–5 trading days
Historischer Durchlauf|Historical replay
Anleitung|Guide
Scan konfigurieren|Scanner settings
Call, Put und die ersten Schritte|Calls, puts and getting started
Swing-Ideen auf Tagesdaten|Swing ideas based on daily data
Intraday-Ausbrüche auf 5-Minuten-Kerzen|Intraday breakouts on 5-minute candles
Zeiten in Berlin|Berlin time
Scan wird geladen …|Loading scanner …
Was ist jetzt dran?|What should I look at now?
Scan aktualisieren|Refresh scan
US-Börsenstart|US market opens
Erster Kerzenschluss|First candle closes
Erste Setup-Prüfung frühestens|Earliest setup check
Heute mit Kerzen|Stocks with candles today
Aktien|stocks
Die erste 5-Minuten-Kerze läuft noch. Kurse gibt es hier nach ihrem Schluss und dem nächsten Abruf.|The first 5-minute candle is still forming. Prices appear here after it closes and the data is refreshed.
Die Kurse der Eröffnungsphase werden gesammelt. Für die erste Setup-Bewertung braucht das Board genügend abgeschlossene Kerzen.|Opening prices are coming in. The board needs enough completed candles before it can assess a setup.
Für die heutige Sitzung ist noch keine Kerze angekommen. Unter Datenstand findest du den Abrufstatus.|No candles have arrived for today's session yet. Check the data status for updates.
Kein Einstiegssignal.|No entry signal.
Der reguläre US-Handel ist geschlossen. Schau dir unter „Historischer Durchlauf“ einen echten Handelstag an.|The regular US session is closed. Open Historical replay to explore a real trading day.
Die folgenden Aktien stehen auf Beobachten. Die Karte zeigt, welche Marke für einen Einstieg noch erreicht werden muss.|The stocks below are on watch. Each card shows the level still needed for an entry.
Der Scan hat aktuell keine frische Einstiegsidee.|The scan has no fresh entry setup right now.
Letzte Kurse der heutigen Sitzung|Latest prices from today's session
Verfolgte und beendete Setups|Tracked and completed setups
Abdeckung|Coverage
Vorgesehen|In scope
Heute auswertbar|Ready to evaluate today
Frische Kurse|Fresh prices
Letzter vollständig ausgewerteter Scan|Last fully evaluated scan
Regulärer Handel offen|Regular session open
Regulärer Handel geschlossen|Regular session closed
Watchlist-Filter enthält keine Aktie|No stocks match the watchlist filter
Twelve-Data-Schlüssel fehlt.|Twelve Data API key is missing.
Teilscan|Partial scan
Abrufe ausstehend. Begrenztes Abrufkontingent.|requests pending. Request quota is limited.
Datenstand und Ausfälle je Aktie|Data status and failures by stock
Abruf ausstehend|Fetch pending
Historischer oder veralteter Stand|Historical or stale data
Keine Daten|No data
keine Daten|no data
Frisch|Fresh
letzte Kerze|last candle
heute|today
Alarme|Alerts
Trigger und Stop erklärt|Trigger and stop explained
Aktuelle Alarme sind wegen des fehlgeschlagenen Abrufs nicht verfügbar.|Current alerts are unavailable because the fetch failed.
Aktuell keine Alarme.|No alerts right now.
Zur Karte für|Go to card for
Zur Karte|Go to card
Trigger beobachten|Watch trigger
Einstieg gültig|Entry valid
Einstieg auslassen|Skip entry
Stop ausgelöst|Stop triggered
Ziel erreicht|Target reached
Zeitlimit erreicht|Time limit reached
Ausstieg prüfen|Review exit
Prüfe den Verkaufskurs deines Scheins.|Check the bid price of your warrant.
Die Kursregel für den|The price rule for the
ist erfüllt. Prüfe den Scheinpreis und die Handelbarkeit in TR.|is satisfied. Check the warrant price and whether it is tradable in TR.
Auf einen Kerzenschluss|Wait for a candle to close
bei oder unter|at or below
bei oder über|at or above
warten.|
So benutzt du das Board|How to use the board
Aktie auswählen, Status lesen, bei Bedarf den Schein in TR prüfen.|Pick a stock, check its status, then review the warrant in TR if applicable.
Apple-Call durchspielen|Replay the Apple call
Ideen für denselben Handelstag.|Ideas for the same trading day.
Ideen für mehrere Tage, mit Markt- und Terminprüfung.|Multi-day ideas with market and event checks.
Zum Intraday-Scan|Open intraday scanner
Zum Swing-Scan|Open swing scanner
Handelsmodus wählen|Choose a trading mode
Was mache ich jetzt?|What do I do now?
Warte auf den nächsten Kerzenschluss.|Wait for the next candle to close.
Prüfe Einstiegsfenster und Scheinpreis.|Check the entry window and the warrant price.
Überspringe die Idee. Der Grund steht auf der Karte.|Skip the idea. The card explains why.
Behalte Stop, Ziel und Zeitlimit im Blick.|Watch the stop, target and time limit.
Wenn du den Schein hältst, prüfe den Verkaufskurs in TR.|If you hold the warrant, check the bid in TR.
Apple-Call vom Signal bis zum Ausstieg|Apple call from signal to exit
Berliner Zeit|Berlin time
Ausbruch bestätigt|Breakout confirmed
Apple schließt bei 351,01 USD. Der Trigger lag bei 350,02 USD.|Apple closes at USD 351.01. The trigger was USD 350.02.
Einstiegsfenster zu|Entry window closed
Die verbleibende Chance ist im Verhältnis zum Risiko zu klein.|The remaining reward is too small relative to the risk.
Apple steht bei 348,82 USD. Die Regel meldet den Ausstieg.|Apple is at USD 348.82. The rule flags the exit.
Für eine gehaltene Position galten 354,96 USD als Ziel und 348,37 USD als Stop. Das Zeitlimit kam zuerst. Bei Berührung kann ein Stop schon vor Kerzenschluss auslösen. Die Order bleibt bei dir.|For an open position, the target was USD 354.96 and the stop was USD 348.37. The time limit came first. A stop can trigger as soon as the price touches it, before the candle closes. You decide whether to place the order.
Wenn du es genauer wissen willst|More detail if you need it
Was bedeuten Trigger, Stop und Ziel?|What do trigger, stop and target mean?
Trigger = Startmarke der Aktie.|Trigger = the stock's entry level.
Beispiel Call: Bei 350,02 USD wartet das Board auf eine Fünf-Minuten-Kerze, die bei oder über dieser Marke endet. Gelb heißt beobachten. Grün heißt, die stärkeren Einstiegsbedingungen sind aktuell erfüllt.|For a call with a USD 350.02 trigger, the board waits for a five-minute candle to close at or above that level. Yellow means watch. Green means the entry conditions are currently met.
Stop = Grenze gegen deine Idee.|Stop = the level that invalidates your idea.
Fällt Apple bei einem gehaltenen Call auf den Stop von 348,37 USD, erscheint ein roter Hinweis. Der Stop bezieht sich auf die Aktie. Bei einem Kurssprung kann dein Verkaufskurs schlechter ausfallen.|If Apple drops to the USD 348.37 stop while you hold a call, a red alert appears. The stop refers to the stock. A price gap can lead to a worse sale price.
Ziel = geplante Ausstiegsmarke.|Target = the planned exit level.
Auch das Zeitlimit kann zuerst eintreten. Das Board zeigt die Ereignisse an. Deine Order entscheidest du in TR.|The time limit can come first. The board shows which event occurred. You decide whether to place an order in TR.
Wann lässt Swing eine Idee bewusst aus?|When does Swing deliberately skip an idea?
Am 11.11.2026 zeigte Apple eine Call-Idee. Die Kursregel stieg im Replay bei rund 354,23 USD ein. Der Kalenderfilter ließ den Call aus. Zwei Tage später stand der US-Erzeugerpreisindex an, mitten im Haltefenster.|On 11 November 2026, Apple showed a call setup. The price rule entered in the replay around USD 354.23. The calendar filter skipped it because US producer prices were due two days later, during the planned holding period.
Offizieller BLS-Kalender|Official BLS calendar
Was sind Call, Put und Restlaufzeit?|What are a call, a put and time to expiry?
setzt auf steigende Kurse,|is a position on rising prices,
auf fallende. Die|on falling prices. The
sagt, wie lange der Schein noch läuft. Beispiel: Du verfolgst die Idee fünf Handelstage und der Schein läuft noch 45 Kalendertage.|shows how long the warrant has left. For example, you may watch an idea for five trading days while the warrant has 45 calendar days to expiry.
Der Scheinpreis hängt auch von Zeit und erwarteter Schwankung ab. Im Swing-Modus prüfst du klassische Optionsscheine. In TR gibt es auch Knock-outs und Faktor-Zertifikate.|The warrant price also depends on time and expected volatility. Swing mode checks standard warrants. TR also offers knockouts and factor certificates.
Produktarten bei TR|TR product types
Was prüfe ich in Trade Republic?|What do I check in Trade Republic?
die ISIN kopieren.|copy the ISIN.
In TR nach der ISIN suchen. Aktie, Richtung, Basispreis, Restlaufzeit und Handelbarkeit prüfen.|Search for the ISIN in TR. Check the stock, direction, strike, time to expiry and whether the warrant is tradable.
bedeutet Kaufpreis.|means the price you pay to buy.
bedeutet Verkaufspreis. Die Differenz heißt Spread. Bei einem alten Quote den aktuellen Preis in TR prüfen.|means the price you receive when selling. The difference is the spread. If the quote is stale, check the current price in TR.
Wie rechne ich einen Paper-Trade?|How do I calculate a paper trade?
Erfasse beim Üben Stückzahl, beobachtete Kurse, Quelle, Uhrzeit und Gebühren. Ein fiktives Beispiel:|Enter the quantity, observed prices, source, time and fees. Here is a fictional example:
Paper-Ergebnis|Paper result
„Heute kein geeigneter Trade“ heißt: Du kannst den Scan beenden. Die Swing-Regel ist experimentell.|“No suitable trade today” means you can finish the scan. The swing rule is experimental.
Ausführliche Doc-Seite öffnen|Open the detailed guide (German)
Erste Idee nach Scanner-Ranking|Top-ranked scanner idea
Kerzenchart, Regeln und Kontext|Candlestick chart, rules and context
Kerzenchart mit Aktienkursniveaus|Candlestick chart with stock price levels
Eigene Ausführung|Your execution
Eigenes Instrument|Your instrument
Mein Ausführungskurs|My execution price
Einstieg markieren|Mark entry
Phase|Stage
Trend am Signal|Trend at the signal
Warum?|Why?
Was kannst du tun?|What can you do?
Strategie im Replay|Strategy in replay
Aussteigen wenn|Exit when
Beobachten|Watch
Einstieg bestätigt|Entry confirmed
Einstiegsbedingung erfüllt|Entry condition met
Trade auslassen|Skip trade
Verfallen|Expired
Halten|Hold
Ausstieg ausgelöst|Exit triggered
Neue Bewertung und frühere Marken|Latest assessment and earlier levels
Einstiegsfenster geschlossen|Entry window closed
Neuer Einstieg vorübergehend gesperrt|New entry temporarily blocked
Neuer Einstieg aktuell nicht freigegeben|New entry is currently unavailable
Ausbruchsmarke der Aktie|Stock breakout level
Einstiegsmarke der Aktie|Stock entry level
Bestätigter Kerzenschluss|Confirmed candle close
Letzter bekannter Aktienkurs · veraltet|Last known stock price · stale
Aktienkurs · letzter abgeschlossener 5-Minuten-Schluss|Stock price · most recent completed 5-minute close
Letzte ausgewertete historische Kerze|Last evaluated historical candle
Bis zum Ziel|Distance to target
Bis zum Stop|Distance to stop
Chance zu Risiko jetzt|Current reward to risk
Kursänderung seit voriger Prüfung|Price change since previous check
Chance und Risiko am ursprünglichen Signal|Reward and risk at the original signal
Am Einstiegstrigger|At the entry trigger
Am bestätigten Schluss|At the confirmed close
An der Ausbruchsmarke|At the breakout level
Änderung des Verhältnisses|Change in the ratio
Die Werte messen den Abstand zu Ziel und Stop.|The values measure the distance to the target and stop.
Markt, Branche und Volumen vergleichen|Compare market, sector and volume
Zustandsänderungen und Auslöser|Status changes and triggers
Ausbruchsmarke|Breakout level
Einstiegstrigger|Entry trigger
Stop im Basiswert|Underlying stop
Ziel im Basiswert|Underlying target
Vorläufiges Ziel|Preliminary target
Signal-Schlusskurs|Signal closing price
Trendmittel|Trend average
Relatives Volumen|Relative volume
Kontext, kein Filter|Context only
Unternehmensmeldungen|Company news
Meldungen beim Öffnen laden|Load news when opened
Ereignisquelle nicht erreichbar|Event source unavailable
dem Board bekannt ab|known to the board from
dem Board bekannt seit|known to the board since
veröffentlicht|published
Gegenprüfung|Second review
Faktor-Zertifikate|Factor certificates
Warrants · Optionsscheine|Warrants
Optionsschein|Warrant
Optionsscheine|Warrants
Scheine und Kosten prüfen|Check warrants and costs
Scheine neu suchen|Search warrants again
Scheine suchen|Find warrants
Keine passenden Scheine|No matching warrants
Dieser Basiswert ist im verbundenen Katalog nicht abgedeckt.|This underlying is not covered by the connected catalogue.
Produktquelle nicht erreichbar|Product source unavailable
Einstieg ist nicht mehr aktuell.|This entry is no longer current.
Katalog wird geladen …|Loading catalogue …
Diesen Schein zuerst in TR suchen|Check this warrant first in TR
Warum dieser Schein?|Why this warrant?
Die Idee setzt auf steigende Aktienkurse.|The setup is based on rising stock prices.
Die Idee setzt auf fallende Aktienkurse.|The setup is based on falling stock prices.
Persönlich in TR bestätigt|Personally verified in TR
In TR prüfen|Check in TR
Kein aktueller Kurs|No current price
Kein aktueller Produktquote|No current product quote
Preis oder Zeitstempel fehlt|Price or timestamp missing
Letzter Emittentenquote älter als fünf Minuten|The last issuer quote is more than five minutes old
Emittent öffnen|Open issuer page
ISIN kopieren|Copy ISIN
Produkt in Trade Republic suchen|Find a product in Trade Republic
Produktart|Product type
Historische Kerzen werden geladen …|Loading historical candles …
Historische Kerzen konnten nicht geladen werden.|Historical candles could not be loaded.
Erneut laden|Reload
Handelstag|Trading day
Call-Beispiel|Call example
Put-Beispiel|Put example
synthetischer Test|Synthetic test
Ganzer Handelstag|Full trading day
Nächste Kerze|Next candle
Zum nächsten Ausstieg|Jump to next exit
Schritt für Schritt starten|Start step by step
Der ganze Handelstag ist im Chart.|The chart shows the full session.
Der Chart zeigt alle gespeicherten Kerzen dieses Tages.|The chart shows all saved candles for this day.
Du spielst den Tag gerade Kerze für Kerze ab.|You are replaying the session one candle at a time.
Reguläres Ende|Regular close
Historische Fünf-Minuten-Kerzen|Historical five-minute candles
Tagesdaten und Termine werden geladen …|Loading daily prices and events …
Erneut versuchen|Try again
Neu bewerten|Refresh assessment
Aktuell kein Swing-Einstieg|No swing entry right now
Einstieg laut Swing-Regel verfügbar|Swing entry rule is met
Heute kein geeigneter Trade.|No suitable trade today.
Experimentell|Experimental
Warum werden|Why are
Ideen ausgelassen?|ideas being skipped?
Bei einer Call- oder Put-Idee kannst du die vorhandenen Belege trotzdem mit Qwen prüfen.|You can still ask Qwen to review the evidence for a call or put idea.
Swing-Replay auswerten|Run swing replay analysis
Richtung|Direction
Aktie · 20 Handelstage|Stock · 20 trading days
Letzter bewerteter Kurs|Last evaluated price
Begründung, Kursmarken, Termine und Scheine|Rationale, price levels, events and warrants
QQQ · 20 Tage|QQQ · 20 days
Branche · 20 Tage|Sector · 20 days
Ø Tagesspanne|Avg. daily range
Datenstand|Data as of
Aktie · letzte 5 Handelstage|Stock · last 5 trading days
Volumen ggü. üblich|Volume vs typical
Zu wenig Vergleichsdaten|Insufficient comparison data
Ø Handelsspanne inkl. Kurslücken|Avg. range including gaps
Größte Kurslücke seit 20 Tagen|Largest gap in 20 days
Warum diese Richtung?|Why this direction?
20-Tage-Bewegung|20-day move
und Schlusskurs|and the closing price
dem 20-Tage-Mittel|the 20-day average
Stärkstes Gegenargument|Strongest counterargument
Zu spät oberhalb|Too late above
Zu spät unterhalb|Too late below
Stop in der Aktie|Stock stop
Ziel in der Aktie|Stock target
Spätestens neu entscheiden|Review by
Zwischenprüfung am dritten Handelstag|Review on the third trading day
Datum unbekannt · im Haltefenster kein Termin in der Anbieterantwort vom|Date unknown · provider reported no event in the holding window on
Seit der letzten Bewertung|Since the last assessment
Entscheidung oder Kontext aktualisiert.|Decision or context updated.
Keine Änderung.|No change.
Gespeicherte Sitzungen|Saved sessions
Offiziellen Termin ergänzen|Add an official event
Gesamtmarkt|Broad market
Termin im Journal speichern|Save event in journal
Quelllink|Source link
Veröffentlicht (Berlin, falls bekannt)|Published (Berlin time, if known)
Art|Type
Datum|Date
Titel|Title
Quelle|Source
Branche|Sector
Makro|Macro
Mit Qwen prüfen|Review with Qwen
Qwen prüft …|Qwen is reviewing …
Lokale Qwen-Prüfung|Local Qwen review
Die Handelsregel entscheidet über den Einstieg. Qwen ordnet die Belege ein.|The rule decides entry eligibility. Qwen interprets the evidence.
Qwen prüft das Setup …|Qwen is reviewing the setup …
Qwens Einschätzung|Qwen's assessment
Eher dafür|More supportive
Eher dagegen|More sceptical
Gemischt|Mixed
Zu wenig Belege|Insufficient evidence
Dafür|Supports
Dagegen|Risks
Fehlt noch|Still missing
Lokales llama.cpp fehlt im Trading-Ordner local-ai/runtime.|Local llama.cpp is missing from the trading folder local-ai/runtime.
Die Qwen-GGUF-Datei fehlt. Die Kursregeln laufen weiter.|The Qwen GGUF file is missing. The price rules remain active.
Eine lokale Modellprüfung läuft bereits.|A local model review is already running.
Die Qwen-Datei stimmt nicht mit der geprüften NAMplified-Version überein.|The Qwen file does not match the verified NAMplified version.
Die lokale Qwen-Laufzeit konnte nicht gestartet werden.|The local Qwen runtime could not start.
Die lokale Qwen-Prüfung war nicht verfügbar oder lieferte keine gültigen Belege.|Local Qwen review was unavailable or returned invalid evidence.
Dieses Beobachtungs-Setup ist nicht mehr aktuell.|This setup is no longer on watch.
Diese Swing-Idee ist nicht mehr verfügbar.|This swing setup is no longer available.
Tagesbewegung über 20 Handelstage|Price move over 20 trading days
QQQ im selben Zeitraum|QQQ over the same period
Vergleichsaktien im selben Zeitraum|Peer stocks over the same period
Bewegung über fünf Handelstage|Move over five trading days
Volumen gegenüber dem üblichen Wert|Volume versus typical
Größte beobachtete Kurslücke|Largest observed price gap
Entscheidung der Regel|Rule decision
Nächster Earnings-Termin unbekannt|Next earnings date unknown
Letzter Kerzenschluss|Latest candle close
Durchschnitt der vorherigen Kerzen|Average of previous candle closes
Markt seit Eröffnung|Market since the open
Vergleichsaktien seit Eröffnung|Peers since the open
Volumen gegenüber derselben Uhrzeit|Volume versus the same time of day
Trigger am Kerzenschluss erfüllt|Trigger met at candle close
Trigger am Kerzenschluss noch offen|Trigger not met at candle close
Trend bestätigt die Signalrichtung noch nicht|Trend has not confirmed the setup direction
Trend bestätigt die Signalrichtung|Trend confirms the setup direction
Regelstatus|Rule status
Keine klare Tagesrichtung|No clear daily trend
Terminrisiko|Event risk
US-Arbeitsmarktbericht|US employment report
US-Erzeugerpreisindex|US Producer Price Index
US-Verbraucherpreisindex|US Consumer Price Index
Keine relative Bestätigung gegenüber|No relative confirmation against
Branchenvergleich fehlt|Sector benchmark is missing
Branchenvergleich|Sector comparison
QQQ fehlt|QQQ data is missing
Earnings-Termin oder Kalenderabdeckung unbekannt|Earnings date or calendar coverage unknown
Neue wesentliche Unternehmensmeldung · erneute Prüfung|New material company announcement · reassess
Auf frischen 5-Minuten-Schluss am Tagestrigger warten|Wait for a fresh 5-minute close at the daily trigger
Bestätigter 5-Minuten-Schluss am Tagestrigger|Confirmed 5-minute close at the daily trigger
Tagesidee am Aktien-Stop widerlegt|Stock stop invalidated the daily setup
Kurslücke im Datenfeed vor dem Einstieg|Data feed gap before entry
Einstieg zu spät · Kurs zu weit vom Trigger entfernt|Entry too late · price too far from the trigger
Einstiegsfenster der Folgesitzung abgelaufen|Entry window for the next session expired
Erstes Einstiegsfenster abgelaufen|First entry window expired
Zeitfenster für einen neuen Einstieg abgelaufen|New-entry window has expired
Verbleibende Chance/Risiko unter|Remaining reward-to-risk ratio below
Gegenwind: Branchenvergleich|Headwind: sector comparison
Gegenwind: QQQ|Headwind: QQQ
Invalidierung vor Einstieg|Invalidation before entry
Datenlücke vor Einstieg|Data gap before entry
Stop nach Kurslücke|Stop after a price gap
Ziel nach Kurslücke|Target after a price gap
Stop berührt|Stop touched
Ziel berührt|Target touched
Zeitausstieg|Time-based exit
Reihenfolge von Stop und Ziel unbekannt|Order of stop and target touches unknown
Stop, Ziel und maximales Haltedatum gelten weiter|Stop, target and maximum holding date still apply
Neue Meldung oder Termin seit Einstieg · Position erneut prüfen|New announcement or event since entry · review the position
Manueller Paper-Ausstieg erfasst|Manual paper exit recorded
Zeitlimit erreicht · Ausstiegskurs fehlt|Time limit reached · exit price unavailable
Handelskalender bis zum Zeitausstieg fehlt|Trading calendar unavailable through the time exit
21 lückenlose Tageskerzen fehlen|21 consecutive daily candles are required
BLS-Kalender aktuell nicht erreichbar|BLS calendar currently unavailable
BLS-Kalender noch nicht geprüft|BLS calendar not checked yet
Kalender vom Bureau of Labor Statistics abgerufen|Bureau of Labor Statistics calendar retrieved
Fed-Kalender aktuell nicht erreichbar|Fed calendar currently unavailable
Fed-Kalender noch nicht geprüft|Fed calendar not checked yet
Fed-Kalender abgerufen|Fed calendar retrieved
Earnings aus belegten IR-Terminen|Earnings based on verified investor relations disclosures
Earnings-Kalender abgerufen|Earnings calendar retrieved
Earnings-Kalender vom Anbieter nicht verfügbar|Earnings calendar unavailable from the provider
Basiswert nicht angebunden|Underlying not supported
Treffer gefunden|Matches found
keine Treffer im Filter|No matches for these filters
Abruf fehlgeschlagen|Fetch failed
Währung nicht unterstützt|Currency not supported
Schein derzeit nicht ausreichend bewertbar.|Too little data to assess this warrant.
Schein derzeit nicht ausreichend bewertbar|Too little data to assess this warrant
Beobachtete Emittentenquotes|Observed issuer quotes
Indikative Kurse aus der Produktsuche. Paper-Ergebnisse verwenden den separat erfassten Einstiegs- und Ausstiegsquote.|Indicative catalogue prices. Paper results use the entry and exit quotes recorded separately.
Wenig Spielraum nach Kosten, selbst bei passender Aktienrichtung.|Little room after costs, even if the stock moves as expected.
Modellschätzung|Model estimate
Richtung wie erwartet|Expected direction
Seitwärts|Flat
Kurslücke gegen die Position|Gap against the position
gesunken|lower
Budget in €|Budget in €
Kaufgebühr in €|Buy fee in €
Verkaufsgebühr in €|Sell fee in €
Beobachteter USD je EUR für Modell|Observed USD per EUR for the model
Für das Modell habe ich die normale USD-EUR-Umrechnung des Scheins geprüft|I verified the warrant uses standard USD-to-EUR conversion
Spread und beide Gebühren|Spread and both fees
modellierte IV|estimated IV
Handelbarkeit in TR prüfen.|Check tradability in TR.
Basiswert und Call-/Put-Richtung in TR geprüft|Underlying and call/put direction checked in TR
Stückzahl|Quantity
Beobachtet (Berlin)|Observed (Berlin time)
Quote gesehen um (Berlin)|Quote observed at (Berlin time)
Einstiegsquote speichern|Save entry quote
Ausstiegsquote speichern|Save exit quote
Beobachteter Paper-Quote gespeichert.|Observed paper quote saved.
Termin mit Quelle gespeichert.|Event and source saved.
Paper-Trading · Optionsschein in Euro|Paper trading · warrant in EUR
Euro-Ergebnis fehlt bis zum beobachteten Ausstiegsquote.|EUR result pending until an exit quote is recorded.
Einstieg zum Brief|Entry at ask
Ausstieg zum Geld|Exit at bid
Ausgang offen|Outcome pending
Ausgang unbekannt|Outcome unknown
Swing-Replay · Basiswert|Swing replay · underlying
Thesen ohne Timing-Kerzen.|setups without timing candles.
Euro-Performance nur im Paper-Journal.|EUR results are in the paper journal.
Vergleich bei zeitgerecht geprüften Quellen|Comparison with point-in-time source coverage
Für die drei Varianten liegt bislang keine gemeinsame Stichprobe mit dieser Abdeckung vor.|There is no common sample with this coverage for the three variants yet.
Trades / messbar|Trades / measurable
Ø Gewinn|Avg. gain
Ø Verlust|Avg. loss
Ø je Trade|Avg. per trade
Schlechteste Trades|Worst trades
Ausgelassen ggü. Basis|Skipped vs baseline
Ausgelassen|Skipped
ausgelassen|skipped
Nur Kursdaten|Price data only
Markt, Branche und Termine|Market, sector and events
Zusätzlich Nachrichten|Plus news
Ergebnisse der Kursregel rund um belegte Ereignisse|Price-rule results around verified events
Teilmenge der Basisregel. Die übrigen Fälle können weitere, im Archiv fehlende Ereignisse enthalten.|Subset of the baseline. Other cases may contain events missing from the archive.
Was hätte ein 5-Tage-Trendfilter geändert?|What would a five-day trend filter have changed?
Rückblick auf dieselben Einstiege. Der Filter behält Ideen, bei denen sich die Aktie in den letzten fünf Tagen in der Signalrichtung bewegt hat.|Same historical entries. The filter keeps ideas where the stock moved in the signal direction over the previous five days.
Bekannter Termin im Haltefenster|Known event in the holding window
Bekannte wesentliche Meldung|Known material announcement
Kontextvariante freigegeben.|Context filter allowed the setup.
Archivbeleg · öffentlich spätestens|Archive evidence · public by
Vergleich im späteren Aktien-Testzeitraum|Comparison in the later stock test period
Strategievergleich|Strategy comparison
Fortlaufender Chart|Continuous chart assessment
Chart + Nachrichtenpause|Chart plus news pause
Chart + Nachrichtenpause: keine belastbare historische Auswertung.|Chart plus news pause: insufficient historical evidence.
Ausbruch|Breakout
Variante|Variant
Verzögerung|Delay
Max. Drawdown|Max. drawdown
Entwicklung|Development
Thesen|Setups
These seit|Setup since
Ausführung|Execution
Gewinner|winners
Verlierer|losers
messbare Einstiege|measurable entries
messbar|measurable
davon|including
mit Filter|with filter
Persönliche Optionsscheinliste und manuelle Quotes aus der TR-App.|Your warrant list and manually recorded quotes from the TR app.
Watchlist speichern|Save watchlist
CSV-Datei|CSV file
CSV importieren|Import CSV
CSV exportieren|Export CSV
Export enthält die Spaltenvorlage. Import ergänzt die Liste und prüft jede Zeile.|Export includes the column template. Import adds to the list and validates each row.
Optionsschein bearbeiten|Edit warrant
Optionsschein hinzufügen|Add warrant
Optionsschein speichern|Save warrant
Klassischer Call-/Put-Optionsschein laut Produktbedingungen|Standard call or put warrant according to the product terms
Persönliche Produktliste|Personal product list
Noch keine persönliche ISIN hinterlegt.|No personal ISIN saved yet.
WKN optional|WKN (optional)
Letzter Handelstag optional|Last trading day (optional)
Letzte TR-Bestätigung optional|Last TR verification (optional)
Produktwährung|Product currency
Emittentenlink optional|Issuer link (optional)
Auszahlungsbedingungen|Settlement terms
Offen / nicht unterstützt|Unknown / unsupported
Standard USD → EUR geprüft|Standard USD-to-EUR conversion verified
Bearbeiten|Edit
Heute in TR bestätigt|Verified in TR today
TR-Bestätigung fehlt|TR verification missing
TR manuell bestätigt|Manually verified in TR
TR bestätigt|Verified in TR
TR-Bestätigung|TR verification
Löschen|Delete
Abbrechen|Cancel
Jetzt|Now
Quote speichern|Save quote
Manueller Quote|Manual quote
Veraltet|Stale
Kostenbeispiel|Cost example
Historisches Rechenbeispiel · Kurs und Spread in TR prüfen|Historical example · check price and spread in TR
Ganze Stücke|Whole units
Kauf inkl. Gebühren|Purchase including fees
Sofortiger Verkauf netto|Net proceeds if sold immediately
Kaufkosten|Buy fees
Verkaufskosten|Sell fees
Restbetrag|Cash remaining
Differenz|Difference
Regeln, passende Laufzeiten und Kosten des Rechenbeispiels.|Rules, eligible maturities and costs for the worked example.
Einstellungen speichern|Save settings
Eröffnungsspanne (Min.)|Opening range (min)
Trendkerzen|Trend candles
Trend-Kerzen|Trend candles
ATR-Kerzen|ATR candles
Min. relatives Volumen|Min. relative volume
Triggerabstand (ATR)|Trigger distance (ATR)
Beobachtungsabstand (ATR)|Watch distance (ATR)
Stopabstand (ATR)|Stop distance (ATR)
Ziel (R)|Target (R)
Einstiegsfenster (Min.)|Entry window (min)
Haltedauer (Min.)|Holding period (min)
Relatives Volumen als Einstiegsfilter verlangen|Require relative volume for entry
Scan-Konfiguration speichern|Save scanner settings
Persönlicher Scanfilter|Personal scanner filter
Nur markierte Aktien scannen|Scan only selected stocks
Rücksetzer mindestens (%)|Minimum pullback (%)
Horizont (Min.)|Horizon (min)
Laufzeitpuffer (Tage)|Expiry buffer (days)
Maximaler Spread (%)|Maximum spread (%)
Frischer Quote bis (Min.)|Quote freshness (min)
Beispielbudget (€)|Example budget (€)
je Stück|per unit
Eröffnungsausbruch: erster Schlusskurs, der die abgeschlossene Eröffnungsspanne je Richtung kreuzt.|Opening breakout: the first close beyond the completed opening range in each direction.
Trendrücksetzer: Folge strikt gleichgerichteter Schlüsse, eine Gegenbewegung ab Mindestgröße und ein Schluss jenseits des Hochs bzw. Tiefs der Rücksetzerkerze.|Trend pullback: consecutive closes in one direction, a counter-move of the minimum size, and a close beyond the pullback candle's high or low.
Je Instrument, Sitzung, Regel und Richtung wird höchstens das erste Signal berücksichtigt. Die Rangfolge richtet sich nach dem Punktescore. Der Horizont endet vor oder mit dem regulären Handelsschluss.|Only the first signal per instrument, session, rule and direction is considered. Signals are ranked by score. The horizon ends at or before the regular session close.
Regeln|Rules
Regelversion|Rule version
Replay · gespeicherte Zeitpunkte und damalige Demo-Auswahl.|Replay · saved timestamps and demo selections at the time.
Marktfeed · gespeicherte Zeitpunkte und damalige Produktauswahl.|Market feed · saved timestamps and product selections at the time.
Auswertung Basiswert|Underlying results
Danach beobachtete Kerzen bis zum jeweiligen Horizont. Treffen Ziel und Invalidierung in derselben Kerze ein, bleibt das Ergebnis uneindeutig.|Observed candles after the signal up to its horizon. If the target and invalidation are touched in the same candle, the outcome is ambiguous.
Entscheidungsgrundlage und Produkte|Decision evidence and products
Hypothetische Produktergebnisse je ISIN|Hypothetical product results by ISIN
Erster beobachteter Brief ab Entscheidung und erster beobachteter Geldkurs ab Horizontende, jeweils im gespeicherten Quote-Fenster. Beträge je Idee inklusive beider Gebühren.|First observed ask after the decision and first observed bid after the horizon, both within the saved quote window. Amounts per idea include both fees.
Synthetische Replay-Quotes liefern hier keine Euro-Ergebnisse.|Synthetic replay quotes produce no EUR results here.
Für diesen Zeitraum gibt es noch keine gespeicherte Produktauswahl.|No product selection is saved for this period yet.
Hypothetisches Optionsscheinergebnis|Hypothetical warrant result
Vorschläge|Suggestions
Auswertbare Quote-Paare|Usable quote pairs
Ø Netto je auswertbarer Idee|Avg. net result per measurable idea
keine Produktauswahl|no product selection
kein verwertbares Quote-Paar|no usable quote pair
In diesem Modus wurde noch kein Signal ausgelöst.|No signal has triggered in this mode yet.
Späterer Prüfzeitraum|Later test period
Früherer Referenzzeitraum|Earlier reference period
Bisher · neuestes Signal|Previous · latest signal
Neu · Punktescore|New · point score
Entscheidungen mit mehreren Signalen|decisions with multiple signals
unterschiedliche Auswahlen|different selections
Paare mit Datenlücke|pairs with a data gap
Sortierung|Ranking
Gemeinsam auswertbar|Jointly measurable
Ø gerichtete Kursänderung|Avg. directional price move
Richtige Kursrichtung|Correct price direction
Vergleich der Signalrangfolgen auf chronologisch getrennten Sitzungen.|Comparison of signal rankings across separate periods.
Vergleich neu berechnen|Recalculate comparison
Vergleich wird geladen …|Loading comparison …
Basiswert · gespeicherte Marktdaten|Underlying · saved market data
bis zu 90 Kalendertage aus der lokalen Kurshistorie|up to 90 calendar days from the local price history
Mindestens zwei gespeicherte Handelssitzungen nötig. Der Marktfeed füllt die lokale Historie.|At least two saved sessions are needed. The market feed populates the local history.
Basiswert · synthetischer Funktionstest|Underlying · synthetic functionality test
acht konstruierte Sitzungen. Die Ergebnisse messen die Funktion des Vergleichs.|eight constructed sessions. The results check that the comparison works.
Auswertungsmethode und Produkte|Evaluation method and products
Bei jedem neuen Trigger vergleichen beide Sortierungen dieselbe Gruppe gleichzeitig aktiver Signale. Pro Rangfolge zählt Platz 1. Dieselbe Idee kann bei einer späteren Entscheidung erneut auftauchen. Der gerichtete Kurswechsel wird vom Entscheidungsschluss bis|At every new trigger both rankings evaluate the same set of active signals. Each ranking picks its top idea. An idea may appear again later. The directional price move is measured from the decision close until
Minuten später gemessen.|minutes later.
Die Regeln v|The rules, version
sind in beiden Zeiträumen fest.|are fixed in both periods.
Hypothetische Euro-Ergebnisse je ISIN stehen separat im Marktfeed-Journal, sobald passende beobachtete Quotes vorliegen.|Hypothetical EUR results per ISIN appear separately in the market-feed journal once usable quotes are available.
Szenarien|Scenarios
Basiswert bei Fälligkeit|Underlying at expiry
Auszahlung berechnen|Calculate payout
Basiswert-Szenarien bei −2 %, 0 % und +2 % ab Signalschluss. Vor Fälligkeit fehlen Modell- und Marktdaten für einen Euro-Produktwert.|Underlying scenarios of −2%, 0% and +2% from the signal close. Model and market inputs for an EUR product value before expiry are unavailable.
Dieser ältere Eintrag hat keinen gespeicherten Ranking-Stand.|This older entry has no saved ranking snapshot.
Für diesen älteren Eintrag fehlt die Auswahlbegründung.|This older entry has no selection rationale saved.
Zum Entscheidungszeitpunkt war kein Produkt zu diesem Basiswert hinterlegt.|No product for this underlying was saved at decision time.
Geprüfte Produkte|Products evaluated
Abstand jenseits des Triggers|Distance beyond the trigger
Abstand zur Invalidierung|Distance to invalidation
Basispreis|Strike
Restlaufzeit|Time to expiry
Letzter Börsenhandelstag|Last trading day
Finaler Bewertungstag|Final valuation date
Fälligkeit / Auszahlung|Expiry / payout
Kaufkurs (Brief)|Buy price (ask)
Verkaufskurs (Geld)|Sell price (bid)
Geld-Brief-Spanne|Bid–ask spread
Auswahl nach vergleichbarer Geld-Brief-Spanne.|Ranked by comparable bid–ask spread.
Auswahl nach Abstand zum Basispreis und Laufzeit.|Ranked by strike distance and time to expiry.
Indikativer Emittentenkurs|Indicative issuer quote
Beim Emittenten fehlt das TR-Kennzeichen. Deshalb ist dieser Schein nachrangig.|The issuer does not flag this warrant as available in TR, so it ranks lower.
Letzter Handelstag|Last trading day
letzter Handelstag|last trading day
Restlaufzeit ab (Tage)|Minimum time to expiry (days)
Restlaufzeit bis (Tage)|Maximum time to expiry (days)
Max. Basispreisabstand (%)|Maximum strike distance (%)
Basispreisabstand|strike distance
Bezugsverhältnis|Conversion ratio
Währung|Currency
Basiswert|Underlying
Aktie|Stock
Aktienkurs|Stock price
Aktienkurse|Stock prices
Eröffnung|Open
Schlusskurs|Closing price
Kerzen|candles
Sitzungen|sessions
Kalendertage|calendar days
Handelstage|trading days
Tage|days
Tagen|days
Tagesidee|Daily setup
Zeitfenster|Time window
Zeitlimit|Time limit
Einstiegsfenster|Entry window
Einstieg|Entry
Ausstieg|Exit
Ziel|Target
Schluss|Close
Hoch|High
Tief|Low
Chance|Reward
Risiko|Risk
Änderung|Change
Vergleich|Comparison
Messwert|Reading
Prüfung|Check
Markt|Market
Offen|Open
offen|open
Unbekannt|Unknown
unbekannt|unknown
Bullisch|Bullish
Bärisch|Bearish
bullisch|bullish
bärisch|bearish
aufwärts|upward
abwärts|downward
über|above
unter|below
steigt|rises
fällt|falls
erfüllt|met
Geld|Bid
Brief|Ask
Emittent|Issuer
Fälligkeit|Expiry
Kennung|Identifier
Auswahl|Selection
Entscheidung|Decision
Beobachtung|Observation
Beobachtet|Observed
Gebühr|Fee
Gebühren|Fees
Stück|units
Kosten|Costs
Kauf|Buy
Verkauf|Sell
Szenario|Scenario
Ergebnis|Result
Abgerufen|Fetched
abgerufen|fetched
Abruf|Fetch
Punkte|points
Alter|Age
Signale|signals
Uhr|
bis|to
von|of
bei|at
um|at
inkl.|incl.
Pp.|pp
Min.|min
Gespeichert.|Saved.
kopiert.|copied.
Anfrage fehlgeschlagen.|Request failed.
Lokaler Server nicht erreichbar.|Local server unavailable.
SQLite konnte die Anfrage nicht abschließen.|SQLite could not complete the request.
SQLite konnte die Änderung nicht speichern.|SQLite could not save the change.
Zahl außerhalb des Bereichs|Value outside the range
ISIN-Format ungültig.|Invalid ISIN format.
ISIN-Prüfziffer ungültig.|Invalid ISIN check digit.
Keine abgeschlossenen Kerzen|No completed candles
Kursquelle nicht verfügbar / Symbol nicht zugänglich|Price feed unavailable or symbol inaccessible
Anbieterlimit|Provider limit
Anbieterfehler HTTP|Provider error HTTP
Unternehmenskontext · kein Regelfilter|Company context · no rule filter
Kontaktadresse für SEC EDGAR fehlt oder Basiswert nicht abgedeckt|SEC EDGAR contact address missing or underlying not covered
SEC EDGAR nicht erreichbar|SEC EDGAR unavailable
Zeit laut Feed|Feed timestamp
Modell nicht erreichbar oder Antwort unbrauchbar.|Model unavailable or response unusable.
Gegenprüfung nicht verfügbar.|Second review unavailable.
Der zuletzt für das Setup geprüfte Kurs von|The last price checked for this setup was
liegt über dem Durchschnitt der vorigen Kerzen|above the average of the previous candles
liegt unter dem Durchschnitt der vorigen Kerzen|below the average of the previous candles
liegt auf dem Durchschnitt der vorigen Kerzen|equal to the average of the previous candles
bezeichnet hier die Richtung der Intraday-Idee. Eine Trefferwahrscheinlichkeit für den Schein wurde daraus nicht ermittelt.|is the direction of the intraday setup. The rule does not estimate the warrant's probability of success.
Die Strategie hätte den bestehenden|The strategy would have closed the existing
hier geschlossen.|.
Beim letzten 5-Minuten-Ende stand|At the last 5-minute close,
braucht das Board|the board needs
Für einen|For a
mindestens|at least
höchstens|at most
am Ende eines 5-Minuten-Blocks.|at a 5-minute close.
Auch die letzten Kursbewegungen passen noch nicht zum|Recent price moves do not yet support the
Das Handelsvolumen reicht für diese Einstellung noch nicht.|Volume does not yet meet this setting.
Die App prüft den Kurs am Ende des nächsten 5-Minuten-Blocks erneut.|The app will check the price again at the next 5-minute close.
Hier hätte ich erst weiter zugeschaut. Das Setup galt bis|The strategy would have kept watching here. The setup was valid until
Jetzt nur schauen. Noch keinen|Watch for now. Wait before looking for a
suchen. Das Board prüft selbst bis|. The board keeps checking until
Das Einstiegsfenster ist beendet.|The entry window has ended.
Diesen Einstieg auslassen. Ein neuer Vorschlag braucht ein neues Setup.|Skip this entry. A new idea requires a new setup.
Falls du eine Position hältst, prüfe das Schließen in TR.|If you hold a position, review the exit in TR.
stand am Ende eines 5-Minuten-Blocks bei|closed the 5-minute candle at
Damit hat die Aktie die Marke|The stock crossed the
nach oben erreicht.|level upward.
nach unten erreicht.|level downward.
Der Trend passt dazu|The trend supports the direction
und das Handelsvolumen reicht aus|and volume is sufficient
Hier hätte die Strategie einen|The strategy would have checked a
geprüft.|.
Falls du den Intraday-Ausbruch handeln willst, kannst du einen|If you choose to trade the intraday breakout, check a
in TR prüfen. Achte auf Handelbarkeit und Geld-Brief-Spanne.|in TR. Check tradability and the bid–ask spread.
Der Einstieg liegt zurück. Wenn du bereits eine Position hältst, verfolge Ziel, Stop und Zeitlimit.|The entry is in the past. If you already hold a position, track the target, stop and time limit.
die Stop-Marke|touches the stop level at
erreicht oder das Zeitlimit um|or the time limit at
abläuft. Der erste Treffer zählt.|expires. The first event takes precedence.
Abstand zur Ausbruchsmarke in Signalrichtung|Distance to breakout level in setup direction
Markt · QQQ seit Eröffnung|Market · QQQ since the open
Eröffnungskurs|Opening price
Branchenvergleich seit Eröffnung|Sector comparison since the open
Gleichgewicht|Equal weighting
ohne passende Peers|no matching peers
Volumen dieser 5-Minuten-Kerze|Volume in this 5-minute candle
Median derselben Uhrzeit aus|median at the same time across
früheren Sitzungen|earlier sessions
Ein Strich steht für fehlende Vergleichsdaten. QQQ und Branche beeinflussen die Freigabe für neue Einstiege. Das Volumen zur Tageszeit ist hier Beobachtung.|A dash means comparison data is missing. QQQ and the sector affect entry eligibility. Time-of-day volume is shown for context.
Erstes Ausstiegsereignis|First exit event
Die Kerzenzeit bestätigt das Ereignis. Die genaue Sekunde ist aus OHLC nicht ableitbar.|The candle confirms the event. OHLC data cannot establish the exact second.
Einstiegszeitpunkt liegt zurück.|The entry is in the past.
Einstieg bis|Entry by
Bestehende Position prüfen und gegebenenfalls schließen.|Review any open position and close it if appropriate.
Letzter für den Einstieg ausgewerteter Schluss|Last close evaluated for entry
ATR bei Beobachtung|ATR when added to watch
Ausstieg beim ersten Ziel, Stop oder Zeitlimit.|Exit at the first target, stop or time-limit event.
Die Niveaus beziehen sich auf|These levels refer to
Hier kannst du den tatsächlich gesehenen Geld- und Briefkurs für deinen simulierten Handel speichern. Es wird keine Order ausgeführt.|Save the bid and ask you observed for a simulated trade. No order is placed.
Earnings-Zeitstand bei|Point-in-time earnings coverage for
Einstiegen damals im Board belegt und bei|entries recorded by the board and
per öffentlichem Archiv rekonstruierbar.|reconstructable from public archives.
Wesentliche Meldungen bei|Material announcements for
Einstiegen damals im Board erfasst und bei|entries recorded by the board and
per öffentlichem Archiv belegbar. Die Kontextvarianten bleiben experimentell.|verifiable through public archives. Context variants remain experimental.
Einstiegen war der SEC-Abruf innerhalb der letzten 15 Minuten erfolgreich. Für diese Gegenüberstellung müssen außerdem der Earnings-Zeitstand, QQQ und ein Branchenvergleich vorliegen.|entries had a successful SEC fetch in the previous 15 minutes. Comparison also requires earnings coverage, QQQ and sector data.
Thesen ohne Timing-Kerzen. Euro-Performance nur im Paper-Journal.|setups without timing candles. EUR results are in the paper journal.
und NVDA|and NVDA
Eine Kurslücke über Nacht kann den Ausstieg am geplanten Stop verhindern.|An overnight gap may prevent an exit at the planned stop.
Trend bestätigt|Trend confirmed
Aktueller Aktienkurs fehlt / Sitzung geschlossen|Current stock price unavailable / session closed
Signal liegt vor dem Serverstart|Signal predates server start
Aktienkurs in der Nähe der Eröffnungsspanne|Stock price near the opening range
5-Minuten-Schluss, Trend und konfigurierte Filter bestätigt|5-minute close, trend and configured filters confirmed
Markt und Branche zeigen keinen gemessenen Gegenwind|No headwind observed in market and sector data
Einstieg vorübergehend gesperrt|Entry temporarily blocked
Einstiegsfilter wieder frei|Entry filter cleared
Einstiegsfenster abgelaufen|Entry window expired
Mehrdeutig: Ziel und Stop in derselben Kerze|Ambiguous: target and stop touched in the same candle
Mehrdeutig: Kerze zum Zeitlimit fehlt|Ambiguous: time-limit candle is missing
Mehrdeutig: Datenlücke nach Einstieg|Ambiguous: data gap after entry
Der Vergleich ist mit der laufenden Serverversion noch nicht verfügbar. Ein Neustart des Trading-Board-Servers lädt die aktuelle Auswertung.|This server version does not yet provide the comparison. Restart the Trading Board server to load the current analysis.
Ausführung frühestens zur ersten Folgekerzen-Eröffnung, zusätzlich mit fünf Minuten Verzögerung für den Wechsel zu TR.|Earliest simulated fill is the next candle open. A five-minute delay also models switching to TR.
Spalten in Prozent der Aktie, Drawdown in Prozentpunkten der kumulierten Signalreihe.|Columns use percentages of the stock. Drawdown is in percentage points of the cumulative signal series.
Zeitgerechte News-Abdeckung bei|Point-in-time news coverage for
Diese Tabelle enthält Aktienbewegungen. Euro-Ergebnisse zu einzelnen Optionsscheinen stehen getrennt im Paper-Trading, sobald beide beobachteten Quotes gespeichert sind.|This table reports stock moves. EUR warrant results appear separately in Paper Trading after both observed quotes are saved.
Offiziellen HTTPS-Quelllink angeben.|Enter an official HTTPS source link.
Terminart prüfen.|Check the event type.
Veröffentlichungszeit liegt in der Zukunft.|The publication timestamp is in the future.
Titel und Quelle prüfen.|Check the title and source.
Dieser Paper-Quote ist bereits gespeichert.|This paper quote is already saved.
Der Ausstiegsquote muss nach dem Paper-Einstieg beobachtet worden sein.|The exit quote must have been observed after the paper entry.
Ein Paper-Einstieg benötigt ein gültiges Signal und einen danach beobachteten Quote.|A paper entry requires a valid signal and a quote observed afterwards.
Eine ganze Stückzahl eingeben.|Enter a whole number of units.
Basiswert und Call-/Put-Richtung des Scheins in TR prüfen.|Verify the warrant's underlying and call/put direction in TR.
Quote muss innerhalb der letzten fünf Minuten beobachtet worden sein.|The quote must have been observed within the last five minutes.
Quelle des tatsächlich gesehenen Quotes angeben.|Enter the source of the quote you actually observed.
ISIN und Aktion prüfen.|Check the ISIN and action.
Ungültige ISIN-Prüfziffer.|Invalid ISIN check digit.
Nur ein aktuell bestätigtes Setup kann übernommen werden.|Only a currently confirmed setup can be recorded.
Instrument und Währung für die Ausführung prüfen.|Check the instrument and execution currency.
Einstieg ist bereits markiert.|An entry is already marked.
Unbekannte Aktie.|Unknown stock.
Mindestens ein unterstütztes Nasdaq-Symbol wählen.|Select at least one supported Nasdaq symbol.
Mindestens einen unterstützten Basiswert wählen.|Select at least one supported underlying.
WKN-Format ungültig.|Invalid WKN format.
Emittent, Basiswert, Währungen und klassischen Optionsschein prüfen.|Check the issuer, underlying, currencies and standard warrant type.
Auszahlungsart ungültig.|Invalid settlement type.
Gleiche Währung erfordert USD als Produktwährung.|Same-currency settlement requires USD as the product currency.
Die unterstützte Währungsumrechnung lautet USD nach EUR.|The supported currency conversion is USD to EUR.
Handelstag oder TR-Bestätigungsdatum ungültig.|Invalid trading day or TR verification date.
Emittentenlink muss eine HTTPS-Adresse sein.|The issuer link must use HTTPS.
ISIN ist in der Produktliste nicht vorhanden.|The ISIN is missing from the product list.
Vertragsdaten dieser ISIN sind unveränderlich. Eintrag löschen und neu anlegen.|The contract terms of this ISIN cannot be changed. Delete the entry and add it again.
Geldkurs, Briefkurs oder Beobachtungszeit unplausibel.|Invalid bid, ask or observation timestamp.
Für diese ISIN und Beobachtungszeit wurde bereits ein anderer Quote gespeichert.|A different quote is already saved for this ISIN and observation timestamp.
CSV-Spalten stimmen nicht mit der Exportvorlage überein.|CSV columns do not match the export template.
Unbekannte Aktion.|Unknown action.
Ungültige oder mehrdeutige Zeit in Europe/Berlin.|Invalid or ambiguous time in Europe/Berlin.
Société Générale wird abgefragt …|Fetching data from Société Générale …
Datenquelle nicht erreichbar|Data source unavailable
Basiswert von dieser Datenquelle nicht abgedeckt|This source does not cover the underlying
Basispreissuche benötigt einen USD-Basiswertkurs|Strike search requires a USD underlying price
Gemerkt|Saved
Merken|Save
Neu suchen|Search again
Twelve Data · Tageskerze|Twelve Data · daily candle
vollständige 5-Minuten-Sitzung|complete 5-minute session
5 Minuten|5 minutes
US-Teilfeed|US partial feed
Kerze|candle
Einstiegen|entries
steigend|rising
fallend|falling
Replay und zugehöriges Demo-Journal zurücksetzen?|Reset the replay and its demo journal?
aus der persönlichen Produktliste entfernen? Historische Quotes bleiben für das Journal gespeichert.|remove from your personal product list? Historical quotes remain saved for the journal.
Produkt gelöscht.|Product removed.
TR-Bestätigung aktualisiert.|TR verification updated.
Zwischenablage nicht verfügbar. Kennung manuell markieren.|Clipboard unavailable. Select and copy the identifier manually.
Optionsschein gemerkt · TR-Verfügbarkeit in der App prüfen.|Warrant saved · check availability in the TR app.
brutto je Stück|gross per unit
Nasdaq-100-Auswahl · Universum|Nasdaq-100 stock universe
Regelparameter|Rule parameters
Optionsscheine werden gesucht …|Searching for warrants …
In TR suchen:|Search in TR:
Prüfe die Knock-out-Schwelle und ihren Abstand zum aktuellen Aktienkurs. An dieser Schwelle kann der Schein sofort enden.|Check the knockout barrier and its distance from the current stock price. The product can terminate immediately at that barrier.
Prüfe den Tagesfaktor. Beispiel: Ein 3×-Faktor bezieht sich auf die Tagesbewegung. Über mehrere Tage kann das Ergebnis davon abweichen.|Check the daily factor. For example, a 3× factor applies to the daily move. The result can differ over several days.
Suchhinweis für TR · automatische ISIN-Treffer gibt es hier für Warrants.|TR search hint · automatic ISIN results are available for warrants.
Basiswert außerhalb der Abdeckung|Underlying outside coverage
keine Treffer|No matches
Abruf ausgefallen|Fetch failed
Treffer|Matches
Anfrage zu groß oder ungültig.|Request too large or invalid.
JSON-Objekt erwartet.|A JSON object is required.
Pflichtfelder oder Datenformat prüfen.|Check the required fields or data format.
Lokale JSON-Anfrage erforderlich.|A local JSON request is required.
Anmeldung am Trading-Board erforderlich.|Trading Board sign-in required.
Adresse aus der Startausgabe verwenden.|Use the address displayed when the board starts.
Seite nicht gefunden.|Page not found.
Schlechtester Trade|Worst trade
Kein beobachtbarer Kurs im Zeitfenster|No observable price in the entry window
Position wäre bereits beendet gewesen|The position would already have closed
Eröffnung bereits außerhalb von Ziel und Stop|Opening price already outside the target–stop range
Einstieg nach Nachrichtenpause|Entry after news pause
Nachrichtenpause|News pause
Ausstieg wegen Datenlücke unbekannt|Exit unknown due to missing data
Geld-Brief-Paar ungültig|Invalid bid–ask pair
Quote-Zeit liegt in der Zukunft|Quote time is in the future
Datenlücke nach Einstieg|Data gap after entry
Twelve Data: Zugriff oder Instrument-Metadaten prüfen.|Twelve Data: check access or instrument metadata.
Keine abgeschlossenen regulären Kerzen.|No completed regular-session candles.
Unternehmenskontext. Die aktive Chartregel bleibt davon unabhängig.|Company context. The active chart rule is independent.
Ollama benötigt eine lokale HTTP-Adresse.|Ollama requires a local HTTP address.
Ausführung frühestens|Earliest execution
Einstieg bei|Entry at
Synthetisches Beispiel|Synthetic example
Kein Quote|No quote
Kurs und Spread in TR prüfen|Check price and spread in TR
Demo-Kennung|Demo identifier
Strike · Laufzeit|Strike · expiry
Sofortige Kostendifferenz|Immediate cost difference
Abstand zum Referenzkurs|distance to reference price
Tage im gewählten Laufzeitfenster.|days within the selected expiry range.
Vergleichbare Geld-Brief-Spanne|Comparable bid–ask spread
Frischer Kurs und persönlich in TR bestätigt|Fresh quote and personally confirmed in Trade Republic
Frischer Kurs, Handelbarkeit in TR prüfen|Fresh quote, verify availability in Trade Republic
Persönlich in TR bestätigt, Kosten unklar|Personally confirmed in Trade Republic, costs unclear
Quote veraltet|Quote is stale
vom Brief.|of the ask.
Die Mindestlaufzeit muss innerhalb des gewählten Laufzeitfensters liegen.|The minimum expiry must be within the selected expiry range.
Beobachtete Spreadbelastung|Observed spread cost
Brutto je Stück aus innerem Wert × Bezugsverhältnis × angenommenem EUR/USD-Umrechnungsfaktor in EUR je USD.|Gross per unit equals intrinsic value × conversion ratio × assumed EUR per USD.
Euro-Auszahlung erfordert bestätigte Standardbedingungen mit USD→EUR-Umrechnung.|EUR payout requires verified standard USD-to-EUR conversion terms.
Maximaler Spread|Maximum spread
Position beendet|Position closed
Ausgelöst|Triggered
Invalidiert|Invalidated
Zeithorizont|Time horizon
Zeithorizont erreicht|Time horizon reached
Aktive Signale|Active signals
Alter des Signals|Signal age
Preis fehlt|Price unavailable
Zu wenig Daten|Insufficient data
15 Minuten|15 minutes
US-Arbeitsmarkt|US employment
Volumen|Volume
Gleich|Unchanged
gleich|unchanged
aktuellen|current
Termin|Event
Uhrzeit|Time
Handelsbeginn|Market open
Handelsende|Trading ends
Abstand|Distance
Nachrichten|News
Änderungen|Changes
Tageskerze|Daily candle
Intraday-Beispiel mit Qwen|Intraday example with Qwen
Einstieg liegt zurück|Entry window has passed
AAPL · Demo mit fiktiven Kursen und beispielhafter Qwen-Antwort.|AAPL · Demo with fictional prices and a sample Qwen response.
Apple steht bei|Apple is at
Das Board wartet auf einen 5-Minuten-Schluss bei mindestens|The board is waiting for a 5-minute candle to close at or above
Apple liegt über dem Durchschnitt der letzten 5-Minuten-Kerzen.|Apple is above the average of the recent 5-minute candles.
Der letzte Kerzenschluss liegt noch unter der Einstiegsmarke.|The last candle close is still below the entry trigger.
Der nächste abgeschlossene 5-Minuten-Block.|The next completed 5-minute candle.
Was tun?|What should you do?
Jetzt abwarten. Wenn eine 5-Minuten-Kerze bei mindestens|Wait for now. If a 5-minute candle closes at or above
USD schließt und das Board den Einstieg bestätigt, kannst du einen Call in TR prüfen.|USD and the board confirms the entry, you can review a call in Trade Republic.
Füge die ISIN deines Optionsscheins aus Trade Republic ein.|Paste the ISIN of your warrant from Trade Republic.
Eigene Instrumente beobachten|Watch your own instruments
Füge eine ISIN aus Trade Republic hinzu und wähle den Basiswert. Das Board scannt dessen Kurs und zeigt passende Signale. Der Kurs des Derivats wird hier nicht live abgerufen.|Add an ISIN from Trade Republic and select the underlying. The board scans the underlying price and shows matching signals. The derivative price is not fetched live here.
Bitte wählen|Select an option
ISIN beobachten|Watch ISIN
Beobachtung entfernen|Remove from watchlist
Kein aktuelles Signal in dieser Richtung|No current signal in this direction
Neue ISIN hinzufügen|Add a new ISIN
Swing-Scanner|Swing scanner
Welche Swing-Ideen sind bereit?|Which swing ideas are ready?
Aktuelle Handelssignale|Current trade signals
Aktuelle Signale nicht verfügbar.|Current signals are unavailable.
Aktuell kein Swing-Einstieg.|No swing entry at the moment.
Warte auf ein gültiges Signal.|Wait for a valid signal.
Prüfe zuerst, welcher Optionsschein passt.|Check which warrant fits the setup first.
Schein prüfen|Review warrant
Alle Alarme|All alerts
Vorsprung gegenüber QQQ|Relative performance versus QQQ
Einstieg prüfen|Review entry
Ausstieg prüfen|Review exit
Auslassen|Skip
Geplante Haltedauer|Planned holding period
Nächste Prüfung|Next review
Einstiegsfenster spätestens bis|Entry window closes no later than
Fünftagesmomentum stützt die Richtung nicht|Five-day momentum does not support the direction
Fünftagesmomentum stützt die Richtung|Five-day momentum supports the direction
Vor dem nächsten bekannten Termin aussteigen|Exit before the next known event
Positiv für die Idee|Supports the idea
Negativ für die Idee|Works against the idea
Haltedauer im Testzeitraum|Holding period in the test window
Ranking im Testzeitraum|Ranking in the test window
Pro Tag steht die Auswahl vor der Folgesitzung fest.|Each day's pick is fixed before the next trading session.
Bisheriges Ranking|Previous ranking
Neues Ranking|New ranking
ohne ausreichende Einstiegskurse|without sufficient entry data
Swing-Paper-Journal · Ergebnisse je ISIN|Swing paper journal · results by ISIN
Erfasster Brief beim Einstieg und Geld beim Ausstieg inklusive Gebühren.|Recorded ask at entry and bid at exit, including fees.
Noch keine Swing-Paper-Einstiege erfasst.|No swing paper entries recorded yet.
Kein Optionsschein mit belegten Vertragsdaten im Suchbereich gefunden.|No warrant with documented terms found within the search filters.
Kein Kandidat mit frischem Geld- und Briefkurs und handelbarer Stückzahl im Budget.|No candidate with a fresh bid and ask and an affordable whole-unit quantity.
Kein Kandidat mit ausreichend belegtem Spielraum nach Kosten.|No candidate with enough documented headroom after costs.
Termine der nächsten 14 Tage|Events over the next 14 days
Fed-Pressekonferenz|Fed press conference
Belegte BLS-Archivtermine verfügbar|Sourced BLS calendar snapshots available
US-Arbeitsmarktbericht|US employment report
US-Verbraucherpreisindex|US consumer price index
US-Erzeugerpreisindex|US producer price index
Geplant|Scheduled
Gespeicherte Swing-Entscheidungen und historische Signale.|Saved swing decisions and historical signals.
Swing-Entscheidungen|Swing decisions
Historische Signaljournale|Historical signal journals
Produktprüfung|Product review
Einstieg zum Brief|Entry at the ask
Ausstieg zum Geld|Exit at the bid
Noch keine Swing-Entscheidungen gespeichert.|No swing decisions recorded yet.
Swing-Journal wird geladen …|Loading swing journal …
Neuere Einträge|Newer entries
Einstieg gesperrt · Earnings-Abdeckung fehlt|Entry blocked · earnings calendar coverage is missing
Kein erfolgreicher Nachrichtenabruf für diese Aktie belegt|No successful news fetch recorded for this stock
Letzter belegter Nachrichtenabruf|Last successful news fetch on record
SEC-Abruf fehlt.|No successful SEC fetch on record.
Ältere Einträge|Older entries
Ungültige Journalseite.|Invalid journal page.
Keine belegten Termine im Kalenderfenster.|No confirmed events in this calendar window.
Konkrete Optionsscheine und Kosten|Warrant candidates and costs
Indikatoren, Nachrichten und Termine|Indicators, news and calendar
Geprüfte Optionsscheine|Reviewed warrants
Passende gespeicherte Optionsscheine|Matching saved warrants
Noch kein passender Optionsschein gespeichert. Öffne Derivate bei Trade Republic für die Produktsuche.|No matching warrant saved. Open Derivatives on Trade Republic to search.
Eigene Scheine mit Vertragsdaten und beobachteten Kursen kannst du in der Produktliste hinterlegen.|You can add your own warrants, their contract terms and observed quotes to the product list.
Vergleichbare Geld-Brief-Spanne|Comparable bid–ask spread
Basispreis und Restlaufzeit im Suchfilter|Strike and remaining term match the search filters
Prüfung am dritten Handelstag|Review on the third trading day
Stop oder Ziel können den Trade früher beenden.|The stop or target may close the trade earlier.
NASDAQ-Kürzel|NASDAQ ticker
Setup erkannt|Setup detected
Letzte ausgewertete Kerze|Last candle evaluated
Letzte Kerze für dieses Setup|Last candle used for this setup
Neueste geladene Marktkerze|Latest market candle received
Automatisch aktualisieren|Auto-refresh
10 Sekunden|10 seconds
30 Sekunden|30 seconds
60 Sekunden|60 seconds
z. B. NBIS|e.g. NBIS
ISIN oder WKN hinzufügen|Add an ISIN or WKN
Knock-out-Schwelle in USD|Knock-out barrier in USD
Tagesfaktor|Daily leverage factor
Knock-out-Schwelle anhand der Produktbedingungen prüfen|Verify the knock-out barrier against the product terms
Tageskurs hat die eingetragene Knock-out-Schwelle erreicht oder überschritten|Daily price reached or crossed the entered knock-out barrier
Knock-out-Schwelle liegt vor oder auf dem geplanten Aktien-Stop|Knock-out barrier can be hit at or before the planned stock stop
Vereinfachtes Faktormodell erreicht seine Gültigkeitsgrenze|Simplified leverage model has reached its validity limit
Historischer Tagespfad · Modell ohne Kosten und Anpassungsschwellen|Historical daily path · model excludes costs and reset barriers
Knock-out-Schwelle oder Tageskurs fehlt|Knock-out barrier or daily price missing
Tagesfaktor oder ausreichender Tageskursverlauf fehlt|Daily factor or sufficient daily price history missing
Abstand zur Schwelle|Distance to barrier
im Modell|in the model
WKN suchen|Look up WKN
Eine WKN hat sechs Zeichen.|A WKN has six characters.
Produkt gefunden. Prüfe die Angaben und klicke auf ISIN beobachten.|Product found. Review the details and click Watch ISIN.
Berechnete deutsche ISIN. Prüfe sie in Trade Republic und füge die bestätigte ISIN ein.|Calculated German ISIN. Verify it in Trade Republic and paste the confirmed ISIN.
Aktuell kein bestätigter Einstieg.|No confirmed entry right now.
Einstiegsmarke erreicht|Entry level reached
Beobachtungsideen erscheinen, sobald ausreichend aktuelle Tagesdaten eine Richtung ergeben.|Watch ideas appear when current daily data supports a direction.
Letzter Kurs:|Latest price:
Nächste Kursprüfung|Next price check
Der aktuelle 5-Minuten-Kurs fehlt.|The current five-minute price is missing.
In TR suchen|Search in Trade Republic
Trade Republic öffnen|Open Trade Republic
Produkt beim Emittenten|View product on the issuer site
Kein passender Optionsschein in TR bestätigt.|No matching warrant confirmed in Trade Republic.
Die Produktsuche war teilweise nicht erreichbar.|Some parts of the product search were unavailable.
Alle gescannten Aktien und Positionen|All scanned stocks and positions
Aktien mit aktuellen, auswertbaren Tagesdaten|stocks with current, usable daily data
Daten fehlen|Data missing
Daten veraltet|Data outdated
`.trim().split('\n').map(row=>row.split('|')));
