# s_Xtream_Addon — sXtream para Kodi

Ecossistema de add-ons que leva o **sXtream** para o **Kodi** (19 Matrix a 21
Omega): um cliente **IPTV Xtream Codes** (Ao Vivo, Filmes e Séries) com guia de
programação (EPG), metadados ricos e sincronização entre aparelhos. É o irmão,
voltado ao Kodi, do app Android [sXtream](../s_Xtream_App) — mesma proposta, cada
um com as particularidades da sua plataforma. Roda em PC, Android, TV Box e
**Fire Stick**.

> Nenhuma lista acompanha o add-on. Você usa a **sua própria conta** Xtream
> (servidor, usuário e senha). Use apenas serviços e conteúdos para os quais
> você possua autorização.

## O que ele faz

- **Ao Vivo, Filmes e Séries** navegáveis por categoria nativa do Xtream.
- **Séries** com temporadas e episódios.
- **Busca** por seção (ao vivo / filmes / séries).
- **Favoritos** de conteúdo e de canais.
- **EPG** (guia): programa atual e próximo nos canais, com provedores
  **Claro TV+** e **XMLTV** do próprio provedor Xtream, cache com validade.
- **Metadados TMDB** (idioma configurável) para capas e fichas.
- **Perfil Kids**, só com categorias infantis, e **controle parental** com PIN de 4 dígitos.
- **Favoritos, progresso e catálogo separados por conta.**
- **Sincronização na rede local** com o app sXtream e outros Kodi da mesma conta:
  favoritos e progresso, com criptografia, manual ou automática.
- **Qualidade ao vivo** e **limite de banda** configuráveis.
- **Cache do catálogo** em disco com validade configurável.
- **Modos de visualização** preferidos e traduções **pt-BR** e **en-GB**.
- **Atualização automática** pelo repositório `repository.sxtream`.

## Instalação

A forma recomendada é instalar o **repositório** uma vez e deixar o Kodi
atualizar tudo sozinho. Passo a passo em **[docs/INSTALACAO.md](docs/INSTALACAO.md)**
e na página de download:

**https://bruno1991.github.io/s_Xtream_Addon/**

Resumo (repositório):

1. Baixe `repository.sxtream-<versão>.zip` (na página acima ou no Release).
2. No Kodi: **Add-ons → Instalar de um arquivo ZIP**.
3. **Instalar de um repositório → sXtream Repo → Add-ons de vídeo → sXtream**.

## Estrutura

```
addons/
  plugin.video.sxtream/          # o add-on de vídeo (navegação, player, EPG, LAN)
  plugin.audio.sradio/           # add-on de rádio online (parte do ecossistema)
  script.module.sxtream.core/    # biblioteca compartilhada (sxtream_core)
  script.module.sxtream.epg/     # motor de EPG (sxtream_epg: Claro TV+/XMLTV)
  resource.images.sxtream/       # artes e ícones compartilhados
  repository.sxtream/            # repositório Kodi (atualização automática)
scripts/
  build.py                       # empacota os add-ons e monta repo/ (addons.xml + zips/)
  publicar.py                    # valida, empacota, cria tag + Release e publica o Pages
  pages_index.html               # template da página de download (GitHub Pages)
tests/                           # testes do código puro (rodam sem o Kodi)
docs/                            # ARQUITETURA, INSTALACAO, RELEASE
```

## Desenvolvimento

```bash
python -m unittest discover -s tests -v   # testes (não precisam do Kodi)
python scripts/build.py                   # gera build/ e repo/
python scripts/publicar.py --so-build     # só valida e empacota
```

Detalhes de arquitetura em **[docs/ARQUITETURA.md](docs/ARQUITETURA.md)** e de
publicação em **[docs/RELEASE.md](docs/RELEASE.md)**.

## Créditos

Desenvolvimento: **Elias Bruno Silva** e **Claude Code**. Licença GPL-3.0-or-later
(ver cabeçalho dos `addon.xml`). O ecossistema foi recuperado e unificado sob a
marca **sXtream** a partir do projeto original no Kodi.
