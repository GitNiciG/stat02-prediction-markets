"""
Gemeinsame Funktionen für das STAT02-Projekt «Sind Prediction Markets gut kalibriert?»

Dieses Modul enthält alles, was mit der Polymarket-API zu tun hat:
- abgeschlossene Märkte laden (Gamma-API)
- Kategorie eines Marktes bestimmen
- Preis 1/7/30 Tage vor der Auflösung holen (Data-API, Preisverlauf)
- gehandeltes USD-Volumen bis 1/7/30 Tage vor der Auflösung berechnen (Data-API)
- Ergebnisse Markt für Markt in eine CSV schreiben, damit ein abgebrochener Download weiterlaufen kann

Die Notebooks importieren diese Funktionen mit `import polymarket as pm`.
So bleibt der Code in den Notebooks kurz und lesbar.
"""

import json
import os
import re
import time
from datetime import timedelta

import numpy as np
import pandas as pd
import requests

GAMMA = "https://gamma-api.polymarket.com"
DATA = "https://data-api.polymarket.com"

# Eine Session hält die Verbindung offen, statt sie für jede Anfrage neu aufzubauen.
session = requests.Session()


# ---------------------------------------------------------------------------
# 1  Anfragen an die API
# ---------------------------------------------------------------------------

def hole_json(url, params, versuche=6, pause=0.15):
    """Fragt eine URL ab und gibt die Antwort als Python-Objekt zurück.

    - Nach jeder Anfrage warten wir `pause` Sekunden, um die API nicht zu überlasten.
    - Antwortet die API mit einem Fehler (z. B. HTTP 429 = zu viele Anfragen), warten wir
      immer länger und versuchen es erneut: 5, 10, 20, 40, 80 Sekunden.
    """
    for versuch in range(versuche):
        try:
            antwort = session.get(url, params=params, timeout=60)
            if antwort.status_code == 200:
                time.sleep(pause)
                return antwort.json()
            fehler = f"HTTP {antwort.status_code}: {antwort.text[:200]}"
        except (requests.RequestException, ValueError) as e:
            fehler = str(e)
        if versuch < versuche - 1:
            time.sleep(5 * 2 ** versuch)
    raise RuntimeError(f"Anfrage an {url} {versuche}-mal fehlgeschlagen ({fehler})")


# ---------------------------------------------------------------------------
# 2  Märkte laden (Gamma-API)
# ---------------------------------------------------------------------------

def lade_maerkte(pfad, end_date_min="2024-01-01T00:00:00Z", end_date_max="2026-12-01T00:00:00Z",
                 volume_num_min=10_000, max_seiten=None):
    """Lädt alle abgeschlossenen Märkte mit geplantem Ende zwischen `end_date_min` und `end_date_max`.

    - Die Gamma-API liefert höchstens 100 Märkte pro Anfrage. Mit `next_cursor` holen wir die
      nächste Seite, bis keine mehr kommt (sog. Keyset-Pagination).
    - Jede Seite wird sofort als Tabelle an die CSV `pfad` angehängt. Der Cursor der nächsten Seite
      steht in `pfad + ".cursor"`. Bricht der Download ab, macht ein neuer Aufruf dort weiter.
      Ist die Liste vollständig, wird die Cursor-Datei gelöscht.
    - `max_seiten` begrenzt die Anzahl Seiten pro Aufruf (für den Testlauf). Der Cursor bleibt dann
      stehen, und der nächste Aufruf ohne Grenze lädt den Rest.
    - Das feste `end_date_max` sorgt dafür, dass ein späterer Download dieselben Märkte liefert,
      auch wenn Polymarket inzwischen neue Märkte abgeschlossen hat (Reproduzierbarkeit).
    """
    pfad_cursor = pfad + ".cursor"
    fertig = os.path.exists(pfad) and not os.path.exists(pfad_cursor)

    if not fertig:
        cursor = open(pfad_cursor).read().strip() if os.path.exists(pfad_cursor) else ""
        if not cursor and os.path.exists(pfad):     # CSV ohne Cursor gibt es nur bei Abbruch ganz am Anfang
            os.remove(pfad)
        params = {
            "closed": "true",
            "limit": 100,
            "end_date_min": end_date_min,
            "end_date_max": end_date_max,
            "volume_num_min": volume_num_min,
            "include_tag": "true",
        }
        seite = 0
        start = time.time()
        while max_seiten is None or seite < max_seiten:
            if cursor:
                params["after_cursor"] = cursor
            daten = hole_json(f"{GAMMA}/markets/keyset", params)
            if daten["markets"]:
                tabelle = maerkte_als_tabelle(daten["markets"])
                tabelle.to_csv(pfad, mode="a", index=False, header=not os.path.exists(pfad))
            cursor = daten.get("next_cursor") or ""
            seite += 1
            if not cursor or not daten["markets"]:          # letzte Seite erreicht
                if os.path.exists(pfad_cursor):
                    os.remove(pfad_cursor)
                fertig = True
                break
            with open(pfad_cursor, "w") as f:
                f.write(cursor)
            if seite % 200 == 0:
                print(f"  {seite * 100} Märkte in diesem Lauf geladen ({(time.time() - start) / 60:.0f} min) ...")

    df = pd.read_csv(pfad)
    for spalte in ["start", "ende"]:                # Text in Datum umwandeln (Zeitzone UTC)
        df[spalte] = pd.to_datetime(df[spalte], utc=True, format="mixed")
    df = df.drop_duplicates(subset="market_id")   # falls eine Seite nach einem Abbruch doppelt kam
    print(f"{len(df)} Märkte in {pfad}" + ("" if fertig else " (Liste noch NICHT vollständig)"))
    return df


