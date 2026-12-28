# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Respostas, docs e commits em **português do Brasil**.

## O que é

Add-ons do **Kodi** (19 Matrix a 21 Omega, inclusive Fire Stick e TV Box) da marca **sXtream**: cliente IPTV
**Xtream Codes** com guia (EPG), controle parental e sincronização na rede local. **Python só com stdlib** (sem
pip) e XML do Kodi. É o espelho do app `../s_Xtream_App`: mudança de funcionalidade aqui pede tarefa lá, e vice-versa
(matriz em `docs/PARIDADE.md`). Repositório público `Bruno1991/s_Xtream_Addon`.

| Add-on em `addons/` | Pacote | Papel |
|---|---|---|
| `plugin.video.sxtream` | `sxtream` | o add-on de vídeo e o serviço em segundo plano |
| `script.module.sxtream.core` | `sxtream_core` | notificações, artes, erros, InfoWall |
| `script.module.sxtream.epg` | `sxtream_epg` | guia: Claro TV+, XMLTV e Xtream; normalizador de nomes |
| `resource.images.sxtream` | — | ícones (fonte em `C:\dev\s_Design\sXtreamAddon`) |
| `plugin.audio.sradio` | `sradio` | rádio online |
| `repository.sxtream` | — | atualização automática |

## Comandos

```bash
python -m unittest discover -s tests                          # tudo, sem Kodi (~40 s)
python -m unittest discover -s tests -p "test_catalogo.py"    # um arquivo (rodar o arquivo direto não acha as libs)
python -m unittest discover -s tests -k test_cancelar         # um teste pelo nome
ruff check . && ruff format .                                 # regras em pyproject.toml e docs/STANDARDS.md
python scripts/publicar.py --so-build                         # testa e empacota em build/ e repo/
python scripts/publicar.py --pages                            # Release: SÓ com OK explícito do usuário
```

`publicar.py` exige tudo na `main` do GitHub; a versão vem do `addon.xml` do add-on de vídeo. Add-on alterado precisa
subir a própria versão, e quem depende dele também sobe a exigida em `<requires>`. Depois do `--pages`, o feed leva
cerca de 1 minuto para aparecer. Detalhes em `docs/RELEASE.md`.

## Como funciona (detalhe em `docs/ARQUITETURA.md`)

- **Cada clique é um processo novo**: `default.py` → `bootstrap.run(argv)` lê a `Request` (`routing.py`), monta o
  `AppContainer` (`app/services.py`) e chama a tela (`screens/`) ou o player (`playback.py`). Nada fica na memória entre cliques.
- **`service.py` é o único que vive com o Kodi**: responde à rede local e baixa catálogo e guia vencidos, uma parte por
  vez e nunca durante um vídeo. O plugin só avisa, por `events.py`.
- **As telas leem sempre do SQLite** (`persistence/`). O painel Xtream não tem consulta incremental: a lista vem inteira.
  `app/sync.py: sync_section_catalog` só apaga o que sumiu depois de conferir a resposta; painel com defeito não apaga nada.
- **Um banco por conta** (`open_account_database`): a primeira conta usa `sxtream.db`; as outras, `sxtream-2.db`, `-3`….
  Trocar só a senha ou só o endereço continua sendo a mesma conta.
- **Perfis**: `main` e `kids` dividem o banco, com favoritos e progresso separados (`profile_id`). No Kids, todo link
  passa por `access.kids_can_open`; a sincronização usa só o `main`.
- **Conteúdo adulto** (`parental.py`): decidido pelo nome, com as **mesmas regras do app** (`AdultText.kt` e
  `ParentalPolicy.kt`); mude nos dois. Lista aberta com PIN termina com `cache=False`, senão o Kodi a reabre sem pedir.
- **"Configurar" do Kodi**: não passa pelo add-on. Com PIN, `settings_locked` esconde tudo; ajuste novo no `settings.xml`
  precisa da mesma `<dependency>` (um teste confere).
- **Ao vivo**: as qualidades de um canal viram um card e as categorias repetidas se unem (`domain/live_channels.py`).
- **Sincronização**: `app/lan_sync.py` e `app/sync_state.py` espelham `core/sync-lan` e `core/sync-model` do app
  (protocolo v3). Mudou um lado, mude o outro; `tests/test_lan_sync.py` e `KodiInteropTest.kt` usam o mesmo vetor.

`xbmc*` só na borda (`bootstrap`, `access`, `screens/`, `playback`, `ui/`, `service.py`, `events.py`) ou importado dentro da função; o resto é testado
sem o Kodi. Mensagem de erro para a tela passa por `sxtream_core.notifications.sanitize_error_message`: a URL do painel
leva usuário e senha.

## Armadilhas

- **Python 3.8 (Kodi 19)**: genérico como `dict[str, int]` só em anotação (`tests/test_python38.py` confere). Nada de
  `strptime`, que falha quando o Kodi reinicia o interpretador.
- **Nada de thread no plugin**: impede o Kodi de encerrar, e trava de classe não vale entre cliques.
- **Mudou o banco, suba `CURRENT_SCHEMA_VERSION`**: banco já pronto não roda mais a criação de tabelas.
- **"Buscar" não é pasta** (`isFolder=False`): como pasta, o Kodi descartaria os resultados.
- **Fonte HTTP no Kodi**: ele só lista link cujo **texto é igual ao destino** (no Kodi 19, com `href` como único
  atributo) e recusa arquivo da raiz que não esteja listado, como `addons.xml` ("CRepository: failed read"). O feed fica
  na **raiz** do `gh-pages`. `tests/test_fonte_kodi.py` confere a página.
- **InfoWall (54) forçado em todas as telas** é pedido do usuário.
- **Marca**: não reintroduzir `stv`, `saile`, `srepo` ou `sKodi`. `provider-name="Saile"` é a autoria e fica.

## Antes de concluir

O Claude não abre o Kodi: diga o que foi provado por teste e o que falta conferir nele. Para o usuário testar, gere os
ZIPs e liste os alterados na ordem de instalação: imagens, core, epg, vídeo.

Auditoria e pendências em `docs/AUDIT_REPORT.md`; plano de padronização em `docs/REFACTOR_PLAN.md`.
