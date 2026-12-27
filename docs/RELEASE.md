# Publicação (Release) — sXtream para Kodi

> **Só publicar com OK explícito do usuário.**

## Versionamento

- SemVer. A versão de `addons/plugin.video.sxtream/addon.xml` define a tag
  `vX.Y.Z` do Release.
- Os módulos (`script.module.sxtream.*`, `resource.images.sxtream`,
  `plugin.audio.sradio`) têm versão própria; suba a de quem mudou.
- Toda mudança entra no `CHANGELOG.md`.

## Passo a passo

```bash
# 1) validar + empacotar (sem publicar nada)
python scripts/publicar.py --so-build

# 2) publicar: valida, empacota, cria tag + GitHub Release
python scripts/publicar.py

# 3) publicar TAMBÉM o feed no GitHub Pages (atualização automática no Kodi)
python scripts/publicar.py --pages
```

O que cada etapa faz:

1. **Valida**: `unittest discover -s tests`.
2. **Build** (`scripts/build.py`): gera `build/<id>-<ver>.zip` (instalação manual)
   e `repo/` com `addons.xml` + `addons.xml.md5` + `zips/<id>/<id>-<ver>.zip` +
   `index.html`.
3. **Tag + Release**: cria `vX.Y.Z`, faz push e cria o GitHub Release anexando
   todos os ZIPs de `build/` e o `repo/` zipado.
4. **`--pages`**: copia o conteúdo de `repo/` para a **raiz** da branch
   `gh-pages` (com `.nojekyll`) e faz push. É de onde o `repository.sxtream`
   busca atualizações.

## GitHub Pages

- Fonte do Pages: branch **`gh-pages`**, pasta **`/` (raiz)**.
- URL pública: **https://bruno1991.github.io/s_Xtream_Addon/**
- O `repository.sxtream/addon.xml` já aponta para essa URL (`addons.xml` e
  `zips/`). Ao mudar a URL, atualize o `addon.xml` e rode o build de novo.

## Checklist antes de publicar

- [ ] Testes verdes (`python -m unittest discover -s tests -v`).
- [ ] `py_compile` sem erros em todo o código.
- [ ] Versões e `<news>` dos `addon.xml` alterados coerentes com o `CHANGELOG.md`.
- [ ] `build.py` roda e o md5 confere; zips com pasta de topo = id exato.
- [ ] Teste final **dentro do Kodi** (instalar, configurar conta real, navegar e
      reproduzir Ao Vivo/Filmes/Séries e conferir EPG).
- [ ] OK explícito do usuário para tag/Release/Pages.

## Credenciais

O `gh`/git desta máquina é o `Bruno1991`. Nunca gravar tokens em código ou
commits; usar as variáveis do `C:\dev\.env` quando necessário.
