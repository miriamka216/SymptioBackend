# Patch 02 – File Service (zadanie 1)

## Funkčnosť

- `POST /api/v1/files`: multipart file + purpose=training/image, HTTP 201 a metadáta.
- `GET /api/v1/files/{file_id}/content`: pôvodné bajty, správny Content-Type a inline Content-Disposition.
- `POST /internal/v1/files/resolve`: dávkové overenie metadát, účelu, vlastníctva a existencie obsahu; iba v súkromnej sieti, nie cez Gateway.
- JSON a JPEG sa ukladajú bez zmien obsahu do Docker volume; PostgreSQL uchováva metadáta a SHA-256.
- Predvolený limit jednotlivého súboru je 20 MiB (20 971 520 bajtov), cez `FILE_MAX_BYTES` nastaviteľný pre Gateway aj File Service. Multipart obálka má dodatočný limit 64 KiB. Chybové kódy: 413 FILE_TOO_LARGE, 415 UNSUPPORTED_MEDIA_TYPE, 422 INVALID_FILE; 404 FILE_NOT_FOUND pre neexistujúce alebo cudzie ID pri čítaní.
- JPEG sa skutočne dekóduje cez Pillow; štartovací bezpečnostný limit je 25 miliónov pixelov. Prijaté media types: application/json a image/jpeg.
- Celý UTF-8 JSON sa kontroluje pri nahratí: neprázdne examples/messages/content, podporované roly user/assistant/system, bloky text alebo image, aspoň user a následný text assistant v každom príklade, neprázdne texty, bez neznámych alebo duplicitných polí. Obrázok musí byť nahratý skôr, musí byť dostupný rovnakému vlastníkovi a mať purpose=image. Nepredpisujeme presnú alternáciu rolí; kompatibilitu so zvoleným modelom a metódou znovu skontroluje Training Service. Tieto doplnkové validačné pravidlá sú implementačné rozhodnutia, nie explicitné požiadavky API.md.
- Verejné trasy používajú spoločný Bearer token a vlastníka z Patch 01. Interný resolver explicitne overuje rovnaký lokálny token. Neprijíma actor_id od volajúceho, ani nevracia internú cestu či cudzie metadáta. Resolver beží iba priamo na File Service (neexponuje sa cez Gateway).

## Interný kontrakt resolvera

```json
{"file_ids": ["file_...", "file_..."], "purpose": "image"}
```

`purpose` je nepovinné (training/image), zoznam má 1 až 100 ID. Odpoveď 200 obsahuje `{"files":[...]}` v poradí vstupu, každý záznam má rovnaké verejné polia ako odpoveď uploadu. Chýbajúci/neprístupný súbor: 404 FILE_NOT_FOUND; nesprávny účel: 422 INVALID_FILE. Celá dávka zlyhá, ak jeden súbor nemožno použiť. Ide o navrhnutý interný kontrakt, ktorý môžu neskoršie patche rozšíriť.

## Spustenie

Predpoklad: hotové kroky 02.2 a 02.3 (001_create_files.sql, file_storage.py, test_file_storage.py), existujúce .env s lokálnym tokenom z Patch 01.

```bash
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 240
python tests/smoke_compose.py
docker compose exec -T gateway python - < tests/smoke_gateway.py
docker compose exec -T model-service python - < tests/smoke_storage.py
docker compose exec -T file-service python - < tests/smoke_files.py
```

File Service automaticky spúšťa existujúcu, opakovateľnú SQL migráciu pred Uvicornom a kontroluje databázovú schému aj prístup k úložisku pri readiness. Netreba vymazať volumes. Smoke test vytvára iba syntetické dáta a po skončení odstráni vlastné úspešne vytvorené záznamy/súbory. Test sa spúšťa vo File Service kvôli overeniu PostgreSQL a skutočných bajtov na volume. GitHub Actions ho spúšťa nad čistou databázou.

## Rozsah a hranice

FR-007, FR-008 a FR-022: File Service rieši prijatie, validáciu, uloženie a retrieval tréningových súborov a obrázkov. Úplné splnenie FR vyžaduje ešte reálny tréning a multimodálnu inferenciu v neskorších patchoch. Zadanie 1 neimplementuje CSV z evaluácie zadania 2.

- Upload je pred parsovaním obmedzený počtom bajtov; Gateway aj File Service môžu bufferovať maximálne povolenú multipart požiadavku v pamäti, nejde o streaming upload. Sťahovanie z File Service prechádza cez Gateway streamovane. Limity ostatných trás, rate limiting, celkové kvóty, timeouty pre pomalých klientov a produkčná ochrana sa ešte musia doplniť.
- Filesystem a PostgreSQL netvoria jednu atómovú transakciu. Pri bežnej chybe DB sa súbor vymaže; pri neistom výsledku commitu zostáva obsah, aby sa nevymazali prípadne zaregistrované bajty. Pád procesu môže zanechať osirotený súbor. Reconciliation/GC a zálohovanie sú ďalšie úlohy.
- Autentifikácia zostáva jednou konfigurovanou vývojovou identitou. Samostatné servisné identity, delegácia používateľskej identity a produkčná autorizácia zostávajú otvorené. Interný resolver nie je verejná trasa.
- Úvodná migrácia je opakovateľná, nie všeobecný verzovaný migračný systém. Neupgraduje ľubovoľnú nekompatibilnú existujúcu tabuľku. Pri budúcich zmenách schémy pridáme ďalšie migrácie.
- OpenAPI verejných súborových endpointov je na File Service; Gateway má stále generickú proxy bez verejnej doménovej Swagger schémy.
