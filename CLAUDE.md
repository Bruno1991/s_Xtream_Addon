# CLAUDE.md — s_Xtream_Addon (sXtream para Kodi)

Guia para o Claude Code trabalhar neste repositório. Respostas, docs e commits
em **português do Brasil**.

## O que é

Ecossistema de add-ons do **Kodi** (19 Matrix a 21 Omega) sob a marca **sXtream**:
cliente **IPTV Xtream Codes** (Ao Vivo, Filmes, Séries) com EPG, metadados TMDB,
controle parental e sincronização LAN. É o espelho, no Kodi, do app Android
`../s_Xtream_App` (sXtream KMP): **mesmas funcionalidades**, cada plataforma com
suas particularidades. Repositório público `Bruno1991/s_Xtream_Addon`.
Stack: **Python 3** (só stdlib) + XML do Kodi.

> Histórico: o código foi **recuperado** do projeto original no Kodi (antigo
> `sKodi_Addon`/`sTv`) e **rebrandeado por inteiro** para `sxtream` em 27/12/2026.

## Add-ons (em `addons/`)

| ID | Pacote Python | Papel |
|---|---|---|
| `plugin.video.sxtream` | `sxtream` | add-on de vídeo: navegação, player, EPG, LAN, parental |
| `script.module.sxtream.core` | `sxtream_core` | biblioteca comum: paths, artwork, erros, notificações, capacidades, views (InfoWall) |
| `script.module.sxtream.epg` | `sxtream_epg` | motor de EPG: provedores Claro TV+/XMLTV, normalizador, SQLite |
| `resource.images.sxtream` | — | artes/ícones compartilhados |
| `plugin.audio.sradio` | `sradio` | add-on de rádio online (mantido do ecossistema) |
| `repository.sxtream` | — | repositório Kodi para atualização automática |

## Comandos

```bash
python -m unittest discover -s tests -v          # testes (NÃO precisam do Kodi)
python scripts/build.py                          # empacota -> build/ e repo/ (addons.xml + zips/)
python scripts/publicar.py [--so-build|--pages]  # release (só com OK do usuário)
```

Sem toolchain do Kodi nesta máquina: a validação automática é `unittest` +
`py_compile`. O teste final roda **dentro do Kodi** (ver abaixo).

## Arquitetura do add-on de vídeo (detalhe em docs/ARQUITETURA.md)

`addons/plugin.video.sxtream/resources/lib/sxtream/` em camadas:

- `bootstrap.py`, `routing.py`, `navigation_contract.py`, `parental.py`
- `domain/` — `catalog.py`, `live_channels.py`, `models.py`
- `infrastructure/` — `http.py` (HTTP/TLS, só stdlib)
- `persistence/` — `database.py`, `repository.py` (SQLite + cache)
- `providers/` — `xtream/client.py`, `tmdb/client.py`
- `ui/` — `dialogs.py`, `directory.py`, `player.py`
- `app/` — `services.py` (container), `sync.py`, `lan_sync.py`, `sync_state.py`, `backup.py`
- `service.py` — serviço do Kodi (sincronização em segundo plano)

### Regra de dependência (obrigatória)
Código que fala com o Kodi importa `xbmc*`; o restante é **Python puro e
testável** sem o Kodi. Em particular `providers/xtream/client.py`,
`infrastructure/http.py`, `sxtream_core/notifications.py` (sanitização) e
`sxtream_epg/normalizer.py` **não** importam `xbmc*` e têm testes em `tests/`.

## Metodologia Xtream

- Tudo via `GET {servidor}/player_api.php?username=&password=&action=...`.
- Streams: `/{live|movie|series}/{u}/{p}/{id}.{ext}`.
- Catálogo vem **inteiro** (sem incremental) → cache em disco com validade.
- Resposta não-JSON/estrutura inesperada é tratada defensivamente (nunca confia
  no formato do painel).

## Segurança (obrigatória)

- Nunca registrar/exibir/commitar credenciais Xtream, tokens ou chaves.
- Toda mensagem de erro com dado sensível passa por
  `sxtream_core.notifications.sanitize_error_message` (remove URL, par
  chave=valor e caminho local). Há teste cobrindo isso.
