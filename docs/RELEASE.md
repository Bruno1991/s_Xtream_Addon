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

Para esse endereço funcionar:

1. O conteúdo de `repo/` precisa estar publicado no **GitHub Pages** (o
   `--pages` do `publicar.py` faz isso na branch `gh-pages`).
2. **GitHub Pages de repositório privado** exige plano Pro/Team. Enquanto o
   repositório estiver **privado**, a atualização automática não funciona:
   instale os zips à mão (`docs/INSTALACAO.md`). Ao tornar público (ou assinar
   o Pro), rode `publicar.py --pages` e ative Pages apontando para `gh-pages`.

> Alternativa sem Pages: servir `repo/` por qualquer host estático e ajustar as
> URLs em `repository.sxtream/addon.xml`.

## Segurança na publicação

- Nunca versione `.env`, chaves (`.pem`, `.jks`) nem credenciais (ver
  `.gitignore`).
- Os testes rodam antes de empacotar (`publicar.py` chama o `unittest`).
