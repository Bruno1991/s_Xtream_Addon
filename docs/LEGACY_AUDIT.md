# Auditoria de Código Legado — s_Xtream_Addon

Data: 2026-12-27 | Escopo: `addons/`, `scripts/`, `tests/` | Linha de base dos testes: **20 OK**

## Resultado: repositório limpo

O projeto foi recuperado do antigo `sTv`/`saile`/`srepo`/`sKodi` e **rebrandeado por
inteiro** para `sxtream` (commit `945f13b`). A auditoria confirma que não sobrou legado:

| Categoria | Verificação | Resultado |
|---|---|---|
| Marca antiga | `grep -niE '\b(stv\|saile\|srepo\|skodi)\b'` em `*.py`/`*.xml` | **0 ocorrências** (exceto `provider-name="Saile"`, autoria intencional) |
| Import/variável não usados | `ruff check` | **All checks passed** |
| Código comentado / resquícios | heurística `# def/class/import/return/...` | **0 blocos** |
| Debug logs | `print(` / `xbmc.log … DEBUG` | só saída de CLI em `scripts/` (legítima) |
| `TODO`/`FIXME` obsoletos | grep | **0** |
| Lixo versionado | `.pyc`, `build/`, `repo/`, `__pycache__`, `Thumbs.db` | **0** (já no `.gitignore`) |

Nada a remover. A limpeza mecânica/estrutural foi feita no deep-refactor
(ver `docs/REFACTOR_PLAN.md`); esta auditoria apenas confirma que o rebrand não
deixou resíduos.

> Observação: `provider-name="Saile"` nos `addon.xml` é a **autoria do desenvolvedor**
> (marca pessoal), não legado — mantido de propósito.

---

## Follow-up — 2026-12-27 (redesign dos ícones por módulo)

Após o redesign dos ícones (canais = wordmark **sTv**; módulos = glifos próprios:
repository=quebra-cabeça, core=engrenagem, epg=calendário, resource.images=moldura),
surgiu **um** item de legado. Linha de base: testes **20 OK**, `ruff` limpo.

### Lote 2 (Risco Médio) — remoção de fluxo legado
- [x] `scripts/generate-icons.py` — **removido**. Gerava o launcher do app (wordmark
  **sXtream**) e gravava em `plugin.video.sxtream/icon.png` (hoje sTv) e
  `repository.sxtream/icon.png` (hoje quebra-cabeça), ignorando core/epg/resource.images/
  sradio. Rodá-lo **regredia** os ícones aprovados. Evidência: 0 imports no código;
  referência só em `README.md`. Os ícones agora são **artefatos autorais** versionados,
  com as fontes SVG em `C:\dev\s_Design\sXtreamAddon` (fora do repo).
- [x] `README.md` — removida a linha que documentava o script.

> Se futuramente quiser um gerador reproduzível do conjunto atual (sTv + 4 glifos),
> isso é **feature nova** (portar o render dos SVGs de s_Design), não limpeza de legado.
