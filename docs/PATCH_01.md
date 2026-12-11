# Patch 01 – Spoločné API kontrakty

## Cieľ a rozsah

Technický základ pre zadanie 1, nie samostatná funkčná požiadavka. Vychádza zo spoločných konvencií `Zadanie 1 .../API.md`, zo zoznamu 37 verejných trás v `ENDPOINTY.md` a z pravidiel komunikácie v `ARCHITEKTURA.md`. Pôvodné zadania sa nemenia. Práca pokračuje vo vlastnej vetve `zadanie-1-filek`.

| Súbor | Úloha |
| --- | --- |
| `shared/api.py` | Bearer autentifikácia, identita požiadavky, kontrola vlastníka, jednotné chyby |
| `shared/contracts.py` | Stránkovanie (schémy, nie DB dotazy), UTC, peňažné reťazce, základ 202 |
| `shared/routing.py` | Presná verejná allowlist mapa 37 operácií podľa špecifikácie |
| `shared/gateway.py` | Overené požiadavky smeruje na vlastníka trasy, zachová query, telo a vybrané hlavičky |
| `shared/storage.py` | PostgreSQL transakčné primitíva: idempotencia 24 h, outbox, inbox |
| `shared/messaging.py` | Obálka správy a potvrdené publikovanie RabbitMQ |
| `tests/test_contracts.py` | Lokálne testy a mock transport |
| `tests/smoke_gateway.py`, `tests/smoke_storage.py` | Reálne Docker smoke testy |

## Rozhodnutia a hranice

- V tejto lokálnej fáze je autentifikácia zámerne jednoduchá: jeden používateľ a náhodný Bearer token z `.env`. Prázdny token odmieta verejné API. Identita sa nepreberá z klientom dodanej hlavičky. Doménové služby overujú rovnaký token; kontrolu vlastníctva musia jednotlivé endpointy uplatniť pri čítaní a zápise. Nejde o plnohodnotný systém používateľov ani produkčnú bezpečnosť. Interné volania, servisné identity a HTTPS mimo lokálnej siete sa doplnia pri ich prvom použití. Interné trasy gateway nesmeruje.
- Gateway má allowlist a proxy, ale doménové endpointy zatiaľ neexistujú. Platný token na známu trasu preto momentálne dostane 404 od cieľovej služby. Swagger zatiaľ zobrazuje iba infraštruktúrne endpointy; doménové schémy sa pridajú spolu s implementáciou. Proxy zatiaľ bufferuje telo požiadavky aj odpovede; limity a streamovanie súborov rieši Patch 02. Nepoužívať ako verejný produkčný server.
- Idempotencia je PostgreSQL helper, nie automatický middleware. Volajúci odovzdá identitu, operáciu (vrátane relevantného ID zdroja), kľúč a normalizovaný payload. Callback uloží doménovú úlohu a outbox do tej istej transakcie bez vlastného commitu; opakovanie vráti pôvodný výsledok. Konflikt vráti 409. `ensure_tables` je explicitný bootstrap, nie migračný systém. Tabuľky sa zatiaľ nezavádzajú pri štarte aplikácií.
- Outbox/inbox helpery fungujú v rámci transakcie. Relay potvrdí publikovanie pred označením odoslania; možný replay znamená nutnosť deduplikácie. Doménové fronty, workery, retry politika, deduplikácia podľa ID vykonania a migrácie prídu s doménovými patchmi. Payloady jednotlivých udalostí ešte nie sú navrhnuté. Žiadne API kľúče ani binárne dáta v správe.
- Pravidlá stránkovania a cien sú základné schémy; reálne kurzory, agregácie a cenotvorba patria službám. OpenAPI kontrakty budeme dopĺňať po jednotlivých endpointoch.

## Spustenie a overenie

V koreňovom priečinku repozitára aktivuj existujúce prostredie:

```bash
source .venv/bin/activate
python -m pytest -q
```

V existujúcom `.env` zachovaj pôvodné heslá databázy a brokera. Nasledujúci príkaz doplní náhodný token, iba ak zatiaľ nie je nastavený:

```bash
python - <<'PY'
from pathlib import Path
import secrets
p = Path('.env')
if not p.exists():
    p.write_text(Path('.env.example').read_text())
lines = p.read_text().splitlines()
if not any(line.startswith('EVALVO_ACCESS_TOKEN=') and line.split('=', 1)[1].strip() for line in lines):
    lines = [line for line in lines if not line.startswith('EVALVO_ACCESS_TOKEN=')]
    lines.append('EVALVO_ACCESS_TOKEN=' + secrets.token_hex(32))
if not any(line.startswith('EVALVO_ACTOR_ID=') for line in lines):
    lines.append('EVALVO_ACTOR_ID=local-user')
p.write_text('\n'.join(lines) + '\n')
PY
```

```bash
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 240
python tests/smoke_compose.py
docker compose exec -T gateway python - < tests/smoke_gateway.py
docker compose exec -T model-service python - < tests/smoke_storage.py
```

Test úložiska používa izolovanú testovaciu DB schému, ktorú rollbackne, a dočasnú RabbitMQ frontu s vlastným exchange. Nevkladá reálnu doménovú úlohu. Nevypisuj `.env`, heslá ani token. Nemazať existujúce volumes.

## Výsledok a ďalší krok

Patch 01 nepridáva funkčné doménové endpointy a sám osebe neplní FR-001 až FR-025. Lokálne testy overujú spoločné pravidlá; reálnu infraštruktúru treba overiť na vývojovom počítači/CI. Patch 02 (File Service) bude prvá doménová implementácia; pred písaním kódu si prejdeme požiadavky, schému dát, validáciu JSON/JPG, prístupové práva, API kontrakty a testovací tok.
