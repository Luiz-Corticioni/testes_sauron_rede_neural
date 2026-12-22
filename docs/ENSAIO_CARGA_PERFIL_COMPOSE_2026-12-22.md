# Autenticação sob os limites do Compose — 22/12/2026

Foram executadas duas rajadas de 100 fluxos sintéticos sobre o código
`9b04d76`. A aplicação usou uma CPU, 512 MiB, `/dev/shm` de 64 MiB e Gunicorn
com um worker, duas threads e timeout 60 s, correspondentes aos valores de
`compose.postgres.yaml` e `entrypoint.sh`. O gerador foi executado em container
separado com duas CPUs e 512 MiB; PostgreSQL 16.16 ficou em rede interna sem
limite próprio. A imagem local de teste usou Python 3.12.16, Django 5.2.20 e
Gunicorn 23.0.0, com o código montado em leitura. O cliente acessou loopback
no namespace de rede do servidor; não havia portas publicadas no host.

Esta é uma reprodução dos limites e parâmetros, **não uma execução integral
do Compose de produção**: a imagem local não foi reconstruída, não havia
proxy, TLS, agendador ou dados organizacionais, e o banco usou papel com
privilégios de migração. A preparação aplicou as migrações, coletou estáticos
e verificou templates antes das cargas.

| Medida | Primeira rajada | Segunda rajada |
|---|---:|---:|
| Fluxos com resultado esperado | 100/100 | 100/100 |
| Duração total | 90,52 s | 90,17 s |
| P95 do fluxo completo | 90,45 s | 90,00 s |

Cada fluxo autentica senha e TOTP, acessa o guia e verifica administração
permitida para quatro administradores e negada para 96 operadores. O tempo do
fluxo começa antes do primeiro GET e inclui a barreira de sincronização. As
duas rajadas reutilizaram banco e contas, com espera superior a 35 segundos
entre elas; a saída detalhada da primeira não foi preservada. A segunda está
disponível em [agregados da repetição](resultados/carga-postgres-perfil-compose-2026-12-22.json).

Na segunda rajada, as 600 requisições foram pareadas por ID efêmero, sem
faltantes ou pares inconsistentes. Os P95 da diferença entre tempo do cliente
e intervalo registrado pelo Gunicorn foram 35,26 s no POST de senha, 35,54 s
no GET de MFA, 36,69 s no POST de MFA e 36,60 s no GET do guia. Essa diferença
inclui cliente, transporte e espera fora da medição do worker; não identifica
uma fila específica. A correlação é calculada por requisição antes dos
percentis, que não devem ser somados.

O pico cumulativo do cgroup da aplicação, incluindo preparação e ambas as
rajadas, foi 329.670.656 bytes (314,4 MiB); `memory.events` registrou zero
eventos `oom` e `oom_kill`. A auditoria foi verificada como íntegra sem âncora
externa. O log e as credenciais sintéticas foram removidos com o ambiente.

Os tempos observados são altos para uma rajada desse porte. A amostra não
estabelece uma meta de aceitação, capacidade sustentada, causa única ou
desempenho do servidor universitário. O cliente, servidor e banco compartilham
recursos físicos, os dados são pequenos e as requisições usam um único IP. Não
foram medidos usuários em ritmo normal, SMTP, importações, simulações, escrita
mista, TLS, múltiplas máquinas nem acesso real pela rede. Novos ensaios devem
variar carga e configuração com repetições e monitorar filas e recursos antes
de alterar os limites ou os controles de autenticação.
