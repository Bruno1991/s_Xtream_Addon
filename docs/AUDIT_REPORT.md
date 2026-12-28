# Relatório de Auditoria

Data: 2026-12-28 | Escopo: repositório inteiro | Foco: tudo | Commit auditado: `dbed48e`; segunda passada sobre contas, Perfil Kids e PIN

As correções marcadas entram na 1.3.0. A-22 nasceu e foi corrigido antes de ela ser publicada; os demais são
anteriores a ela.

## Resumo

| Severidade | Encontrados | Corrigidos | Em parte | Abertos |
|---|---|---|---|---|
| Crítica | 1 | 1 | 0 | 0 |
| Alta | 3 | 3 | 0 | 0 |
| Média | 11 | 9 | 2 | 0 |
| Baixa | 8 | 2 | 0 | 6 |

Verificações depois das correções: 106 testes em Python 3.12 e 3.8 (o do Kodi 19), `ruff` limpo e
navegação simulada sobre uma cópia do catálogo real. **Nada foi testado dentro do Kodi ainda.**

## Corrigidos

| Nº | Severidade | Problema | Commit |
|---|---|---|---|
| A-01 | Crítica | O add-on não abria no Kodi 19: `Callable[...]` de `collections.abc` falha no Python 3.8 | `95c77fe` |
| A-02 | Alta | Resposta vazia ou de conta recusada apagava o catálogo salvo | `a204469` |
| A-03 | Alta | Claro TV+ fora do ar apagava o guia e impedia o uso do guia do provedor | `95c77fe` |
| A-04 | Alta | Cada clique podia abrir um download em paralelo, e um apagava o que o outro gravou | `a204469` |
| A-05 | Média | Catálogo incompleto contava como atualizado | `a204469` |
| A-06 | Média | Com o servidor fora, as categorias salvas demoravam a abrir | `a204469` |
| A-07 | Média | Cada clique gravava no banco e esperava a sincronização terminar | `a204469` |
| A-09 | Média | "Sincronizar Tudo" falhava em plano sem filmes ou séries | `a204469` |
| A-10 | Média | O ponto de retomada se perdia ao trocar de vídeo ou fechar o Kodi à força | `72dbfd5` |
| A-13 | Média | Três catálogos na memória ao mesmo tempo | `a204469` |
| A-14 | Baixa | Senha com `#`, `?` ou `/` gerava endereço de reprodução inválido | `72dbfd5` |
| A-21 | Baixa | `publicar.py` aceitava publicar com mudanças fora do GitHub | `72dbfd5` |
| A-08 | Média | Trocar de conta mantinha catálogo, favoritos e progresso da anterior: agora há um banco por conta | `ba2ff2f` |
| A-22 | Média | O backup levava um hash simples do usuário e da senha: senha fraca seria descoberta a partir do arquivo | `74503ec` |
| A-23 | Média | Episódio de série adulta com título neutro, aberto por atalho do Kodi, tocava sem PIN | `74503ec` |

## Corrigidos em parte

### [A-11] PIN — Média
- [x] Os números não aparecem mais ao digitar; senha com mais de 6 dígitos passa a conferir.
- [x] Busca, favoritos e categorias comuns escondem títulos adultos atrás de um item com cadeado (`ba2ff2f`, `eb7c544`).
- [ ] "Configurar", no menu do próprio Kodi, abre os ajustes sem PIN. O Kodi não deixa o add-on
  interceptar; a saída seria guardar o PIN fora dos ajustes.

### [A-12] Fechar o Kodi durante um download — Média
- [x] Nenhum download fica preso ao plugin; o serviço baixa uma parte por vez.
- [ ] O download em curso não é interrompido; o Kodi encerra o serviço à força.

## Abertos

| Nº | Severidade | Problema | Correção sugerida |
|---|---|---|---|
| A-15 | Baixa | O modo de visualização das configurações não tem efeito | Mantido: o InfoWall forçado foi pedido do usuário. Retirar a opção dos ajustes |
| A-16 | Baixa | Aparelho com relógio adiantado vence sempre no progresso | Limitar a data recebida à hora local |
| A-17 | Baixa | Conexões mudas na rede local atrasam a resposta do serviço | Prazo menor por conexão |
| A-18 | Baixa | Favoritos demais passam de 1 MB e a sincronização falha | Limitar ou dividir o pacote, junto com o app |
| A-19 | Baixa | Código de guia numérico do provedor pode casar com canal errado da Claro | Casar por número só dentro do mesmo provedor |
| A-20 | Baixa | Favoritos do sRadio podem se perder se a gravação for interrompida | Gravar em arquivo temporário e renomear |

## Observações

- A regra de conteúdo adulto passou a ser a do app, mais curta que a da 1.2.1. Nomes como "Hustler" e "Penthouse", fora
  de categoria adulta, não pedem mais PIN. Decisão do dono: incluir essas marcas no app e no add-on.
- A chave TMDB está no código (`providers/tmdb/client.py`) e o repositório é público. É de leitura,
  mas pode ser bloqueada por abuso de terceiros. Decisão do dono: criar outra ou pedir nas configurações.
- Dependências: nenhuma externa (só a stdlib).