- Bloqueio de esquemas não-HTTP(S) e limites de memória nas respostas.
- `.env`, `*.pem`, `*.jks`, `build/` e `repo/` estão no `.gitignore`.
- Marcas/códigos de terceiros são só referência de metodologia; nada de
  terceiros entra no repositório.

## Build e release (docs/RELEASE.md)

- SemVer em `addons/plugin.video.sxtream/addon.xml` define a tag `vX.Y.Z`.
- `build.py` monta `repo/` = `addons.xml` + `.md5` + `zips/<id>/<id>-<ver>.zip`
  + `index.html` (landing) = feed servido na **raiz** do GitHub Pages.
- `publicar.py` valida, empacota, cria tag + GitHub Release e, com `--pages`,
  publica o conteúdo de `repo/` na **raiz** do `gh-pages`.
- O add-on `repository.sxtream` aponta para
  `https://bruno1991.github.io/s_Xtream_Addon/addons.xml` e `.../zips/`.
- **Release só com OK explícito do usuário.**

## Armadilhas registradas

- **Zip precisa de pasta de topo com o id exato** (`plugin.video.sxtream/...`),
  senão o Kodi recusa. `build.py` já garante isso.
- **`settings.xml` no formato v1** (categorias: provedor, metadados, EPG,
  reprodução, parental, aparência, LAN, avançado).
- **Sem dependências pip**: Fire Stick/TV Box não instalam. Só stdlib.
- **Rebrand**: todo o código usa `sxtream`/`sxtream_core`/`sxtream_epg`; não
  reintroduzir `stv`/`saile`/`srepo`/`sKodi`. `provider-name="Saile"` nos
  `addon.xml` é a autoria (marca do dev) e é intencional.
- **gh-pages na raiz**: o feed vai na raiz do Pages, não em `/repo`.
- **Fonte HTTP no Kodi**: ele só lista link cujo **texto é igual ao destino** (e, no Kodi 19,
  com `href` como único atributo). A landing mantém esses links; `tests/test_fonte_kodi.py` confere.
  Todo arquivo da raiz que o Kodi lê (`addons.xml`, `addons.xml.md5`) também precisa estar listado: ele guarda a
  listagem da fonte em memória e recusa, sem ir à rede, o que não apareceu nela ("CRepository: failed read").
- **Protocolo de sincronização é do app também**: `app/lan_sync.py` espelha `core/sync-lan` e `core/sync-model` do
  `s_Xtream_App`. Mudou um lado, mude o outro; `tests/test_lan_sync.py` e `KodiInteropTest.kt` usam o mesmo vetor.
- **Nada de thread no plugin**: ela impede o Kodi de encerrar, e cada clique é um interpretador novo, onde trava de
  classe não vale. Trabalho em segundo plano fica no `service.py`; o plugin só avisa, por `events.py`.
- **Python 3.8 (Kodi 19)**: genérico como `dict[str, int]` só em anotação; `tests/test_python38.py` confere. Nada de
  `strptime`, que falha no Kodi quando o interpretador reinicia.
- **Mudou o schema do banco, suba `CURRENT_SCHEMA_VERSION`**: banco já pronto não roda mais a criação de tabelas.

## Teste final no Kodi (equivale ao "instalar no A23")

Toda mudança de navegação/reprodução precisa ser testada no Kodi antes de
concluir:
1. `python scripts/build.py`;
2. instalar `build/plugin.video.sxtream-<versão>.zip` (Instalar de ZIP) junto
   com os módulos (`script.module.sxtream.*`, `resource.images.sxtream`);
3. configurar uma conta real e abrir Ao Vivo/Filmes/Séries, buscar, reproduzir
   e conferir o EPG.

O Claude não tem Kodi nesta máquina: descreva o que foi provado por `unittest` e
o que **falta** validar no Kodi; não marque como concluído sem esse teste.

## Espelho com o app Android (`s_Xtream_App`)

Meta de produto: **paridade de funcionalidades** entre este add-on e o app
Android, respeitando cada plataforma. Mudança de funcionalidade aqui deve ter
tarefa correspondente lá (e vice-versa). A matriz de paridade será mantida em
`docs/PARIDADE.md` (fase Android pendente).

## Créditos

Desenvolvimento: Elias Bruno Silva e Claude Code. Licença GPL-3.0-or-later.
