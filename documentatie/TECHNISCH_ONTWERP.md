# Ocho Zorg — technisch ontwerp en wijzigingen v0.4

**Status:** lokaal onderwijsprototype met uitsluitend fictieve gegevens. Geen zorgproductiesysteem.

## Architectuur
Browser-frontend `index.html` -> JSON API in `app.py` -> SQLite (`demo_v03.sqlite3`).
De backend gebruikt per verzoek autorisatie en parameterbinding in SQL. Sessies zijn tijdelijk in geheugen.

## Proces
1. Admin registreert fictieve cliënt. 2. Werkvoorraad toont status. 3. Intakegegevens worden gecontroleerd.
4. `match-candidates` geeft per behandelaar criteria. 5. Admin bevestigt match; de server valideert opnieuw.
6. Afspraak krijgt cliënt, behandelaar en starttijd. 7. Status wordt bijgewerkt en de auditlog toont beheermutaties.

## Datamodel
`users` (accounts met rollen), `clients` (fictieve intakevelden), `therapists` (talen/specialisatie/beschikbaar),
`appointments` (cliënt, behandelaar, starttijd; unieke behandelaar/starttijd), `audit` (actiehistorie).
Bestaande databases worden bij opstart uitgebreid via `CREATE TABLE IF NOT EXISTS`.

## Nieuwe endpoints
- `POST /api/match-candidates` — admin; uitlegbare criteria.
- `POST /api/client-update` — admin; wijziging van taal/specialisatie verbreekt oude match.
- `POST /api/therapist-update` — admin; herbeoordeling van bestaande matches.
- `POST /api/appointments` — admin; alleen toegewezen behandelaar; dubbele starttijd verboden.

## Installeren en testen
`python app.py` opent de lokale demo op `http://127.0.0.1:8765`.
`python -m unittest -v test_integration` voert integratietests uit met een tijdelijke database.
Gebruik geen echte gegevens, draai niet publiek en installeer Python 3.10 of hoger.

## Grenzen
De huidige afsprakendetectie weigert dubbele startmomenten, maar geen overlappende intervallen.
SQLite-connecties moeten nog expliciet worden gesloten; de testuitvoer gaf ResourceWarning.
Geen productie-MFA, TLS voor externe connecties, EPD-integratie, formele AVG-beoordeling of echte intakebeslissingen.
Verifieer alle werkelijke procesregels bij de opdrachtgever. UI-acceptatie is nog niet uitgevoerd.

## Uitbreiding v0.5: rolgebonden zorgportalen

### Model
- `availability_slots(therapist_id,start_at,duration_minutes)` publiceert afzonderlijke boekbare slots.
- `appointments(client_id,therapist_id,start_at)` legt een daadwerkelijke reservering vast; UNIQUE `(therapist_id,start_at)` blokkeert dubbele reserveringen op dezelfde starttijd.
- `care_notes(client_id,therapist_id,appointment_id,title,body,shared_with_patient)` bevat interne of expliciet vrijgegeven tekst.
- `care_documents(client_id,therapist_id,title,filename,content,shared_with_patient)` bevat PDF-bytes in de lokale demo-SQLite-database.

### Server-side API
- GET `/api/care`: gefilterde rolgebonden agenda, notities, documenten en slots.
- GET `/api/document/<id>`: PDF alleen na toegangstoets op rol, patiëntrelatie en vrijgave.
- POST `/api/availability`: uitsluitend eigen behandelaar; gepubliceerd kwartierslot.
- POST `/api/availability-remove`: alleen eigen nog ongeboekt slot.
- POST `/api/book`: uitsluitend patiënt; tijdslot van gekoppelde behandelaar, toekomstige tijd en nog onbezet.
- POST `/api/care-note`: uitsluitend eigen behandelaar-patiëntrelatie; afspraak moet bij hetzelfde koppel horen.
- POST `/api/care-document`: uitsluitend eigen behandelaar-patiëntrelatie; maximaal 2 MB, `.pdf`-naam en PDF-header.

### Toegangsmatrix
| Functie | Patiënt | Behandelaar | ICT-beheerder |
|---|---|---|---|
| Eigen afspraken inzien | Ja | Ja, eigen patiënten | Bestaande beheerfunctie |
| Tijdslot publiceren | Nee | Ja | Nee |
| Vrij slot reserveren | Ja, eigen behandelaar | Nee | Nee |
| Notitie aanmaken | Nee | Ja, eigen patiënten | Nee |
| Interne notitie inzien | Nee | Ja, eigen patiënten | Niet in zorgportaal |
| Vrijgegeven notitie inzien | Ja, eigen dossier | Ja, eigen patiënten | Niet in zorgportaal |
| PDF uploaden | Nee | Ja, eigen patiënten | Nee |
| Gedeelde PDF downloaden | Ja, eigen dossier | Ja, eigen patiënten | Technisch mogelijk via autorisatie |

### Reikwijdte
Deze v0.5 is een functioneel en technisch onderwijsprototype. Inzet in echte zorg vereist onder meer een privacy impact assessment, productiegeschikt identiteits- en rechtenbeheer, beveiligde opslag, infectiescanning en operationele audit- en back-upmaatregelen.

## Uitbreiding v0.8

### Wijzigingen
- Nieuwe tabel `wait_times` (wachttijdvoorstel en vastgestelde wachttijd, met historie). Het datamodel telt nu negen tabellen.
- Nieuwe endpoints: `GET /api/wait-times` en `POST /api/wait-time` (alleen ICT-beheerder). Zie `WACHTTIJDEN_V08.md`.
- Weekagenda: slepen om tijdsloten aan te maken en te verplaatsen (frontend, `assets/availability.js`). Zie `BESCHIKBAARHEIDSAGENDA_V07.md`.
- `POST /api/logout` leest geen body meer; uitloggen werkt ook zonder JSON-body.
- Alle tabellen staan in een horizontaal scrollbaar blok (`.table-wrap`), zodat ze op een smal scherm niet buiten beeld vallen.

### Toegangsmatrix (aanvulling)
| Functie | Patiënt | Behandelaar | ICT-beheerder |
|---|---|---|---|
| Wachttijdvoorstel inzien | Nee | Nee | Ja |
| Wachttijd vaststellen | Nee | Nee | Ja |
| Tijdslot slepen/verplaatsen | Nee | Ja, eigen niet-geboekte slots | Nee |