# ---------------------------------------------------------------------------
# 3  Kategorie bestimmen
# ---------------------------------------------------------------------------

# Reihenfolge ist wichtig: die erste Kategorie mit einem Treffer gewinnt.
STICHWOERTER = {
    "Sport": ["sports", "nba", "nfl", "nhl", "mlb", "soccer", "football", "premier league", "champions league",
              "tennis", "golf", "ufc", "boxing", "f1", "formula 1", "cricket", "olympics", "world cup",
              "super bowl", "ncaa", "baseball", "basketball", "hockey", "playoffs"],
    "Krypto": ["crypto", "bitcoin", "btc", "ethereum", "eth", "solana", "xrp", "dogecoin", "memecoin",
               "airdrop", "stablecoin"],
    "Wirtschaft": ["economy", "business", "finance", "fed", "interest rates", "rate cut", "inflation", "gdp",
                   "recession", "stocks", "earnings", "ipo", "tariffs", "bankruptcy", "tech", "ai", "openai"],
    "Kultur": ["pop culture", "culture", "entertainment", "music", "movies", "oscars", "grammys", "awards",
               "celebrities", "tv", "youtube", "taylor swift"],
    "Politik": ["politics", "elections", "election", "president", "trump", "biden", "harris", "senate",
                "congress", "governor", "parliament", "prime minister", "geopolitics", "ukraine", "russia",
                "israel", "gaza", "iran", "china", "nato", "supreme court", "primary", "caucus"],
}
# \b = Wortgrenze, damit z. B. «war» nicht in «Warriors» gefunden wird
MUSTER = {kat: re.compile(r"\b(" + "|".join(map(re.escape, woerter)) + r")\b")
          for kat, woerter in STICHWOERTER.items()}


def finde_kategorie(text):
    """Gibt die erste Kategorie zurück, deren Stichwort im Text vorkommt, sonst None."""
    for kat, muster in MUSTER.items():
        if muster.search(text.lower()):
            return kat
    return None


def kategorie_eines_marktes(m):
    """Zuerst über die Tags des Marktes und seines Events, sonst über die Frage."""
    tags = list(m.get("tags") or [])
    for event in m.get("events") or []:
        tags += event.get("tags") or []
    tag_text = " | ".join(t.get("label", "") if isinstance(t, dict) else str(t) for t in tags)
    return finde_kategorie(tag_text) or finde_kategorie(m.get("question") or "") or "Andere"


# ---------------------------------------------------------------------------
# 4  Rohdaten in eine Tabelle umwandeln
# ---------------------------------------------------------------------------

