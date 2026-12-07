[README.md](https://github.com/user-attachments/files/35967164/README.md)
# Ocho Zorg Portaal (v0.8)

Prototype van een webportaal voor cliëntregistratie en behandelarenmatching voor Ocho Zorg B.V., gemaakt tijdens de stage HBO-ICT Software Engineering (NHL Stenden).

Het portaal werkt **alleen met fictieve gegevens** en is bedoeld voor lokaal gebruik als demonstratie, niet voor echte patiëntgegevens.

## Functies

- Drie rollen: ICT-beheerder, behandelaar en patiënt, met rolcontrole op de server
- Cliënten registreren en koppelen aan een behandelaar op taal, specialisatie en beschikbaarheid
- Weekagenda voor behandelaren (klikken of slepen) en vrije tijdsloten boeken door patiënten
- Notities en PDF-documenten met vrijgave aan de patiënt
- Wachttijdvoorstel per specialisatie; de beheerder stelt de wachttijd zelf vast
- Auditlog van inloggen en beheeracties

## Starten

1. Installeer Python 3.10 of nieuwer.
2. Windows: dubbelklik op `START_OCHO_WINDOWS.bat`. Andere systemen: `python app.py`.
3. Open http://127.0.0.1:8765 in de browser.

De demo-accounts staan in `documentatie/INLOGGEGEVENS_DEMO.txt`.

## Tests

```
python -m unittest discover -s tests -p "test_*.py" -v
```

De tests draaien automatisch bij elke push via GitHub Actions (`.github/workflows/test.yml`).

## Techniek

Python-standaardbibliotheek (`http.server`, `sqlite3`, `hashlib`, `hmac`), SQLite en een frontend in HTML en JavaScript. Geen externe pakketten nodig.

## Documentatie

Zie de map `documentatie/`: LEESMIJ, technisch ontwerp, testplan, testresultaten, beschikbaarheidsagenda en wachttijdvoorstel.

## Beperkingen

Geen HTTPS, MFA of virusscan voor documenten; sessies staan in het geheugen. Zie het technisch ontwerp voor de volledige lijst.
