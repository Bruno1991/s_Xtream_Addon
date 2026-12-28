# Plano de refatoração — s_Xtream_Addon

Padronização sem mudar comportamento (ver `docs/STANDARDS.md`). Linha de base:
17 testes verdes, `py_compile` OK, 59 arquivos .py / ~8107 linhas. Sem push.

Cada lote = 1 commit local `refactor(area): lote N` ou `style: lote N`. Testes +
`ruff` antes e depois de cada lote.

## Lotes

- [x] **Lote 1 — Tooling:** `pyproject.toml` (`[tool.ruff]` line-length 100, aspas
      duplas, isort; ignora BLE001/S110/S112) e `.editorconfig`. ruff 132→57.
- [x] **Lote 2 — Formatação mecânica:** `ruff format` (8 arquivos) + imports.
      Commit separado; hash em `.git-blame-ignore-revs`.
- [x] **Lote 3 — Nomes internos:** código de origem única, já consistente — nada
      a renomear.
- [x] **Lote 4 — Padrões de código (seguros):** removidos headers `# -*- coding -*-`
      (`UP009`), `RUF100` e `SIM`/`PIE` triviais. `%`-formatting mantido (evitar
      churn sem ganho); `except` defensivo mantido (intencional).
- [x] **Lote 5 — Estrutura de arquivos:** já é a exigida pelo Kodi; sem mudanças.
- [x] **Lote 6 — Arquivos grandes** (aprovado em 28/12/2026, só mudança de lugar):
      - `sxtream/bootstrap.py` → `bootstrap.py` (rotas), `access.py` (PIN e Kids), `playback.py`,
        `screens/catalog.py`, `screens/series.py` e `ui/cards.py`.
      - `sradio/bootstrap.py` → `bootstrap.py`, `screens.py`, `playback.py` e `cards.py`.
      - `sxtream_epg/normalizer.py` → `normalizer.py`, `channel_aliases.py` e `media_titles.py`.
      - Links `plugin://` e a API de `sxtream_epg` não mudaram.

## Para o /security-review (regras S* do ruff)

- `S608` (10) SQL montado por f-string em `sxtream_epg` — avaliar parametrização.
- `S314` (4) `xml.etree` em parsing de XMLTV — avaliar entrada não confiável.
- `S324` (1) `hashlib.md5` — é checksum de repositório (não-cripto); aceitável.
- `S104` (1) bind `0.0.0.0` no `lan_sync` — por design (descoberta na LAN); avaliar.

## Fora de escopo (não corrigir aqui)

- `except` amplo / `try/except/pass`: intencional na borda (documentado no
  STANDARDS). Só reavaliar caso a caso em código novo.
- Qualquer bug encontrado durante a refatoração é **registrado aqui** e tratado
  fora deste plano (via /debug ou tarefa própria), nunca corrigido junto.
