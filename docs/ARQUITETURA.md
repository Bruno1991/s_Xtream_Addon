# Arquitetura — sXtream para Kodi

O ecossistema é composto por add-ons independentes do Kodi que compartilham
bibliotecas Python. Tudo é **Python 3 só com stdlib** (Fire Stick/TV Box não
instalam pacotes pip) + XML do Kodi.

## Add-ons e responsabilidades

| ID | Tipo Kodi | Pacote | Responsabilidade |
|---|---|---|---|
| `plugin.video.sxtream` | `xbmc.python.pluginsource` | `sxtream` | navegação, player, EPG, parental, LAN |
| `script.module.sxtream.core` | `xbmc.python.module` | `sxtream_core` | infraestrutura comum |
| `script.module.sxtream.epg` | `xbmc.python.module` | `sxtream_epg` | guia de programação |
| `resource.images.sxtream` | `kodi.resource.images` | — | artes/ícones |
| `plugin.audio.sradio` | `xbmc.python.pluginsource` | `sradio` | rádio online |
| `repository.sxtream` | `xbmc.addon.repository` | — | feed de atualização |

Dependências declaradas nos `addon.xml` (`<requires>`): o vídeo depende de
`sxtream.core`, `sxtream.epg` e `resource.images.sxtream`; o rádio depende de
`sxtream.core` e das imagens; o EPG depende do core.

## Camadas do `plugin.video.sxtream`

`resources/lib/sxtream/`:

```
bootstrap.py           ponto de entrada (default.py chama run) e despacho por action
access.py              o que cada perfil abre: PIN do conteúdo adulto e portão do Kids
playback.py            abre canal, filme ou episódio no player
screens/               catalog.py (início, categorias, busca, favoritos) e series.py
routing.py             Request/URL do plugin://
navigation_contract.py contrato das ações e parâmetros de navegação
parental.py            PIN de 4 dígitos, conteúdo adulto e filtro do Perfil Kids
domain/                regras de catálogo e canais ao vivo (sem Kodi)
  catalog.py, live_channels.py, models.py
infrastructure/        http.py — HTTP/TLS tolerante, gzip, timeouts (só stdlib);
                       aes_gcm.py — AES-256-GCM em Python puro
persistence/           database.py, repository.py — SQLite + cache do catálogo
providers/
  xtream/client.py     player_api.php, montagem de stream/xmltv (puro)
ui/                    cards.py (itens), directory.py (lista do Kodi), dialogs.py, player.py
app/
  services.py          AppContainer (injeção de dependências/configurações)
  sync.py              sincronização de catálogo
  settings.py          leitura das configurações do Kodi
  lan_sync.py          protocolo de sincronização, o mesmo do app sXtream (puro)
  sync_state.py        favoritos/progresso <-> SyncSnapshot do app (puro)
  backup.py            exportar/importar favoritos em arquivo
events.py              avisos do plugin para o serviço (leve: roda a cada clique)
service.py             serviço do Kodi: rede local e atualização do catálogo e do guia
```

### Fronteira "fala com o Kodi" × "puro"
Módulos que importam `xbmc*` só os de borda (`bootstrap`, `access`, `screens/*`, `playback`, `ui/*`, partes de
`app/*`, notificações). O núcleo testável — `providers/xtream/client.py`,
`infrastructure/http.py`, `sxtream_core/notifications.py`,
`sxtream_epg/normalizer.py` — **não** importa `xbmc*` e é coberto por `tests/`.

## `sxtream_core` (biblioteca comum)

`paths` (caminhos portáveis), `artwork` (arte compartilhada), `errors`
(`SXtreamError`: código estável + mensagem segura), `notifications`
(`sanitize_error_message` + notificações do Kodi), `capabilities` (detecção de
add-ons disponíveis) e `views` (forçador da visualização **InfoWall** —
`mark_infowall_item`, `force_infowall` e `ensure_infowall_in_kodi_db` —
compartilhado por `plugin.video.sxtream` e `plugin.audio.sradio` para todos os
add-ons abrirem na mesma view sem duplicar código).

## `sxtream_epg` (motor de EPG)

`providers/` (Claro TV+, XMLTV e Xtream), `normalizer` (limpeza e canonicalização
de nomes de canais, com remoção de acentos, tags de qualidade e redundância),
`database`/`repository` (SQLite, resolução em lote sem N+1), `service` e `models`.

## Atualização em segundo plano

Ao abrir o add-on, o plugin só avisa (`events.notify_addon_in_use`). O serviço confere o que
venceu e baixa uma parte por vez (ao vivo, filmes, séries, guia), nunca durante um vídeo; a que
falhar só é tentada de novo depois de 5 minutos. As telas abrem sempre do que está salvo.
Resposta ruim do painel não apaga nada (`app/sync.py: sync_section_catalog`).

## Contas e perfis

`persistence/database.py: open_account_database` escolhe o banco pela conta: `sxtream.db` para a
primeira e `sxtream-2.db`, `sxtream-3.db`… para as outras. É a mesma conta quando o usuário é igual e a senha
**ou** o endereço também é. Dentro do banco, favoritos, remoções e progresso têm `profile_id`
(`main` ou `kids`). O perfil ativo e o PIN ficam nos ajustes do Kodi, em campos ocultos.

No Kids, os links gerados levam `profile=kids`, para o Kodi não reaproveitar do cache uma lista do
perfil principal, e todo link recebido é conferido antes de abrir.

## Fluxo de reprodução (resumo)

1. `bootstrap.run(argv)` lê a `Request` (action + params) do `routing`.
2. O `AppContainer` provê configurações, catálogo (cache) e provedores.
3. Para ao vivo/filme/série, `providers/xtream/client.stream_url(...)` monta a
   URL direta `/{live|movie|series}/{u}/{p}/{id}.{ext}`.
4. `ui/player` entrega ao Kodi; o EPG preenche propriedades de agora/próximo.

## Repositório Kodi (`repository.sxtream`)

Aponta para a **raiz** do GitHub Pages:

```
https://bruno1991.github.io/s_Xtream_Addon/addons.xml        (catálogo)
https://bruno1991.github.io/s_Xtream_Addon/addons.xml.md5    (checksum)
https://bruno1991.github.io/s_Xtream_Addon/zips/             (datadir zip=true)
```

O `scripts/build.py` gera exatamente essa estrutura em `repo/`.
