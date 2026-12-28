# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/);
versionamento [SemVer](https://semver.org/lang/pt-BR/).

## [1.3.0] — não publicada

### Adicionado
- **Servidores reserva**: outros endereços do mesmo provedor nas configurações; o add-on
  troca sozinho quando o principal falha e volta a tentá-lo depois de 30 minutos.
- **Um card por canal**: "ESPN FHD", "ESPN HD" e "ESPN SD" viram um só. "Escolher
  qualidade" no menu do canal toca uma transmissão específica.
- Categorias ao vivo que só diferem na qualidade ou no prefixo ficam unidas, como no app.
- **Perfil Kids**: mostra só as categorias infantis, com favoritos e progresso próprios.
  Sair dele, abrir os ajustes ou sincronizar pede o PIN.
- **Um banco por conta**: cada conta tem os seus favoritos, progresso e catálogo. O que já
  estava salvo fica com a conta em uso; trocar só a senha ou só o endereço não perde nada.

### Alterado
- O limite de qualidade e de banda passa a valer; "Automática" vai até Full HD.
- **PIN de 4 dígitos**. O antigo ainda abre e, em seguida, o add-on pede um novo. Criar e
  trocar é por um botão nos ajustes, onde o PIN não aparece mais.
- **"Configurar" do Kodi também pede o PIN**: com PIN criado, só aparece o botão de desbloquear.
- Capas, fundos e sinopses vêm só do servidor; o TMDB foi retirado.
- "Hustler" e "Penthouse" entram na regra de conteúdo adulto.
- Título adulto em busca, favoritos e categorias comuns fica atrás de um item com cadeado.
- Conteúdo adulto segue a mesma regra do app: Hot Wheels e afins deixam de ser bloqueados.
- O backup guarda os dois perfis e não entra em outra conta. "Limpar Catálogo" vale para
  todas as contas do aparelho.
- Favoritar vale para o canal em qualquer qualidade; os favoritos mostram a qualidade.
- Catálogo e guia são atualizados pelo serviço, uma parte por vez e nunca durante um vídeo.
  As categorias salvas abrem na hora, mesmo com o servidor fora.

### Corrigido
- Títulos com "Full HD", "HDR" ou "2160P" ficavam com um pedaço da marca (EPG 1.4.7).
- O add-on não abria no Kodi 19.
- Falha do painel ou da Claro TV+ apagava o catálogo ou o guia salvo.
- "Sincronizar Tudo" falhava em plano sem filmes ou séries.
- Ponto de retomada se perdia ao trocar de vídeo ou fechar o Kodi; agora grava a cada minuto.
- PIN: os números não aparecem mais ao digitar.
- Episódio de série adulta aberto por atalho do Kodi agora pede o PIN.
- Conta com `#`, `?` ou `/` na senha não reproduzia.

### Removido
- Agrupamento antigo pelo guia (nenhum menu usava), que juntaria afiliadas diferentes.

## [1.2.1] — 2026-12-28

### Corrigido
- Sincronização não encontrava o outro aparelho quando a mesma conta era usada por
  endereços (DNS) diferentes. Agora valem só usuário e senha. **Exige o app 1.2.3** e a
  1.2.1 em todos os Kodi.

### Adicionado
- O log do Kodi mostra o resultado de cada sincronização, sem dados da conta.

## [1.2.0] — 2026-12-28

### Adicionado
- **Sincronização com o app sXtream** (Android, TV e PC) e entre Kodi, na rede local:
  favoritos, remoções e progresso de filmes e episódios. Só entre aparelhos da mesma
  conta, com AES-256-GCM; funciona com o app a partir da 1.2.1.
- Serviço do Kodi que sincroniza ao abrir, a cada 5 minutos e quando algo muda.

### Alterado
- Remoção de favorito agora se propaga (no app, a partir da versão seguinte à 1.2.1).

### Corrigido
- O Kodi ficava preso ao fechar por causa da escuta de rede do plugin.

### Removido
- Sincronização antiga entre Kodi (UDP 54242), sem criptografia e sem conferir a conta.
  Atualize todos os Kodi para a 1.2.0.

## [1.1.1] — 2026-12-28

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
