# Instalação e uso

## 1. Gerar o pacote

Na pasta do projeto:

```bash
python scripts/build.py
```

Isso cria `build/plugin.video.sxtream-<versão>.zip` (e o repositório em `repo/`).

## 2. Permitir fontes desconhecidas (uma vez)

No Kodi: **Configurações ▸ Sistema ▸ Add-ons** e ligue **Fontes desconhecidas**.

## 3. Instalar o addon

**Add-ons ▸ Instalar de um arquivo ZIP** ▸ escolha
`plugin.video.sxtream-<versão>.zip`.

> No Fire Stick/TV Box, copie o zip para o aparelho (pendrive, rede, ou
> baixe pelo navegador do Kodi) antes de instalar.

## 4. Configurar a conta

Abra **sXtream ▸ Configurações** (ou o atalho na primeira tela):

### Modo Xtream (padrão)
- **Servidor:** `http://host:porta` (sem `/` no fim).
- **Usuário** e **Senha** da sua conta.
- (Opcional) **User-Agent** e **Servidor reserva 1/2**.

### Modo CPF (CRD Hub)
- Em **Modo de login**, escolha **CPF (CRD Hub)**.
- Volte à tela inicial e toque em **Entrar com CPF/CNPJ**; o painel devolve
  usuário, senha e servidores automaticamente.

## 5. Navegar

Início ▸ **Ao Vivo / Filmes / Séries / Busca / Conta**. Dentro de cada tipo,
escolha uma categoria (ou **Todos**) e toque no item para reproduzir.

## Dicas

- **Nada aparece / erro de formato:** confira servidor, usuário e senha, e se a
  conta tem acesso Xtream (API `player_api.php`).
- **Lista desatualizada:** Início ▸ **Limpar cache do catálogo**.
- **Ao Vivo não toca em TS:** ligue **Tocar Ao Vivo em HLS (m3u8)** nas
  configurações (alguns painéis só entregam um dos formatos).
- **Conteúdo adulto:** desligue **Ocultar conteúdo adulto** se quiser vê-lo.
