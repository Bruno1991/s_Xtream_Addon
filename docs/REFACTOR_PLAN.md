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
- [ ] **Lote 6 — Arquitetura e contratos (revisão manual, item a item):**
      - Dividir `sxtream/bootstrap.py` (868 linhas) em sub-módulos por ação de
        navegação (não mudar o contrato `plugin://`/actions).
      - Avaliar `sradio/bootstrap.py` (599) e `sxtream_epg/normalizer.py` (594).
      - **Não executar sem aprovação item a item.**

> **Lote 6 adiado:** executar só depois de validar o estado atual dentro do Kodi
> (E2E), para ter um baseline funcional antes de dividir `bootstrap.py`.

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
