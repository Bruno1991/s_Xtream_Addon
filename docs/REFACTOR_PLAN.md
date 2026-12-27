# Plano de refatoração — s_Xtream_Addon

Padronização sem mudar comportamento (ver `docs/STANDARDS.md`). Linha de base:
17 testes verdes, `py_compile` OK, 59 arquivos .py / ~8107 linhas. Sem push.

Cada lote = 1 commit local `refactor(area): lote N` ou `style: lote N`. Testes +
`ruff` antes e depois de cada lote.

## Lotes

- [ ] **Lote 1 — Tooling (sem tocar em código):** `pyproject.toml` com `[tool.ruff]`
      (line-length 100, aspas duplas, isort; ignora BLE001/S110/S112 por serem
      defensivos intencionais na borda Kodi/Xtream) e `.editorconfig`.
- [ ] **Lote 2 — Formatação mecânica:** `ruff format` + ordenação de imports
      (`ruff check --fix` só das regras de formatação/imports). Commit separado;
      hash em `.git-blame-ignore-revs`.
- [ ] **Lote 3 — Nomes internos:** revisar nomes privados/locais. Código já
      consistente (origem única); esperado mínimo/nenhum.
- [ ] **Lote 4 — Padrões de código (seguros):** f-strings (`UP031`), remover
      headers `# -*- coding -*-` (`UP009`), `RUF100` (noqa inútil) e `SIM`/`PIE`
      triviais que não mudam comportamento. `--fix` revisado arquivo a arquivo.
- [ ] **Lote 5 — Estrutura de arquivos:** estrutura já é a exigida pelo Kodi;
      conferir e, se necessário, pequenos ajustes com `git mv`. Esperado mínimo.
- [ ] **Lote 6 — Arquitetura e contratos (revisão manual, item a item):**
      - Dividir `sxtream/bootstrap.py` (868 linhas) em sub-módulos por ação de
        navegação (não mudar o contrato `plugin://`/actions).
      - Avaliar `sradio/bootstrap.py` (599) e `sxtream_epg/normalizer.py` (594).
      - **Não executar sem aprovação item a item.**

## Fora de escopo (não corrigir aqui)

- `except` amplo / `try/except/pass`: intencional na borda (documentado no
  STANDARDS). Só reavaliar caso a caso em código novo.
- Qualquer bug encontrado durante a refatoração é **registrado aqui** e tratado
  fora deste plano (via /debug ou tarefa própria), nunca corrigido junto.
