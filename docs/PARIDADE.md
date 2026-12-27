# Paridade sXtream — Kodi × Android

Meta de produto: o add-on do Kodi (`s_Xtream_Addon`) e o app Android
(`../s_Xtream_App`) devem oferecer **as mesmas funcionalidades**, cada um com as
particularidades da sua plataforma (navegação do Kodi vs. UI nativa Android).

> Esta matriz é o contrato de paridade. A **fase Android** (implementar no app o
> que faltar) está pendente e será feita a seguir. Legenda: ✅ existe · ⬜ a fazer
> · ➖ não se aplica à plataforma.

## Matriz de funcionalidades

| Funcionalidade | Kodi (`plugin.video.sxtream`) | Android (`s_Xtream_App`) |
|---|---|---|
| Login Xtream (servidor/usuário/senha) | ✅ | a verificar |
| Ao Vivo por categoria | ✅ | a verificar |
| Filmes por categoria | ✅ | a verificar |
| Séries (temporadas/episódios) | ✅ | a verificar |
| Busca por seção | ✅ | a verificar |
| Favoritos de conteúdo | ✅ | a verificar |
| Favoritos de canais | ✅ | a verificar |
| EPG (Claro TV+/XMLTV, agora/próximo) | ✅ | a verificar |
| Metadados TMDB | ✅ | a verificar |
| Controle parental por PIN | ✅ | a verificar |
| Controle parental por categoria | ✅ | a verificar |
| Sincronização LAN de favoritos | ✅ | a verificar |
| Qualidade ao vivo / limite de banda | ✅ | a verificar |
| Cache de catálogo com validade | ✅ | a verificar |
| Atualização automática pelo repositório/app | ✅ (repo) | a verificar |
| pt-BR / en-GB | ✅ | a verificar |

## Próximos passos (fase Android)

1. Levantar o estado atual do `s_Xtream_App` (o que já existe) e preencher a
   coluna Android da matriz.
2. Priorizar as lacunas por valor para o uso em campo.
3. Implementar em KMP respeitando a UI nativa Android, reaproveitando a mesma
   metodologia Xtream (endpoints, montagem de stream, cache, sanitização).
4. Manter esta matriz atualizada a cada mudança dos dois lados.
