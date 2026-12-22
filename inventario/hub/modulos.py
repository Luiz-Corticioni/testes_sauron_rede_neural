"""Catálogo de áreas existentes; cada acesso mantém suas próprias permissões."""
from inventario.aplicacao.cobertura import LEITURA as COBERTURA
from inventario.aplicacao.documentos import ESCRITA as DOCUMENTOS_ESCRITA, LEITURA as DOCUMENTOS
from inventario.aplicacao.fair import LEITURA as FAIR
from inventario.aplicacao.investigacoes import LEITURA as INVESTIGACOES
from inventario.aplicacao.relacoes import LEITURA as RELACOES
from inventario.aplicacao.visao_executiva import LEITURA as EXECUTIVO

RISCO = ('inventario.view_ativo', 'inventario.view_vulnerabilidade',
         'inventario.view_incidencia', 'inventario.view_dependencia')
FILA = ('inventario.view_incidencia', 'inventario.view_ativo', 'inventario.view_vulnerabilidade')

# Nome, função, explicação e acessos (título, rota, permissões).
MODULOS = (
    ('Skopos', 'Panorama', 'Visão geral do ambiente e dos riscos calculados.', (
        ('Visão geral', 'dashboard', RISCO),)),
    ('Atlas', 'Inventário e serviços', 'Ativos, componentes e serviços declarados.', (
        ('Ativos', 'ativos', ('inventario.view_ativo',)),
        ('Software', 'software', ('inventario.view_software',)),
        ('Serviços de negócio', 'servicos_negocio', (*COBERTURA, 'inventario.view_serviconegocio')))),
    ('Lumen', 'Fontes e evidências', 'Atualidade das fontes e documentos importados.', (
        ('Estado das fontes', 'estado_fontes', ('inventario.view_vulnerabilidade',)),
        ('CVE e KEV', 'cves', ('inventario.view_vulnerabilidade',)),
        ('Documentos SBOM e VEX', 'documentos', DOCUMENTOS),
        ('Comparar relatórios de scanner', 'scanner_comparar', DOCUMENTOS))),
    ('Krisis', 'Prioridades e decisões', 'Triagem consultiva e vulnerabilidades cadastradas.', (
        ('Fila de decisões', 'fila_decisoes', FILA),
        ('Vulnerabilidades', 'vulnerabilidades', ('inventario.view_vulnerabilidade',)),
        ('Incidências', 'incidencias', ('inventario.view_incidencia',)))),
    ('Mneme', 'Investigações', 'Abra uma incidência para acessar sua trilha investigativa.', (
        ('Escolher incidência', 'incidencias', INVESTIGACOES),)),
    ('Nexus', 'Grafos e relações', 'Relações declaradas, escopo e cobertura.', (
        ('Grafo de relações', 'grafo_relacoes', RELACOES),
        ('Relações por camada', 'relacoes', RELACOES),
        ('Cobertura de evidências', 'qualidade_relacoes', COBERTURA))),
    ('Tyche', 'Cenários financeiros', 'Simulações e sensibilidade conforme premissas declaradas.', (
        ('Monte Carlo', 'montecarlo', RISCO),
        ('Cenários FAIR', 'fair_lista', FAIR),
        ('Cenários financeiros', 'cenarios_financeiros', ('inventario.view_ativo', 'inventario.view_cenariofinanceiro')))),
    ('Praxis', 'Tratamento', 'Acompanhe decisões e ações humanas nas incidências.', (
        ('Incidências', 'incidencias', ('inventario.view_incidencia',)),
        ('Alertas e decisões', 'alertas', ('inventario.view_alerta', *FILA)))),
    ('Logos', 'Relatórios', 'Comunicação executiva a partir dos registros disponíveis.', (
        ('Visão executiva', 'visao_executiva', EXECUTIVO),)),
    ('Lab', 'Laboratórios', 'Recursos exploratórios e educacionais; não comprovam eventos reais.', (
        ('Modo Euler', 'modo_euler', RISCO),
        ('Sistema imune', 'imune', ('inventario.view_sugestaoimune', 'inventario.view_anticorpo', 'inventario.view_tolerancia')),
        ('Sensores de isca', 'honeypot', ('inventario.view_ativo', 'inventario.view_sensorhoneypot', 'inventario.view_eventohoneypot')))),
    ('Core', 'Operação e administração', 'Orientação, auditoria e acesso à API conforme permissões.', (
        ('Guia rápido', 'guia', ()),
        ('Auditoria', 'auditoria', ('inventario.view_registroauditoria',)),
        ('Documentação da API', 'api_v1_docs', ('inventario.view_ativo',)))),
)


def modulos_visiveis(usuario):
    resultado = []
    for nome, funcao, descricao, acessos in MODULOS:
        visiveis = [{'titulo': titulo, 'rota': rota} for titulo, rota, permissoes in acessos
                    if usuario.has_perms(permissoes)]
        if visiveis:
            resultado.append({'nome': nome, 'slug': nome.lower(), 'funcao': funcao, 'descricao': descricao, 'acessos': visiveis})
    return resultado


# Percursos de navegação: as etapas apontam para operações existentes e não
# transportam seleção, dados ou decisões automaticamente entre as áreas.
PERCURSOS = (
    ('Evidência até decisão', 'Da identificação do ativo à revisão humana.', (
        ('Identificar o ativo', 'Confira o cadastro que receberá a evidência.', 'ativos', ('inventario.view_ativo',)),
        ('Importar relatório', 'Envie e revise um relatório offline associado ao ativo.', 'scanner_importar', DOCUMENTOS_ESCRITA),
        ('Priorizar a incidência', 'Consulte a fila; a importação não confirma tratamento.', 'fila_decisoes', FILA),
        ('Investigar e registrar', 'Abra uma incidência para acessar sua trilha investigativa.', 'incidencias', INVESTIGACOES),
    )),
    ('Contexto até análise', 'Relacione serviços, dependências e premissas para uma discussão de impacto.', (
        ('Identificar serviços', 'Confira serviços e perímetros declarados.', 'servicos_negocio', (*COBERTURA, 'inventario.view_serviconegocio')),
        ('Explorar relações', 'Examine o grafo e a evidência das relações declaradas.', 'grafo_relacoes', RELACOES),
        ('Explorar cenários', 'Informe e revise as premissas antes de simular.', 'montecarlo', RISCO),
        ('Comunicar resultados', 'Consulte a visão executiva com suas limitações.', 'visao_executiva', EXECUTIVO),
    )),
)


def percursos_visiveis(usuario):
    resultado = []
    for titulo, descricao, etapas in PERCURSOS:
        itens = [{'titulo': nome, 'descricao': texto, 'rota': rota if usuario.has_perms(permissoes) else None}
                 for nome, texto, rota, permissoes in etapas]
        if any(item['rota'] for item in itens):
            resultado.append({'titulo': titulo, 'descricao': descricao, 'etapas': itens})
    return resultado
