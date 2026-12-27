# Segurança — s_Xtream_Addon

Postura de segurança do ecossistema e decisões registradas. Resumo das regras em
`CLAUDE.md`; aqui está o detalhe e a justificativa.

## Credenciais Xtream

- Guardadas só no `settings.xml` do add-on (campo senha com `<hidden>`).
- **Nunca** são registradas em log, exceção ou commit. A URL de stream contém
  usuário/senha por exigência do protocolo Xtream — por isso o `http.py` levanta
  uma exceção genérica ("Falha ao conectar ao servidor IPTV") em vez de propagar
  a `HTTPError`/URL original, e o `probe_stream` não registra a URL.
- Mensagens de erro exibidas ao usuário passam por
  `sxtream_core.notifications.sanitize_error_message`, que remove URLs, pares
  `chave=valor` sensíveis e caminhos locais. Coberto por teste.

## TLS

- O cliente HTTP **verifica o certificado por padrão** (`ssl.create_default_context`),
  protegendo TMDB, Claro TV+ e qualquer host de certificado válido contra
  man-in-the-middle.
- **Fallback tolerante** (`CERT_NONE`) só é usado quando a verificação falha com
  erro de certificado, porque painéis Xtream costumam usar certificado
  autoassinado/inválido. Assim não se perde funcionalidade e a verificação vale
  onde é possível. Implementado em `infrastructure/http.py`,
  `sxtream_epg/providers/claro.py` e `sxtream_epg/providers/xmltv.py`.
- Redirecionamentos são limitados a esquemas `http(s)` (`_SafeRedirectHandler`).

## Entrada não confiável

- **Respostas Xtream/painel**: tratadas defensivamente — nunca se confia no
  formato. `except` amplo na borda é intencional (ver `STANDARDS.md`).
- **XMLTV (EPG)**: parse por `xml.etree` em streaming (`iterparse`), sem resolução
  de entidades externas por padrão, com tetos de download (256 MB), descompressão
  (512 MB) e número de programas (250k). `defusedxml` não é usado porque o add-on
  não pode ter dependências pip (Fire Stick/TV Box).
- **SQL**: todo valor vai parametrizado (`?`). O SQL "dinâmico" interpola apenas
  identificadores **internos** (nomes de coluna/tabela fixos e placeholders
  gerados), nunca dado do usuário/painel. Regra fixada nos `per-file-ignores`.

## Sincronização LAN

- `app/lan_sync.py` descobre pares e sincroniza **favoritos de canais** por UDP na
  rede local (bind em todas as interfaces, por design). Há verificação de
  `addon_id`, `device_id` e `protocol_version`, mas **não há autenticação** entre
  pares: o modelo de confiança é a própria LAN e o impacto é baixo (apenas
  favoritos). Melhoria futura possível: segredo compartilhado opcional.

## Limites de recurso

- Respostas HTTP limitadas (64 MB no cliente geral; tetos próprios no EPG).
- Parsing de catálogo e EPG com limites de memória e de itens.

## Dependências

- O add-on usa **somente a stdlib** do Python do Kodi (sem pip). Ferramentas de
  desenvolvimento (`scripts/`) podem usar libs externas (ex.: Pillow), que nunca
  são embarcadas.