def maerkte_als_tabelle(roh):
    """Eine Zeile pro Markt mit den Feldern, die wir für Filter und Analyse brauchen.

    - Einige Felder kommen als JSON-Text, z. B. '["Yes", "No"]'. json.loads macht daraus eine Liste.
    - `volumeNum` ist das Gesamtvolumen über die ganze Laufzeit und zählt Kontrakte, nicht USD.
      Wir nennen die Spalte deshalb `kontrakte_gesamt` und brauchen sie nur als Kontrolle.
    - `closedTime` ist der tatsächliche Zeitpunkt der Auflösung, `endDate` nur das geplante Ende.
    """
    zeilen = []
    for m in roh:
        outcomes = json.loads(m.get("outcomes") or "[]")
        preise = json.loads(m.get("outcomePrices") or "[]")
        tokens = json.loads(m.get("clobTokenIds") or "[]")
        zeilen.append({
            "market_id": m.get("id"),
            "condition_id": m.get("conditionId"),
            "event_id": (m.get("events") or [{}])[0].get("id"),
            "frage": m.get("question"),
            "kategorie": kategorie_eines_marktes(m),
            "ja_nein": outcomes == ["Yes", "No"],
            "schluss_yes": float(preise[0]) if len(preise) == 2 else np.nan,
            "schluss_no": float(preise[1]) if len(preise) == 2 else np.nan,
            "token_yes": tokens[0] if tokens else None,
            "kontrakte_gesamt": float(m.get("volumeNum") or 0),
            "start": m.get("startDate") or m.get("createdAt"),
            "ende": m.get("closedTime") or m.get("endDate"),
        })
    df = pd.DataFrame(zeilen)
    df["start"] = pd.to_datetime(df["start"], utc=True, format="mixed", errors="coerce")
    df["ende"] = pd.to_datetime(df["ende"], utc=True, format="mixed", errors="coerce")
    df["laufzeit_tage"] = (df["ende"] - df["start"]).dt.total_seconds() / 86400
    return df


# ---------------------------------------------------------------------------
# 5  Preise vor der Auflösung (Data-API)
# ---------------------------------------------------------------------------

def preise_vor_aufloesung(token, ende, tage_liste=(1, 7, 30), fenster_tage=5):
    """Preis des «Yes»-Anteils 1, 7 und 30 Tage vor der Auflösung, mit einer einzigen Anfrage.

    Die Data-API (`/v2/prices-history`) liefert mit `interval=max` den ganzen Preisverlauf in
    Abschnitten von 12 Stunden. Jeder Punkt hat einen Startzeitpunkt (`timestamp`) und eine Länge
    (`resolution_seconds`). Pro Stichtag nehmen wir den letzten Abschnitt, der vollständig **vor**
    dem Stichtag endet. So fliesst kein Preis nach dem Stichtag ein (kein Data Leakage).
    Liegt dieser Abschnitt mehr als `fenster_tage` vor dem Stichtag (kein Handel), setzen wir NaN.

    Hinweis: Der frühere Endpunkt `clob.polymarket.com/prices-history` ist inzwischen
    abgeschaltet (Stand 12.12.2026: HTTP 410).
    """
    daten = hole_json(f"{DATA}/v2/prices-history", {"tokenId": token, "interval": "max"})
    verlauf = [punkt for punkt in daten["data"] if punkt["resolution_seconds"] > 0]

    ergebnis = {}
    for t in tage_liste:
        stichtag = (ende - timedelta(days=t)).timestamp()
        frueheste = stichtag - fenster_tage * 86400
        passend = [punkt["price"] for punkt in verlauf
                   if punkt["timestamp"] >= frueheste
                   and punkt["timestamp"] + punkt["resolution_seconds"] <= stichtag]
        ergebnis[f"preis_t{t}"] = float(passend[-1]) if passend else np.nan
    return ergebnis


# ---------------------------------------------------------------------------
# 6  USD-Volumen vor der Auflösung (Data-API)
# ---------------------------------------------------------------------------

