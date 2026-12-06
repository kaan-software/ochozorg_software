# Wachttijdvoorstel v0.8

## Doel
GGZ-aanbieders tonen een wachttijd tot intake. Het portaal helpt de beheerder met een **voorstel**; de beheerder stelt de wachttijd zelf vast. Het systeem publiceert nooit zelfstandig een wachttijd.

## Rekenregel
Per specialisatie (zorgvraag):

- **Wachtend** = cliënten met status *Nieuw* of *Wachtlijst* die nog niet aan een behandelaar gekoppeld zijn.
- **Vrije tijdsloten** = niet-geboekte tijdsloten in de komende 4 weken van beschikbare behandelaren met die specialisatie.
- **Vrij per week** = vrije tijdsloten / 4.
- **Voorstel (weken)** = wachtend / vrij per week, naar boven afgerond.

Bijzondere gevallen:
- Geen wachtenden: voorstel 0 weken.
- Wel wachtenden maar geen vrije tijdsloten: geen voorstel; het portaal meldt dat de beheerder de wachttijd handmatig bepaalt.

Voorbeeld: 3 wachtend en 6 vrije tijdsloten in 4 weken (1,5 per week) geeft 3 / 1,5 = 2 weken.

## Menselijke beslissing
1. De beheerder opent **Wachttijden**.
2. Per specialisatie staan het voorstel en de onderbouwing (aantallen).
3. Het invoerveld is vooraf gevuld met het voorstel; de beheerder kan het aanpassen (0 t/m 104 weken).
4. Na **Vaststellen** volgt een bevestiging. Wijkt de waarde af van het voorstel, dan wordt dat in de bevestiging genoemd.
5. De server slaat voorstel, vastgestelde waarde, onderbouwing, gebruiker en tijdstip op in `wait_times` en schrijft `WAITTIME_SET` in de auditlog.

## Techniek
- Tabel `wait_times(id, specialty, suggested_weeks, published_weeks, basis, set_by, created_at)`; de laatste rij per specialisatie is de geldende waarde, eerdere rijen vormen de historie.
- `GET /api/wait-times` (alleen ICT-beheerder): voorstellen, geldende waarden en de laatste 20 vaststellingen.
- `POST /api/wait-time` (alleen ICT-beheerder): `{specialty, weeks}`. Het voorstel wordt op de server opnieuw berekend en opgeslagen, zodat het niet via de browser kan worden aangepast.

## Grenzen
- De berekening gaat uit van één tijdslot per intake en houdt geen rekening met taal, no-shows of uitval.
- Met fictieve demodata is de uitkomst een voorbeeld, geen echte voorspelling.
- Publicatie op een website of aan zorgverzekeraars valt buiten dit prototype.
