# Paridade sXtream — Kodi × Android

Meta de produto: o add-on do Kodi (`s_Xtream_Addon`) e o app Android
(`../s_Xtream_App`) devem oferecer **as mesmas funcionalidades**, cada um com as
particularidades da sua plataforma (navegação do Kodi vs. UI nativa Android).

> Levantada no código em 28/12/2026 (add-on 1.1.1, app 1.2.1); não é validação em
> aparelho. Legenda: ✅ existe · 🟡 parcial · ⬜ não existe.

## Matriz de funcionalidades

| Funcionalidade | Kodi | App | Observação |
|---|---|---|---|
| Login Xtream | ✅ | ✅ | app também entra por CPF/CNPJ e QR (DezPila) |
| Servidores reserva (multi-DNS) | ⬜ | ✅ | |
| Ao Vivo, Filmes e Séries por categoria | ✅ | ✅ | |
| Categorias ao vivo unificadas por qualidade | ⬜ | ✅ | |
| Busca | ✅ | ✅ | add-on busca por seção; app busca em tudo |
| Favoritos | ✅ | ✅ | no app, por perfil |
| Continuar de onde parou | ✅ | ✅ | |
| Perfis e perfil infantil | ⬜ | ✅ | |
| EPG agora/próximo | ✅ | 🟡 | app só usa o EPG curto do painel; sem XMLTV nem Claro TV+ |
| Metadados TMDB | ✅ | ⬜ | |
| PIN para conteúdo adulto | ✅ | ✅ | |
| Escolher categorias a bloquear | ⬜ | 🟡 | app tem a regra, falta a tela; add-on bloqueia só por palavra-chave |
| Limite de qualidade/banda ao vivo | 🟡 | ⬜ | add-on tem o ajuste, mas só vale em `play_channel`, que nenhum menu usa |
| Catálogo salvo no aparelho | ✅ | ✅ | |
| Sincronização na rede local | 🟡 | ✅ | add-on: só favoritos; app: perfis, favoritos e progresso |
| Sincronização add-on ↔ app | ⬜ | ⬜ | protocolos incompatíveis (abaixo) |
| Atualização automática | ✅ | ✅ | repositório Kodi / manifesto assinado |
| Inglês (en-GB) | 🟡 | ⬜ | add-on: só os ajustes |
| Rádio (sRadio) | ✅ | ⬜ | |

## Sincronização add-on ↔ app

Hoje cada lado só conversa com aparelhos do mesmo tipo:

| | Add-on | App |
|---|---|---|
| Transporte | UDP 54242 | descoberta UDP 48621 + troca TCP |
| Proteção | nenhuma; aceita qualquer aparelho da rede | AES-256-GCM, chave derivada da conta Xtream |
| Conta | não confere | só a mesma conta |
| Dados | favoritos | perfis, favoritos e progresso |
| Remoção de favorito | não propaga | não propaga |

Os identificadores já batem (`live|vod|series` + id do painel). O caminho é o
add-on adotar o protocolo do app. Obstáculo: a biblioteca padrão do Python não tem
AES-GCM; é preciso implementá-lo em Python puro ou acrescentar ao app um modo só
com primitivas da stdlib.
