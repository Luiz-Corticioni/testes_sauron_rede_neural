"""Modelos SQL separados por responsabilidade; API pública preservada."""

from inventario.models.base import ModeloAuditavel, TravaDominio, ContadorAtivo, VersaoInventario
from inventario.models.salas import Sala
from inventario.models.ativos import Ativo
from inventario.models.vulnerabilidades import Vulnerabilidade
from inventario.models.incidencias import IncidenciasQuerySet, Incidencia
from inventario.models.dependencias import Dependencia
from inventario.models.operacionais import Incidente, CertificadoDigital, Software, Alerta
from inventario.models.imune import Anticorpo, Tolerancia, SugestaoImune
from inventario.models.historico import HistoricoIncidencia, SnapshotRisco, RegistroAuditoria

from inventario.models.mfa_email import DispositivoEmail

from inventario.models.limites_login import LimiteLogin

from inventario.models.epss import ObservacaoEPSS

from inventario.models.ssvc import AvaliacaoSSVC

from inventario.models.documentos import DocumentoInventario, ItemSBOM, AvisoSBOM, RevisaoAliasSBOM, AchadoComponente, DeclaracaoVEX
from inventario.models.relacoes import RelacaoAtivos
from inventario.models.cobertura import PerimetroRelacoes, MembroPerimetro, RevisaoCobertura

from inventario.models.honeypot import SensorHoneypot, EventoHoneypot, RevisaoEventoHoneypot, PoliticaRetencaoHoneypot
from inventario.models.cenario_financeiro import CenarioFinanceiro, ExecucaoSensibilidade
from inventario.models.scanner import (RelatorioScanner, RevisaoAchadoScanner, ArquivoRelatorioScanner,
    DecisaoAchadoScanner, IdentificadoresArquivoScanner, AliasScanner, RevisaoAliasScanner)
from inventario.models.fair import CenarioFAIR, ExecucaoFAIR
from inventario.models.servicos_negocio import ServicoNegocio
from inventario.models.credenciais_api import CredencialAPI, LimiteOrigemAPI
from inventario.models.perda_financeira import PerdaFinanceira
from inventario.models.observacao import ObservacaoImportada, RevisaoObservacao, PoliticaRetencaoObservacoes, ReconciliacaoObservacao
from inventario.models.remediacao import SugestaoCorrecao, TicketRemediacao, VerificacaoTicket
from inventario.models.politica_fila import PoliticaFila
from inventario.models.investigacao import Investigacao, RegistroInvestigacao
from inventario.models.comparacao_montecarlo import ComparacaoMonteCarlo
