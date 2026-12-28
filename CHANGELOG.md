# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/);
versionamento [SemVer](https://semver.org/lang/pt-BR/).

## [1.1.1] — não publicada

### Corrigido
- Busca do `plugin.video.sxtream` e do `plugin.audio.sradio` (1.1.1): os resultados
  não abriam porque o Kodi descarta a troca de pasta pedida enquanto outra carrega.
- Busca de vídeo sem resultado agora avisa.

## [1.0.0] — 2026-12-27

Primeira release oficial do ecossistema **sXtream para Kodi**. O código foi
recuperado do projeto original (antigo `sKodi_Addon`/`sTv`) e **rebrandeado por
inteiro** para a marca `sxtream`, unificado sob o repositório público
`Bruno1991/s_Xtream_Addon`.

### Adicionado
- `plugin.video.sxtream` 1.0.0 — cliente IPTV Xtream Codes para Kodi (19–21):
  - Ao Vivo, Filmes e Séries por categoria; séries com temporadas e episódios.
  - Busca por seção e Favoritos de conteúdo e de canais.
  - **EPG** (Claro TV+ e XMLTV do provedor) com programa atual/próximo e cache.
  - Metadados **TMDB** (idioma configurável).
  - **Controle parental** por PIN, inclusive por categoria.
  - **Sincronização LAN** de favoritos de canais entre aparelhos.
  - Qualidade ao vivo e limite de banda configuráveis; cache do catálogo.
  - Traduções pt-BR e en-GB.
- `script.module.sxtream.core` 1.0.3 — biblioteca compartilhada (`sxtream_core`):
  paths, artwork, erros, notificações e sanitização de mensagens.
- `script.module.sxtream.epg` 1.4.5 — motor de EPG (`sxtream_epg`): provedores,
  normalizador de nomes e persistência SQLite.
- `resource.images.sxtream` 1.0.4 — artes e ícones compartilhados.
- `plugin.audio.sradio` 1.0.6 — add-on de rádio online do ecossistema.
- `repository.sxtream` 1.0.0 — repositório Kodi para atualização automática via
  GitHub Pages.
- Scripts `build.py` (feed `addons.xml` + `zips/`) e `publicar.py` (tag, Release
  e publicação do Pages).
- Testes do código puro (segurança/sanitização, cliente Xtream e normalizador de
  EPG), rodando fora do Kodi.

### Observação
- Substitui a prévia `plugin.video.sxtream` 0.1.0 (não lançada em Release).

[1.0.0]: https://github.com/Bruno1991/s_Xtream_Addon/releases/tag/v1.0.0
