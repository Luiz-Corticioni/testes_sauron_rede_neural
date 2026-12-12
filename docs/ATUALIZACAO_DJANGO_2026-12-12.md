# Atualização de segurança do Django — 12/12/2026

O CI identificou falha na auditoria de dependências. A reprodução local com
`pip-audit` apontou sete avisos para Django 5.2.19. A [publicação oficial do
Django de 02/12/2026](https://www.djangoproject.com/weblog/2026/dec/02/security-releases/)
lista as correções em 5.2.20; os requisitos desta branch foram atualizados para
essa versão da mesma série. O alerta de pacote não comprova, por si só, que um
fluxo específico do Alethion seja explorável.

O comunicado também informa que respostas já armazenadas em caches
potencialmente afetados não são invalidadas automaticamente. Na implantação,
o responsável deve identificar e limpar os caches potencialmente afetados de
forma adequada ao ambiente, após avaliar efeitos e preservar dados necessários;
não apague indiscriminadamente volumes, bancos ou backups. Esta alteração não
foi implantada no servidor universitário. Validação local e CI não substituem
análise de exposição, atualização de uma instalação real ou novas auditorias.
