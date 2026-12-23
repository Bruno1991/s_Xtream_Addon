# CLAUDE.md — s_Xtream_Addon (sXtream para Kodi)

Guia para o Claude Code trabalhar neste repositório. Respostas, docs e commits
em **português do Brasil**.

## O que é

Addon de **vídeo** para o **Kodi** (19 Matrix a 21 Omega) que reproduz listas
**Xtream Codes** (Ao Vivo, Filmes, Séries) dentro da interface do Kodi. Aplica a
metodologia do app irmão `../s_Xtream_App` (sXtream KMP), só que voltada ao
Kodi. Repositório privado `Bruno1991/s_Xtream_Addon`. Stack: **Python 3**
(só stdlib), XML do Kodi.

## Comandos

```bash
python -m unittest discover -s tests -v   # testes (NÃO precisam do Kodi)
python scripts/generate-icons.py          # gera icon.png / fanart.jpg
python scripts/build.py                   # empacota addons -> build/ e repo/
python scripts/publicar.py [--pages|--so-build]   # release (só com OK)
```

Não há toolchain de Kodi na máquina: a validação automática é `unittest` +
`py_compile`. O teste final roda **dentro do Kodi** (ver abaixo).

## Arquitetura (detalhe em docs/ARQUITETURA.md)

- `addons/plugin.video.sxtream/` — o addon: `main.py` + `resources/lib/*`.
- `addons/repository.sxtream/` — repositório Kodi para atualização automática.
- `scripts/` — `generate-icons.py`, `build.py`, `publicar.py`.
- `tests/` — testes do cliente Xtream e utilitários.

### Regra de dependência (obrigatória)
`resources/lib/xtream.py`, `dezpila.py` e `textutil.py` **nunca** importam
`xbmc*` — são Python puro e testáveis isolados. Só `kodi.py`, `cache.py`,
`router.py` e `main.py` falam com o Kodi.

## Metodologia Xtream

- Tudo via `GET {servidor}/player_api.php?username=&password=&action=...`.
- Streams: `/live|movie|series/{u}/{p}/{id}.{ext}`.
- Catálogo vem **inteiro** (sem incremental) → cache em disco com validade.
- Resposta não-JSON é **falha**, não lista vazia.
- **Failover** entre servidor principal e reservas.

## Segurança (obrigatória)

- Nunca registrar/exibir/commitar credenciais Xtream, CPF, tokens ou chaves.
- Toda mensagem de erro com dado sensível passa por `redact()` (`xtream.py`).
- `.env`, `*.pem`, `*.jks` estão no `.gitignore` — nunca versionar.
- Sem downgrade silencioso HTTPS→HTTP no login por CPF.
- Marcas/códigos de terceiros são só referência de metodologia; nenhum código,
  ícone ou imagem de terceiros entra no repositório.

## Versionamento e release (docs/RELEASE.md)

- SemVer em `addons/plugin.video.sxtream/addon.xml` (`version`).
- `build.py` monta `repo/` (addons.xml + .md5 + zips) = feed de atualização.
- `publicar.py` valida, empacota, cria tag `vX.Y.Z` e o GitHub Release; `--pages`
  publica `repo/` no `gh-pages`.
- **Pages de repo privado exige Pro/Team.** Enquanto privado, a atualização
  automática não funciona: instalar o zip à mão. Release só com **OK do usuário**.

## Armadilhas registradas

- **Zip do addon precisa de pasta de topo com o id exato** (`plugin.video.sxtream/...`),
  senão o Kodi recusa. `build.py` já faz isso.
- **`settings.xml` no formato clássico** de propósito (compatível 19–21 e senha
  oculta simples). Não migrar para o formato v1 sem motivo.
- **Sem dependências pip**: Fire Stick/TV Box não têm como instalar. Só stdlib.
- **TLS tolerante** no `player_api.php` porque painéis usam certificado inválido.
- **User-Agent no stream**: a URL de reprodução leva `|User-Agent=...`; sem isso
  alguns painéis recusam.

## Teste final no Kodi (equivale ao "instalar no A23")

Toda mudança que afete a navegação/reprodução precisa ser testada dentro do
Kodi antes de dar por concluída:
1. `python scripts/build.py`;
2. instalar `build/plugin.video.sxtream-<versão>.zip` no Kodi (Instalar de ZIP);
3. configurar uma conta real e abrir Ao Vivo/Filmes/Séries, buscar e reproduzir.

O Claude não tem Kodi nesta máquina: descreva o que foi provado por `unittest` e
o que **falta** validar no Kodi; não marque como concluído sem esse teste.

## Créditos

Desenvolvimento: Elias Bruno Silva e Claude Code. Licença MIT.
