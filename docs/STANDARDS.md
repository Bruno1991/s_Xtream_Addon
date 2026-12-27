# Padrões do projeto — s_Xtream_Addon

Convenções que todo arquivo deste repositório segue. Fonte da verdade para
pessoas e agentes. Linguagem única do código: **inglês** nos identificadores,
**pt-BR** em docstrings/comentários e textos de UI (traduções em `strings.po`).

## Estrutura de diretórios

```
addons/<id>/            um add-on do Kodi; addon.xml OBRIGATÓRIO na raiz
  default.py            entrada dos pluginsource (só ajusta sys.path e chama bootstrap)
  resources/lib/<pkg>/  código do add-on em camadas (ver ARQUITETURA.md)
  resources/settings.xml, resources/language/
  icon.png, fanart.jpg  OBRIGATÓRIOS na raiz do add-on
script.module.<x>/lib/<pkg>/   módulos compartilhados (library="lib")
scripts/                ferramentas de build/release/arte (não embarcam no add-on)
tests/                  testes do código puro (sem Kodi)
docs/                   documentação
```

**Exigências do Kodi (não violar):** `addon.xml` na raiz de cada add-on; zip com
pasta de topo nomeada com o id exato; módulos expõem `lib/`; `default.py` é o
`library` dos pluginsource. Essas regras vencem qualquer padronização.

## Fronteiras de isolamento

Cada add-on é independente e instalável/removível sozinho. Os `script.module.*`
são a ÚNICA forma de compartilhar código entre add-ons (via dependência no
`addon.xml`). **Não** criar import direto de um add-on para dentro de outro.
Duplicação pequena entre add-ons isolados é aceitável.

## Nomenclatura

- **Pacotes/módulos Python**: `snake_case` minúsculo (`sxtream_core`, `lan_sync`).
- **Classes**: `PascalCase` (`XtreamClient`, `AppContainer`, `SXtreamError`).
- **Funções/variáveis**: `snake_case`.
- **Constantes de módulo**: `UPPER_SNAKE_CASE` (`DEFAULT_LAN_PORT`).
- **Ids de add-on**: `tipo.sxtream[.sufixo]` (`plugin.video.sxtream`,
  `script.module.sxtream.epg`). Sem `stv`/`saile`/`srepo`/`sKodi` (marca antiga).

## Estilo e formatação

- Formatter/linter: **ruff** (config em `pyproject.toml`). Rodar:
  `python -m ruff format . && python -m ruff check .`.
- **Aspas duplas**; indentação 4 espaços; `line-length = 100`.
- Fim de linha **LF**; encoding UTF-8 (sem o header `# -*- coding: utf-8 -*-`,
  redundante no Python 3).
- Imports ordenados pelo ruff (isort): stdlib, terceiros, locais.
- `from __future__ import annotations` no topo dos módulos que usam anotações
  modernas (`X | None`), para compatibilidade com o Python do Kodi 19.

## Padrões de código

- **Erros**: use `SXtreamError(code, message)` para erros de domínio/UI. Mensagens
  mostradas ao usuário passam por `sxtream_core.notifications.sanitize_error_message`.
- **`except` amplo é permitido e intencional** na borda com o Kodi e com painéis
  Xtream (respostas imprevisíveis): o código nunca confia no formato externo. Por
  isso `BLE001`, `S110` e `S112` do ruff ficam **ignorados globalmente** (ver
  pyproject). Em código puro novo, prefira capturar exceções específicas.
- **Sem `xbmc*` no núcleo puro**: `providers/*`, `infrastructure/http.py`,
  `*_core/notifications.py`, `*_epg/normalizer.py` não importam `xbmc*`.
- **Nada de credenciais** em log/exceção/commit; TLS tolerante só onde documentado.
- **Sem dependências pip** embarcadas (Fire Stick). `scripts/` pode usar libs de
  desenvolvimento (ex.: Pillow) — nunca o add-on.
- Formatação de strings: **prefira f-strings** em código novo. O `%`-formatting já
  existente é aceitável quando legível (não foi convertido em massa para evitar
  churn sem ganho claro).

## Tipagem e documentação

- Código público dos módulos com anotações de tipo.
- Docstring curta (pt-BR) em módulos e funções públicas não triviais.

## Testes

- `tests/test_<area>.py`, classes `Test<Coisa>`, métodos `test_<caso>` em pt-BR.
- Só exercitam código puro (sem Kodi), via `conftest_paths` para o `sys.path`.
- Rodar: `python -m unittest discover -s tests -v`.
