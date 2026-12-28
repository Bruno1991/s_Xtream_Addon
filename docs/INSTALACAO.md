# Instalação — sXtream para Kodi

Compatível com **Kodi 19 Matrix a 21 Omega** em PC, Android, TV Box e Fire Stick.

## Opção 1 — Repositório (recomendado, com atualização automática)

1. Baixe `repository.sxtream-<versão>.zip`:
   - pela página de download **https://bruno1991.github.io/s_Xtream_Addon/**, ou
   - pelo **Release** mais recente em
     <https://github.com/Bruno1991/s_Xtream_Addon/releases>.
2. No Kodi: **Configurações → Add-ons → Instalar de um arquivo ZIP** e escolha o
   arquivo baixado. (Se for a primeira vez, habilite **Fontes desconhecidas** em
   *Configurações → Sistema → Add-ons*.)
3. **Instalar de um repositório → sXtream Repo → Add-ons de vídeo → sXtream →
   Instalar**. O Kodi puxa automaticamente os módulos necessários.
4. A partir daí, o Kodi atualiza o add-on e os módulos sozinho.

### Adicionar como fonte HTTP (alternativa)
Em **Gerenciador de arquivos → Adicionar fonte**, informe:

```
https://bruno1991.github.io/s_Xtream_Addon/
```

## Opção 2 — Instalação manual (sem repositório)

Baixe os ZIPs pelo Release e instale por **Instalar de um arquivo ZIP** nesta
ordem (dependências primeiro):

1. `resource.images.sxtream-<versão>.zip`
2. `script.module.sxtream.core-<versão>.zip`
3. `script.module.sxtream.epg-<versão>.zip`
4. `plugin.video.sxtream-<versão>.zip`
5. (opcional) `plugin.audio.sradio-<versão>.zip`

## Configuração

Abra o add-on **sXtream** → **Configurações** e preencha em **Provedor**:

- **Servidor (URL)** — ex.: `http://seu-painel:8080`
- **Usuário**
- **Senha** (campo oculto)

Outras abas: **Metadados** (idioma TMDB), **EPG** (ligar/validade), **Reprodução**
(qualidade ao vivo e limite de banda), **Controle parental** (criar ou trocar o PIN de 4 dígitos), **Aparência**
(modo de visualização), **Sincronização LAN** e **Avançado** (validade do cache).

> Nenhuma lista acompanha o add-on. Use a **sua própria conta** e apenas
> conteúdos para os quais você possua autorização.

## Problemas comuns

- **"Não foi possível instalar a dependência"**: instale primeiro os módulos
  (Opção 2) ou use o repositório (Opção 1), que resolve as dependências.
- **Zip recusado**: baixe novamente; o Kodi exige o ZIP com a pasta de topo
  nomeada com o id exato do add-on (os ZIPs oficiais já vêm assim).
- **Sem EPG**: confira em *Configurações → EPG* se está ligado e aguarde o
  primeiro carregamento (respeita a validade configurada).