def volumen_vor_aufloesung(condition_id, ende, tage_liste=(1, 7, 30), max_seiten=200):
    """Gehandeltes Volumen in USD bis 1, 7 und 30 Tage vor der Auflösung.

    Jeder Trade hat eine Anzahl Kontrakte (`size`) und einen Preis (`price`).
    Bezahlt wurden size × price USD. Wir summieren das über alle Trades mit
    timestamp <= Auflösung − Tage. So enthält das Volumen keine Information aus der Zeit
    nach dem Stichtag (kein Data Leakage).

    Die API liefert 1000 Trades pro Seite, die neuesten zuerst. Ein Zeitfilter geht nur bei
    Abfragen nach Nutzer, deshalb laden wir alle Seiten eines Marktes und filtern selbst.
    Bei sehr grossen Märkten brechen wir nach `max_seiten` Seiten ab und setzen das Volumen
    auf NaN, weil die ältesten Trades dann fehlen würden.
    """
    grenzen = {t: (ende - timedelta(days=t)).timestamp() for t in tage_liste}
    usd = {t: 0.0 for t in tage_liste}
    usd_alle = 0.0
    kontrakte_alle = 0.0
    anzahl_trades = 0
    cursor = None
    vollstaendig = False

    for seite in range(max_seiten):
        params = {"condition": condition_id, "limit": 1000}
        if cursor:
            params["cursor"] = cursor
        daten = hole_json(f"{DATA}/v2/trades", params)
        for trade in daten["data"]:
            kontrakte_alle += trade["size"]
            usd_alle += trade["size"] * trade["price"]
            anzahl_trades += 1
            for t, grenze in grenzen.items():
                if trade["timestamp"] <= grenze:
                    usd[t] += trade["size"] * trade["price"]
        cursor = daten["pagination"].get("next_cursor")
        if not daten["pagination"].get("has_more") or not cursor:
            vollstaendig = True
            break

    ergebnis = {f"volumen_usd_t{t}": (usd[t] if vollstaendig else np.nan) for t in tage_liste}
    ergebnis["volumen_usd_gesamt"] = usd_alle if vollstaendig else np.nan   # nur für die EDA, nicht als Prädiktor
    ergebnis["kontrakte_trades"] = kontrakte_alle if vollstaendig else np.nan
    ergebnis["anzahl_trades"] = anzahl_trades
    ergebnis["seiten"] = seite + 1
    ergebnis["trades_vollstaendig"] = vollstaendig
    return ergebnis


# ---------------------------------------------------------------------------
# 7  Download mit Zwischenspeichern
# ---------------------------------------------------------------------------

SPALTEN_DETAILS = ["condition_id", "preis_t1", "preis_t7", "preis_t30",
                   "volumen_usd_t1", "volumen_usd_t7", "volumen_usd_t30", "volumen_usd_gesamt",
                   "kontrakte_trades", "anzahl_trades", "seiten", "trades_vollstaendig", "fehler", "sekunden"]


def lade_details(kandidaten, pfad, max_seiten=200, max_maerkte=None):
    """Holt Preise und Volumen für jeden Kandidaten und hängt jede Zeile sofort an `pfad` an.

    - Märkte, die schon ohne Fehler in der CSV stehen, werden übersprungen. Bricht der Download ab
      (Internet weg, Laptop zu), startet man die Zelle einfach neu und er läuft dort weiter.
    - Märkte mit Fehler (z. B. API länger nicht erreichbar) werden beim nächsten Lauf erneut versucht.
    - `max_maerkte` begrenzt die Anzahl Märkte insgesamt (für den Testlauf).
    """
    erledigt = set()
    if os.path.exists(pfad):
        bisher = pd.read_csv(pfad, usecols=["condition_id", "fehler"])
        erledigt = set(bisher.loc[bisher["fehler"].isna(), "condition_id"])
    offen = kandidaten[~kandidaten["condition_id"].isin(erledigt)]
    if max_maerkte is not None:
        bereits = kandidaten["condition_id"].isin(erledigt).sum()
        offen = offen.head(max(0, max_maerkte - bereits))
    print(f"{len(erledigt)} Märkte schon gespeichert, {len(offen)} werden jetzt geladen.")

    start = time.time()
    for i, zeile in enumerate(offen.itertuples(), start=1):
        details = {"condition_id": zeile.condition_id}
        t0 = time.time()
        try:
            details.update(preise_vor_aufloesung(zeile.token_yes, zeile.ende))
            details.update(volumen_vor_aufloesung(zeile.condition_id, zeile.ende, max_seiten=max_seiten))
            details["fehler"] = ""
        except Exception as e:             # Markt als fehlerhaft markieren und mit dem nächsten weitermachen
            details["fehler"] = f"{type(e).__name__}: {e}"[:200]
        details["sekunden"] = round(time.time() - t0, 1)   # Dauer für diesen Markt
        zeile_csv = pd.DataFrame([details]).reindex(columns=SPALTEN_DETAILS)   # immer dieselben Spalten
        zeile_csv.to_csv(pfad, mode="a", index=False, header=not os.path.exists(pfad))

        if i % 25 == 0 or i == len(offen):
            dauer = time.time() - start
            rest_h = (len(offen) - i) * dauer / i / 3600
            print(f"  {i}/{len(offen)} Märkte, {dauer / 60:.0f} min, {dauer / i:.1f} s pro Markt, "
                  f"noch ca. {rest_h:.1f} h  [{time.strftime('%H:%M')}]")
