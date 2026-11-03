# ADR 001 — Autenticação por token estático em vez de JWT

- **Status:** aceito
- **Data:** 2026-11-03
- **Contexto do projeto:** desafio técnico de backend para cadastro de voluntários

## Contexto

O padrão `api-fastapi` adota JWT com `OAuth2PasswordBearer`, hash de senha e uma
entidade de usuário. O contrato deste desafio, porém, define uma API administrativa
protegida por um único token Bearer estático (`VOLUNTEER_API_TOKEN`), sem cadastro,
login, papéis ou qualquer tabela de usuários.

Criar usuários, fluxo de login e JWT introduziria entidades e endpoints que o
contrato não pede, além de exigir decisões de produto (quem cria contas, como
recuperar senha, quais papéis existem) que não foram especificadas.

## Decisão

1. Manter o contrato de token Bearer estático, com o valor vindo de
   `VOLUNTEER_API_TOKEN` via `pydantic-settings`.
2. Comparar o token recebido com `hmac.compare_digest` (tempo constante).
3. Responder `401` com `WWW-Authenticate: Bearer` quando o cabeçalho estiver ausente
   ou o token for inválido.
4. Manter `SECRET_KEY` no contrato de configuração e no `compose.yaml`, exigida na
   implantação, mas ainda não consumida pela aplicação. Ela passa a ser usada se e
   quando houver emissão de tokens por usuário.
5. Não persistir o token no banco nem em log; ele existe apenas no ambiente.

## Consequências

- O contrato do desafio é preservado e o escopo permanece auditável.
- Não há identidade por requisição, trilha de auditoria por usuário, revogação
  individual nem expiração automática; a rotação do token é manual e afeta todos os
  clientes.
- O token é administrativo e não deve ser embutido em aplicações de navegador,
  repositórios, logs ou mensagens.
- Uma evolução para JWT exigirá uma tabela `users`, hash de senha com
  `pwdlib[argon2]`, endpoints de autenticação e uma dependência `get_current_user`;
  a dependência `require_api_token` pode coexistir como credencial de serviço.

## Alternativas rejeitadas

- **Inventar usuários/JWT:** amplia o escopo e quebra o contrato sem requisito.
- **Guardar hash do token no banco:** não há usuário ao qual associá-lo; apenas
  desloca o segredo sem ganho de identidade.
- **Token em query string:** vaza em logs, histórico e proxies.
