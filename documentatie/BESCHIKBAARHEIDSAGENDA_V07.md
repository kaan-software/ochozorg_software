# Beschikbaarheidsagenda v0.7

## Werkwijze
1. Meld aan als behandelaar en open **Mijn beschikbaarheid**.
2. Navigeer met de pijlen tussen de weken of klik **Vandaag**.
3. Kies boven de agenda 30, 45 of 60 minuten.
4. Klik op een kwartiertijdvak tussen 08:00 en 20:00 om een tijdslot voor te bereiden, of sleep (v0.8).
5. Controleer datum, begintijd, duur en titel in het dialoogvenster; klik **Opslaan**.
6. Nieuwe tijdsloten krijgen standaard de titel `X minuten - Beschikbaar gesteld`, waarbij X de gekozen duur is.
7. Rechts staat **Beschikbare tijden**. Dubbelklik op een titel of klik op **Bewerken** om titel, starttijd en duur aan te passen.
8. Een geboekte afspraak wordt blauw aangegeven. De titel ervan kan nog worden aangepast; datum en duur worden vergrendeld. Een onbezet tijdslot kan ook worden verwijderd.

## Technische keuzes
- Browseragenda zonder externe kalenderbibliotheek; weekweergave met 15-minutenstappen.
- Alleen de server bepaalt of een tijdslot mag worden gemaakt, aangepast of verwijderd.
- Intervalcontroles voorkomen overlappende beschikbaarheidsblokken en conflicten met bestaande afspraken. Bestaande afspraken worden voor deze controle voorlopig als 60 minuten beschouwd (te vervangen door een expliciete afspraakduur in het datamodel).
- Databasekolom `availability_slots.title` wordt bij bestaande databases automatisch toegevoegd. Oudere slots zonder titel krijgen in de interface een standaardtitel.
- API-endpoint `POST /api/availability-update` is uitsluitend beschikbaar voor de eigen behandelaar.
- De nieuwe titel is een beschrijvende weergavetekst; de daadwerkelijke afspraakduur blijft de aparte numerieke databasewaarde `duration_minutes`.

## Grenzen
Deze implementatie gebruikt lokale datum/tijd zonder expliciete tijdzone. Er is nog geen terugkerend weekrooster, tijdzoneconversie of volledige end-to-end browsertest. De demo is niet geschikt voor echte patiëntgegevens.

## Uitbreiding v0.8: slepen
- **Nieuw tijdslot slepen:** houd de muis ingedrukt op een vrij kwartier en sleep omhoog of omlaag binnen dezelfde dag. De selectie stopt bij een bezet kwartier.
  - 30, 45 of 60 minuten geselecteerd: het dialoogvenster opent met die duur.
  - Korter dan 30 minuten: het dialoogvenster opent met de gekozen standaardduur.
  - Langer: na bevestiging worden opeenvolgende tijdsloten van de gekozen duur aangemaakt; een restant dat niet in een heel tijdslot past wordt overgeslagen.
- **Verplaatsen:** sleep een niet-geboekt, toekomstig tijdslot naar een ander kwartier (ook een andere dag). De server controleert opnieuw op overlap en tijd.
- **Escape** breekt een sleepactie af. Op aanraakschermen blijft alleen de klikbediening actief.
- Er is geen nieuwe server-API nodig: slepen gebruikt `POST /api/availability` en `POST /api/availability-update`.
