# Zadanie 2 – lešenie backendu

Základná kostra služieb podľa [ARCHITEKTURA.md](../Zadanie%202%20-%20Modely%2C%20Pou%C5%BE%C3%ADvanie%2C%20Evalu%C3%A1cia%20%C3%BAlohy/ARCHITEKTURA.md).
Každá služba zatiaľ vie iba odpovedať na `/healthz`; doménové endpointy sa budú pridávať postupne.

## Služby

| Služba | Port | Zodpovednosť |
| --- | --- | --- |
| `gateway` | 8000 | Jediný vstup pre klienta, posiela `/api/v1/...` službe, ktorá endpoint vlastní. |
| `model-service` | 8001 | Katalóg, sťahovanie a knižnica modelov (FR-001 až FR-004). |
| `file-service` | 8002 | CSV s testovacími prípadmi a obrázkové prílohy. |
| `chat-service` | 8003 | Konverzácie a generovanie odpovedí. |
| `evaluation-service` | 8004 | Evaluácia jednej úlohy a porovnanie modelov. |
| `runtime-service` | 8005 | Na zariadení: hardvér, sťahovanie váh, lokálne spúšťanie modelov. |

## Spustenie (Windows)

```
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run.py
```

Gateway: http://127.0.0.1:8000/docs · stav služby: http://127.0.0.1:8001/healthz (8002, 8003…)

Testy: `.venv\Scripts\python -m pytest`

## Zjednodušenia

Bez Dockeru, databázy a brokera správ – všetky služby bežia lokálne cez `run.py`.
