# Versionamento, Release e atualização automática

## Versionamento

SemVer (`MAJOR.MINOR.PATCH`). A versão fica em
`addons/plugin.video.sxtream/addon.xml` (atributo `version`). Ao subir a versão:

1. edite `version` no `addon.xml` do addon alterado;
2. adicione a entrada em `addons/plugin.video.sxtream/changelog.txt` e em
   `CHANGELOG.md`;
3. publique (abaixo).

> A `skill bump` deste workspace sobe a versão em todos os arquivos e gera a
> entrada do CHANGELOG a partir dos commits.

## Como o Kodi atualiza um addon

O Kodi atualiza addons a partir de um **repositório**: um endereço HTTP que
serve `addons.xml`, `addons.xml.md5` e os zips em `<id>/<id>-<versão>.zip`. O
`repository.sxtream` aponta para esse endereço; quando o `addons.xml` lista uma
versão maior que a instalada, o Kodi baixa e atualiza sozinho.

`scripts/build.py` monta exatamente essa pasta em `repo/`.

## Publicar (com OK do usuário)

```bash
python scripts/publicar.py          # valida, empacota, cria tag vX.Y.Z e Release
python scripts/publicar.py --pages  # também publica repo/ na branch gh-pages
python scripts/publicar.py --so-build  # só valida e empacota (não publica)
```

O Release leva os zips (`plugin.video.sxtream-*.zip`,
`repository.sxtream-*.zip`) e `repo.zip`.

## Hospedar o repositório (atualização automática)

O `repository.sxtream/addon.xml` aponta para:

```
https://bruno1991.github.io/s_Xtream_Addon/repo/
```

**Estado atual (23/12/2026):** o repositório é **público** e o **GitHub Pages
está ativo** na branch `gh-pages` (raiz), servindo `repo/`. A fonte acima já
funciona no Kodi.

Para publicar/atualizar o conteúdo:

1. `python scripts/build.py` monta `repo/` (inclui um `index.html` de listagem
   por pasta — ver abaixo).
2. `python scripts/publicar.py --pages` copia `repo/` para a branch `gh-pages`.

> **Importante — GitHub Pages não lista diretórios.** Sem um `index.html` em
> cada pasta, o Kodi recebe HTTP 404 ao navegar na fonte
> (`CHTTPDirectory ... Failed with code 404`). Por isso `build.py` gera uma
> listagem `index.html` em `repo/`, `repo/plugin.video.sxtream/` e
> `repo/repository.sxtream/`, com links `<a href>` que o Kodi sabe ler.

> Se o Kodi tiver cacheado um 404 antigo: remover a fonte, fechar e reabrir o
> Kodi, e adicionar a fonte de novo.

> Alternativa sem Pages: servir `repo/` por qualquer host estático e ajustar as
> URLs em `repository.sxtream/addon.xml`.

## Segurança na publicação

- Nunca versione `.env`, chaves (`.pem`, `.jks`) nem credenciais (ver
  `.gitignore`).
- Os testes rodam antes de empacotar (`publicar.py` chama o `unittest`).
