# Arquitetura

## Visão geral

O `plugin.video.sxtream` é um **plugin de vídeo** do Kodi (ponto de extensão
`xbmc.python.pluginsource`). O Kodi chama `main.py` a cada navegação, com um
*handle* e uma *query string*; o roteador monta a lista de itens ou resolve a
URL de reprodução e devolve o controle ao Kodi.

```
Kodi  ──►  main.py  ──►  router.dispatch(query)
                             │
          ┌──────────────────┼───────────────────────────┐
          ▼                  ▼                            ▼
       kodi.py           xtream.py                   cache.py
    (settings,        (API Xtream pura:            (catálogo em
     diálogos,         player_api.php +             disco, TTL)
     logging)          URLs de stream)
                           ▲
                           │ (modo CPF)
                       dezpila.py
                  (login CRD Hub por CPF)
```

## Camadas e regra de dependência

| Módulo | Papel | Depende do Kodi? |
|---|---|---|
| `resources/lib/xtream.py` | Cliente Xtream Codes (login, categorias, itens, fichas, URLs de stream, failover) | **Não** |
| `resources/lib/dezpila.py` | Login por CPF/CNPJ pelo painel CRD Hub | **Não** |
| `resources/lib/textutil.py` | Limpeza de nomes, tags de qualidade, filtro adulto | **Não** |
| `resources/lib/kodi.py` | Ponte com `xbmc*`: settings, diálogos, conta | Sim |
| `resources/lib/cache.py` | Cache do catálogo em disco | Sim (profile) |
| `resources/lib/router.py` | Telas, navegação e reprodução | Sim |
| `main.py` | Ponto de entrada | Sim |

**Regra:** `xtream.py`, `dezpila.py` e `textutil.py` nunca importam `xbmc*`.
Isso mantém a lógica de rede/parse testável fora do Kodi (ver `tests/`).

## Metodologia Xtream (herdada do sXtream)

- Tudo passa por `GET {servidor}/player_api.php?username=..&password=..`, com
  `action=` para cada recurso (`get_live_categories`, `get_live_streams`,
  `get_vod_info`, `get_series_info`, `get_short_epg`, …).
- URLs de stream: `/live/{u}/{p}/{id}.ts|m3u8`, `/movie/{u}/{p}/{id}.{ext}`,
  `/series/{u}/{p}/{id}.{ext}`.
- **Catálogo sem consulta incremental:** a lista vem inteira; por isso há cache
  em disco com validade (padrão 6 h).
- **Resposta não-JSON é falha** (página de erro/manutenção), não lista vazia.
- **Failover:** o cliente tenta o servidor principal e depois os reservas.
- **Segurança:** `redact()` mascara a senha em qualquer mensagem de erro;
  credenciais nunca são registradas.

## Reprodução

O roteador devolve a URL do stream com `|User-Agent=<ua>` anexado e deixa o
player padrão do Kodi (ffmpeg) tocar TS/HLS/MP4. Itens Ao Vivo e Filmes são
reproduzíveis direto; Séries abrem temporadas → episódios.

## Decisões (ADR curtos)

- **Plugin de vídeo, não integração PVR.** Reproduz a navegação do sXtream
  (Ao Vivo/Filmes/Séries/Busca/Conta) dentro do Kodi. Uma integração PVR
  (IPTV Simple + XMLTV) pode vir depois, reaproveitando `xtream.py`.
- **`settings.xml` no formato clássico.** Compatível de Kodi 19 a 21 e com campo
  de senha oculto simples. Migrar para o formato novo (v1) fica para quando só
  o Kodi 21+ importar.
- **Sem dependências externas de Python.** Só `urllib`/`json` da stdlib, para
  não exigir módulos extras no Fire Stick/TV Box.
- **TLS tolerante no `player_api`.** Painéis Xtream usam muito certificado
  inválido; o cliente não trava nisso (igual aos players do ramo).
