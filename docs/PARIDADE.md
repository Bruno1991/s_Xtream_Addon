# Paridade sXtream — Kodi × Android

Meta de produto: o add-on do Kodi (`s_Xtream_Addon`) e o app Android
(`../s_Xtream_App`) devem oferecer **as mesmas funcionalidades**, cada um com as
particularidades da sua plataforma (navegação do Kodi vs. UI nativa Android).

> Levantada no código em 28/12/2026 (add-on 1.3.0 e app na `main`, ainda não publicado: a
> última versão do app é a 1.2.3); não é validação em aparelho. Legenda: ✅ existe · 🟡 parcial · ⬜ não existe.

## Matriz de funcionalidades

| Funcionalidade | Kodi | App | Observação |
|---|---|---|---|
| Login Xtream | ✅ | ✅ | app também entra por CPF/CNPJ e QR (DezPila) |
| Servidores reserva (multi-DNS) | ✅ | ✅ | |
| Ao Vivo, Filmes e Séries por categoria | ✅ | ✅ | |
| Categorias ao vivo unificadas por qualidade | ✅ | ✅ | nos dois, um card por canal, com "Escolher qualidade" |
| Busca | ✅ | ✅ | add-on busca por seção; app busca em tudo |
| Favoritos | ✅ | ✅ | nos dois, por conta e por perfil |
| Continuar de onde parou | ✅ | ✅ | |
| Perfis e perfil infantil | 🟡 | ✅ | add-on: Principal e Kids; app: até 6 perfis |
| EPG agora/próximo | ✅ | ✅ | Claro TV+ e, se falhar, XMLTV; o app completa com o EPG curto do painel |
| PIN para conteúdo adulto | ✅ | ✅ | add-on: 4 dígitos; app: 4 a 6. Mesma regra de nomes |
| Escolher categorias a bloquear | ⬜ | 🟡 | app tem a regra, falta a tela; add-on bloqueia só por palavra-chave |
| Limite de qualidade/banda ao vivo | ✅ | ✅ | "Automática" vai até Full HD |
| Backup dos favoritos em arquivo | ✅ | ✅ | mesmo formato: um abre o do outro |
| Catálogo salvo no aparelho | ✅ | ✅ | |
| Sincronização na rede local, inclusive add-on ↔ app | ✅ | ✅ | detalhes abaixo |
| Atualização automática | ✅ | ✅ | repositório Kodi / manifesto assinado |
| Inglês (en-GB) | 🟡 | ⬜ | add-on: só os ajustes |
| Rádio (sRadio) | ✅ | ⬜ | |

## Sincronização add-on ↔ app

Os dois usam o mesmo protocolo (v3): descoberta por UDP 48621 e troca por TCP com
AES-256-GCM. A chave sai de usuário + senha, então só aparelhos da mesma
conta se enxergam. No add-on: `app/lan_sync.py`, `app/sync_state.py` e
`infrastructure/aes_gcm.py`; no app: `core/sync-lan` e `core/sync-model`.

| Dado | Situação |
|---|---|
| Favoritos (ao vivo, filmes, séries) | nos dois sentidos |
| Progresso de filmes e episódios | nos dois sentidos; vale o mais recente |
| Remoção de favorito | nos dois sentidos; vale o mais recente |
| Perfis | só o **perfil principal** é sincronizado; o Kids do add-on fica no aparelho |

Limites:
- o app só responde com a tela aberta; o Kodi, enquanto estiver ligado;
- usuário e senha precisam ser os mesmos; o endereço do painel (DNS) pode ser outro;
- protocolo v3: só add-on 1.2.1+ com app 1.2.3+ (versões anteriores não enxergam as novas);
- episódio assistido no Kodi antes da 1.2.0 só sincroniza depois de tocado de novo.
