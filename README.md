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
  - Gamma-API: Märkte mit Frage, Ergebnis, Volumen, Datum, Themen-Tags
  - CLOB-API: Preisverlauf pro Markt
- **Stichprobe:** abgeschlossene Ja/Nein-Märkte ab 2024 mit mindestens 10'000 USD Volumen,
  eindeutig aufgelöst, mindestens 7 Tage Laufzeit, ein Markt pro Event
- **Eine Zeile pro Markt:** Preis 7 Tage vor Auflösung, Ergebnis (0/1), Kategorie, Volumen, Laufzeit

## Methodik

1. **Explorative Datenanalyse:** Verteilungen, Kalibrierungsplot (Preis-Bins gegen tatsächliche Trefferquote)
2. **Logistische Regression (GLM):**

   `logit(P(Y = 1)) = β₀ + β₁ · logit(p)`

   Bei perfekter Kalibrierung gilt β₀ = 0 und β₁ = 1. β₁ > 1 bedeutet Favorite-Longshot-Bias.
3. **Interaktion** mit dem log-Volumen für H3
4. **Robustheitschecks:** Preis 1 bzw. 30 Tage vor Auflösung, mit und ohne Filter «ein Markt pro Event»

## Aufbau des Repos

```
├── README.md                     Projektbeschreibung (diese Datei)
├── requirements.txt              benötigte Python-Pakete
├── projekt.ipynb                 finales Notebook (folgt)
├── data/                         gespeicherte Datensätze (CSV)
└── vorarbeiten/
    └── 01_machbarkeitstest.ipynb Test, ob die Daten beschaffbar sind (nicht Teil der Abgabe)
```

## Ausführen

```bash
pip install -r requirements.txt
```

Danach das Notebook in Jupyter oder VS Code öffnen und von oben nach unten ausführen.

## Stand

| Meilenstein | Termin | Stand |
|---|---|---|
| Machbarkeitstest | 03.12.2026 | ✅ erledigt |
| Zwischenpräsentation 1: Themeneingrenzung | 10.12.2026 | 🚧 in Arbeit |
| Zwischenpräsentation 2: Explorative Datenanalyse | 17.12.2026 | ⏳ offen |
| Abgabe Video und Notebook | Januar 2027 | ⏳ offen |

## Literatur

- Cardozo, M. & Rivero-Wildemauwe, J. I. (2026). *The Favorite-Longshot Bias in Prediction Markets: Evidence from Polymarket.* arXiv:2609.12878.
- Le, N. A. (2026). *Decomposing Crowd Wisdom: Domain-Specific Calibration Dynamics in Prediction Markets.* arXiv:2602.19520.
- Snowberg, E. & Wolfers, J. (2010). Explaining the Favorite-Long Shot Bias: Is it Risk-Love or Misperceptions? *Journal of Political Economy*, 118(4), 723–746.
- Walker, A. (2026). *The Price is (Almost) Right: A Calibration Analysis of Polymarket Pricing Data.* Senior Thesis, Princeton University.
