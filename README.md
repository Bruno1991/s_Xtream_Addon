# s_Xtream_Addon — sXtream para Kodi

Addon de vídeo que reproduz listas **Xtream Codes** (Ao Vivo, Filmes e Séries)
dentro da interface do **Kodi**, aplicando a mesma metodologia do app
[sXtream](../s_Xtream_App) só que voltada para o Kodi. Funciona em PC, Android,
TV Box e **Fire Stick** (Kodi 19 Matrix a 21 Omega).

> Nenhuma lista acompanha o addon. Você usa a **sua própria conta** Xtream
> (servidor/usuário/senha) ou o login por **CPF/CNPJ** (painel CRD Hub).

## O que ele faz

- **Ao Vivo, Filmes e Séries** por categoria, com a opção **Todos**.
- **Busca** por tipo de conteúdo.
- **Séries** com temporadas e episódios.
- **Conta**: situação, validade e conexões em uso.
- **Login** por servidor/usuário/senha (Xtream) **ou** por CPF/CNPJ (CRD Hub).
- **Failover** automático entre o servidor principal e os reservas.
- **Cache** do catálogo em disco (validade configurável; padrão 6 h).
- **pt-BR** e **en-GB**.

## Estrutura

```
addons/
  plugin.video.sxtream/     # o addon de vídeo (navegação + player)
  repository.sxtream/        # repositório Kodi para atualização automática
scripts/
  generate-icons.py          # gera icon.png / fanart.jpg
  build.py                   # empacota os addons e monta repo/ + addons.xml(.md5)
  publicar.py                # valida, empacota, marca a tag e cria o Release
tests/
  test_xtream.py             # testes do cliente Xtream (rodam fora do Kodi)
docs/
  ARQUITETURA.md  INSTALACAO.md  RELEASE.md
```

## Instalar (resumo)

Veja [docs/INSTALACAO.md](docs/INSTALACAO.md) para o passo a passo com imagens.

1. Rode `python scripts/build.py` para gerar `build/plugin.video.sxtream-<versão>.zip`.
2. No Kodi: **Add-ons ▸ Instalar de um arquivo ZIP** e escolha o zip.
3. Abra o addon e configure **servidor/usuário/senha** (ou escolha o modo CPF).

Para **atualização automática**, instale também `repository.sxtream` (veja
[docs/RELEASE.md](docs/RELEASE.md)).

## Desenvolvimento

```bash
python -m unittest discover -s tests -v   # testes (sem precisar do Kodi)
python scripts/generate-icons.py          # arte
python scripts/build.py                   # empacota
```

O cliente Xtream (`resources/lib/xtream.py`) e os utilitários não dependem de
nenhum módulo do Kodi, por isso são testáveis isolados. Os módulos que falam com
o Kodi (`kodi.py`, `router.py`, `cache.py`) só rodam dentro dele.

## Licença e créditos

MIT. Desenvolvimento: **Elias Bruno Silva** e **Claude Code**.

Marcas e apps de terceiros são apenas referência de metodologia; nenhum código,
ícone ou imagem de terceiros entra neste repositório.
