# Segurança — s_Xtream_Addon

Postura de segurança do ecossistema e decisões registradas. Resumo das regras em
`CLAUDE.md`; aqui está o detalhe e a justificativa.

## Credenciais Xtream

- Guardadas só no `settings.xml` do add-on (campo senha com `<hidden>`).
- **Nunca** são registradas em log, exceção ou commit. A URL de stream contém
  usuário/senha por exigência do protocolo Xtream — por isso o `http.py` levanta
  uma exceção genérica ("Falha ao conectar ao servidor IPTV") em vez de propagar
  a `HTTPError`/URL original.
- Mensagens de erro exibidas ao usuário passam por
  `sxtream_core.notifications.sanitize_error_message`, que remove URLs, pares
  `chave=valor` sensíveis e caminhos locais. Coberto por teste.

## Contas, perfis e PIN

- Cada conta tem o próprio banco. A marca que liga o banco à conta fica só dentro dele; o nome do arquivo é um número,
  porque aparece na tela.
- O **backup** pode sair do aparelho. Ele leva só os favoritos e uma marca do **usuário** (PBKDF2 com sal aleatório por
  arquivo), que impede restaurar em outra conta. Nada derivado da senha ou do endereço entra nele.
- No **Perfil Kids**, `bootstrap._kids_can_open` confere todo link no banco; item desconhecido é negado. Sair, abrir os
  ajustes e sincronizar pedem o PIN.
- **"Configurar" do Kodi**: com PIN cadastrado, `settings_locked` esconde todos os ajustes e deixa só o botão de
  desbloquear, que pede o PIN. A trava volta ao fechar a janela e, por garantia, quando o Kodi inicia.
- **Limite conhecido**: o PIN é uma barreira para crianças, não um cofre. Ele fica em texto no arquivo de ajustes, e o
  botão "Padrão" do Kodi ainda limpa os ajustes escondidos da aba aberta, inclusive a conta, sem mostrar nada nem
  sair do Kids. Desinstalar o add-on só se impede com a senha mestra do Kodi.

## TLS

- Todo cliente HTTP **verifica o certificado por padrão**
  (`ssl.create_default_context`), protegendo Claro TV+ e qualquer host de
  certificado válido contra man-in-the-middle.
- O **fallback tolerante** (`CERT_NONE`) é **escopado**: só está disponível para o
  cliente do **painel Xtream do usuário** (`HttpClient(allow_insecure_fallback=True)`,
  usado só pelo `XtreamClient`) e para o **XMLTV** (que vem do mesmo painel). O
  provedor **Claro TV+** fica **sempre estrito** — um MITM não consegue forçá-lo
  a desligar a verificação.
- O fallback só dispara em **falha de verificação de certificado**
  (`ssl.SSLCertVerificationError`), não em erros de handshake/protocolo, para não
  alargar a janela de exposição. Regressão coberta por `tests/test_http_tls.py`.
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

- `app/lan_sync.py` descobre aparelhos por UDP e troca **favoritos e progresso** por TCP na
  rede local, no mesmo protocolo (v3) do app sXtream.
- Tudo é cifrado e autenticado com AES-256-GCM. A chave sai do usuário e da senha da conta:
  quem não tem os dois não lê nem altera nada. Os aparelhos da conta confiam uns nos outros.
- O log mostra só contagens, nunca dados da conta.

## Limites de recurso

- Respostas HTTP limitadas (64 MB no cliente geral; tetos próprios no EPG).
- Parsing de catálogo e EPG com limites de memória e de itens.

## Dependências

- O add-on usa **somente a stdlib** do Python do Kodi (sem pip). Ferramentas de
  desenvolvimento (`scripts/`) podem usar libs externas (ex.: Pillow), que nunca
  são embarcadas.
