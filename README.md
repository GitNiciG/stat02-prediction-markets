# Sind Prediction Markets gut kalibriert?

**Projektarbeit STAT02, HS26** · Dominic Bolliger · Hochschule Luzern (HSLU), Economics & Data Science in Mobility

Auf Prediction Markets wie [Polymarket](https://polymarket.com) handeln Menschen Anteile auf künftige Ereignisse.
Ein Anteil zahlt 1 USD, wenn das Ereignis eintritt, sonst 0. Der Preis lässt sich deshalb als Wahrscheinlichkeit lesen:
Ein Preis von 0.80 USD bedeutet «80 %». Dieses Projekt prüft, ob diese Wahrscheinlichkeiten stimmen.

## Fragestellung

Bilden die Preise auf Polymarket eine Woche vor der Auflösung die tatsächlichen Eintretenswahrscheinlichkeiten
korrekt ab, oder gibt es systematische Verzerrungen?

## Hypothesen

| | Hypothese | Statistischer Test |
|---|---|---|
| **H1** | Die Marktpreise sind im Mittel gut kalibriert. | β₀ = 0 und β₁ = 1 liegen im 95-%-Konfidenzintervall |
| **H2** | Es gibt einen Favorite-Longshot-Bias: Aussenseiter treten seltener ein, als ihr Preis impliziert, Favoriten häufiger. | β₁ > 1 |
| **H3** | Die Kalibrierung hängt vom Handelsvolumen (Liquidität) ab. | Interaktion logit(p) × log(Volumen) |

H1 und H2 replizieren Befunde aus der aktuellen Literatur (siehe unten). H3 ist der eigene Beitrag:
Die Richtung des Liquiditätseffekts ist in der Literatur nicht eindeutig.

## Daten

- **Quelle:** öffentliche Polymarket-API (ohne Login oder API-Key)
  - Gamma-API: Märkte mit Frage, Ergebnis, Datum, Themen-Tags
  - Data-API (`/v2/prices-history`): Preisverlauf pro Markt
  - Data-API (`/v2/trades`): einzelne Trades, daraus das USD-Volumen
- **Stichprobe:** abgeschlossene Ja/Nein-Märkte ab 2024, eindeutig aufgelöst, mindestens 7 Tage Laufzeit,
  pro Event ein zufällig gewählter Markt, mindestens 10'000 USD Handelsvolumen bis 7 Tage vor der Auflösung
- **Eine Zeile pro Markt:** Ergebnis (0/1), Preis 1/7/30 Tage vor Auflösung, USD-Volumen bis 1/7/30 Tage vor
  Auflösung, Kategorie, Laufzeit

**Volumen ohne Data Leakage:** Das Feld `volumeNum` der Gamma-API zählt die Kontrakte über die *ganze*
Laufzeit, also auch nach dem Stichtag. Wir berechnen das Volumen deshalb selbst aus den Trades:
Summe `size × price` aller Trades mit `timestamp <= Auflösung − Tage`.

## Methodik

1. **Explorative Datenanalyse:** Verteilungen, Kalibrierungsplot (Preis-Bins gegen tatsächliche Trefferquote)
2. **Logistische Regression (GLM):**

   `logit(P(Y = 1)) = β₀ + β₁ · logit(p)`

   Bei perfekter Kalibrierung gilt β₀ = 0 und β₁ = 1. β₁ > 1 bedeutet Favorite-Longshot-Bias.
3. **Interaktion** mit dem log-Volumen für H3
4. **Robustheitschecks:** Preis 1 bzw. 30 Tage vor Auflösung, mit und ohne Filter «ein Markt pro Event»

## Aufbau des Repos

```
├── README.md                    Projektbeschreibung (diese Datei)
├── requirements.txt             benötigte Python-Pakete
├── polymarket.py                gemeinsame Funktionen für die API (von den Notebooks importiert)
├── 01_daten_download.ipynb      Märkte laden, filtern, Preise und USD-Volumen holen
├── 02_eda.ipynb                 explorative Datenanalyse und Plausibilität
├── 03_analyse.ipynb             Cox-Kalibrierungsregression, Tests H1–H3, Robustheit
├── data/
│   ├── maerkte_alle.csv         alle geladenen Märkte (gross, nicht im Repo, siehe .gitignore)
│   ├── details.csv              Preise und Volumen pro Kandidat (wird Markt für Markt ergänzt)
│   ├── datensatz.csv            fertiger Datensatz, eine Zeile pro Markt
│   └── filter_uebersicht.csv    Anzahl Märkte nach jedem Filterschritt
└── vorarbeiten/
    └── 01_machbarkeitstest.ipynb  erster Test der Datenbeschaffung (Archiv, nicht Teil der Abgabe)
```

## Reproduzieren

```bash
pip install -r requirements.txt
```

Danach die Notebooks in Jupyter oder VS Code der Reihe nach von oben nach unten ausführen:

1. **`01_daten_download.ipynb`** erstellt `data/datensatz.csv`. Die Daten liegen bereits im Repo:
   Der Download ist auf Märkte mit Ende zwischen 01.01.2024 und 01.12.2026 begrenzt und lädt deshalb auch
   später dieselben Märkte. Er dauert mehrere Stunden und speichert laufend: Bei einem Abbruch das Notebook
   einfach nochmals ausführen, es macht dort weiter. Steht `data/details.csv` schon im Repo, werden diese
   Märkte nicht neu geladen.
2. **`02_eda.ipynb`** und **`03_analyse.ipynb`** lesen nur `data/datensatz.csv` und brauchen kein Internet.

Zufällige Schritte (Auswahl eines Marktes pro Event) verwenden `random_state=42`.

## Stand

| Meilenstein | Termin | Stand |
|---|---|---|
| Machbarkeitstest | 03.12.2026 | ✅ erledigt |
| Zwischenpräsentation 1: Themeneingrenzung | 10.12.2026 | ✅ erledigt |
| Datenpipeline mit USD-Volumen ohne Data Leakage | 14.12.2026 | 🚧 in Arbeit |
| Zwischenpräsentation 2: Explorative Datenanalyse | 17.12.2026 | ⏳ offen |
| Abgabe Video und Notebook | Januar 2027 | ⏳ offen |

## Literatur

- Cardozo, M. & Rivero-Wildemauwe, J. I. (2026). *The Favorite-Longshot Bias in Prediction Markets: Evidence from Polymarket.* arXiv:2609.12878.
- Le, N. A. (2026). *Decomposing Crowd Wisdom: Domain-Specific Calibration Dynamics in Prediction Markets.* arXiv:2602.19520.
- Snowberg, E. & Wolfers, J. (2010). Explaining the Favorite-Long Shot Bias: Is it Risk-Love or Misperceptions? *Journal of Political Economy*, 118(4), 723–746.
- Walker, A. (2026). *The Price is (Almost) Right: A Calibration Analysis of Polymarket Pricing Data.* Senior Thesis, Princeton University.
