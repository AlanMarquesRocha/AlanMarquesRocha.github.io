# Política de segurança

Este repositório gera o site acadêmico do Prof. Alan Rocha (<https://alanmarquesrocha.github.io/>) e guarda os materiais públicos das disciplinas.

## Como relatar uma vulnerabilidade

Use o **relato privado** do GitHub: aba **Security** → **Report a vulnerability**
(<https://github.com/AlanMarquesRocha/AlanMarquesRocha.github.io/security/advisories/new>).
O relato fica visível apenas para o mantenedor.

**Não abra issue pública** para vulnerabilidades ainda não corrigidas, nem para relatar dados pessoais publicados por engano. Nesses casos, use o relato privado.

Ao relatar, descreva:
- a página ou o arquivo afetado;
- como reproduzir o problema;
- o impacto esperado.

Não inclua dados pessoais de terceiros nem segredos completos: basta indicar onde estão.

## O que está no escopo

- O site publicado em `alanmarquesrocha.github.io` (versão atual da branch `main`).
- O gerador do site (`site/`) e o fluxo de publicação (`.github/workflows/`).
- Dados pessoais ou credenciais publicados por engano nos materiais.

Fora do escopo:
- serviços de terceiros, como GitHub Pages, Web3Forms, Lattes e ORCID, que devem ser relatados aos próprios responsáveis;
- relatórios automáticos sem demonstração de impacto;
- ausência de cabeçalhos HTTP que o GitHub Pages não permite configurar.

## Testes

Não faça testes de carga, varreduras automatizadas intensas nem envios repetidos pelo formulário de contato. Não tente acessar contas ou dados de outras pessoas. Testes de boa-fé, dentro destes limites, são bem-vindos.

## Resposta

O relato será confirmado assim que possível. A correção é priorizada pela gravidade. Se o problema envolver dados pessoais, ele será tratado conforme a LGPD, com apoio da instituição quando necessário.

---

**English:** please report vulnerabilities privately through GitHub (**Security** → **Report a vulnerability**), not in public issues. Do not run load tests or automated scans against the site or the contact form.
