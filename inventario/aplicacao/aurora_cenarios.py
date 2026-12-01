"""Dois inventários fictícios com produtos e avisos públicos rastreáveis."""

from datetime import date
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import uuid

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone

from inventario.aplicacao.demo_realista import FONTE
from inventario.aplicacao.operacao import alterar_status, decidir_pendencia
from inventario.models import Ativo, Dependencia, Incidencia, ObservacaoEPSS, Sala, Software, Vulnerabilidade


# Versões corrigidas dizem respeito apenas aos avisos selecionados, não a todas
# as vulnerabilidades existentes ou ao suporte atual de cada produto.
PERFIS = (
    ("cisco", 8, "4", "Switch Cisco", "Cisco", "Catalyst 9300", "IOS XE", "17.9.3", "17.9.4a"),
    ("paloalto", 8, "5", "Firewall GlobalProtect", "Palo Alto Networks", "PA-3220", "PAN-OS", "10.2.8", "10.2.8-h3"),
    ("apache", 10, "7", "Servidor Apache", "Apache", "HTTP Server", "Apache HTTP Server", "2.4.50", "2.4.54"),
    ("postgres", 8, "8", "Banco PostgreSQL", "PostgreSQL", "PostgreSQL", "PostgreSQL", "13.2", "13.13"),
    ("nginx", 5, "7", "Proxy NGINX", "F5", "NGINX", "NGINX", "1.18.0", "1.22.1"),
    ("huawei", 5, "4", "Switch Huawei", "Huawei", "S12700", "VRP", "V200R010C00", "V200R010C00+V200R010SPH017"),
    ("libpq", 6, "9", "Cliente PostgreSQL", "PostgreSQL", "libpq", "PostgreSQL libpq", "13.2", "13.13"),
)


@lru_cache(maxsize=1)
def catalogo():
    caminho = Path(__file__).with_name("aurora_cves.json")
    return json.loads(caminho.read_text(encoding="utf-8"))


def _registrar_epss(vulnerabilidade, aviso):
    data = date.fromisoformat(aviso["epss_data"])
    if data > timezone.now().date():
        return
    dados = {"epss": aviso["epss"], "percentil": aviso["percentil"], "data": aviso["epss_data"], "modelo": ""}
    assinatura = hashlib.sha256(json.dumps(dados, sort_keys=True, allow_nan=False).encode()).hexdigest()
    observacao = ObservacaoEPSS.objects.create(cve_id=vulnerabilidade.cve_id, data=data,
        epss=aviso["epss"], percentil=aviso["percentil"], assinatura=assinatura)
    vulnerabilidade.epss = observacao.epss
    vulnerabilidade.epss_data = observacao.data
    vulnerabilidade.epss_observacao = observacao
    vulnerabilidade.save(update_fields=["epss", "epss_data", "epss_observacao"])


def _atores_demo():
    grupo = Group.objects.get(name="Gerentes")
    atores = []
    for papel in ("solicitante", "aprovador"):
        usuario = get_user_model().objects.create(username=f"aurora_{papel}_{uuid.uuid4().hex[:8]}")
        usuario.set_unusable_password()
        usuario.save()
        usuario.groups.add(grupo)
        atores.append(usuario)
    return atores


def _corrigir(incidencia, atores, versao):
    evidencia = f"SIMULAÇÃO: atualização hipotética para {versao}; não é evidência real."
    primeira = alterar_status(incidencia.pk, "CORRIGIDA", atores[0], evidencia=evidencia)
    if primeira.decisao_pendente:
        decidir_pendencia(incidencia.pk, True, atores[1])


def criar_cenario(cenario):
    if cenario not in ("conturbado", "controlado"):
        raise ValueError("Cenário Aurora desconhecido.")
    dados = catalogo()
    avisos = dados["avisos"]
    sala = Sala.objects.create(id="SALA-AURORA", nome="Aurora — empresa fictícia", tipos_permitidos=list("123456789"))
    vulnerabilidades = {}
    for indice, aviso in enumerate(avisos, 1):
        v = Vulnerabilidade.objects.create(
            id=f"VUL-AURORA-{indice:04}", cve_id=aviso["cve"], categoria=aviso["categoria"],
            descricao=aviso["descricao"], cvss=aviso["cvss"], cvss_versao=aviso["cvss_versao"],
            cvss_vetor=aviso["cvss_vetor"], fonte=FONTE, referencias=aviso["referencias"],
            kev=aviso["kev"], kev_adicionada_em=date.fromisoformat(aviso["kev_adicionada_em"]) if aviso["kev_adicionada_em"] else None,
            kev_prazo=date.fromisoformat(aviso["kev_prazo"]) if aviso["kev_prazo"] else None,
            uso_ransomware=aviso["uso_ransomware"],
        )
        _registrar_epss(v, aviso)
        vulnerabilidades[aviso["cve"]] = v

    atores = _atores_demo() if cenario == "controlado" else None
    ativos_por_perfil = {}
    for chave, quantidade, tipo, nome, fabricante, modelo, produto, vulneravel, corrigido in PERFIS:
        ativos_por_perfil[chave] = []
        avisos_produto = [aviso for aviso in avisos if aviso["produto"] == chave]
        for indice in range(quantidade):
            corrigido_no_cenario = cenario == "controlado" and indice > 0
            versao = corrigido if corrigido_no_cenario else vulneravel
            exposto = (cenario == "conturbado" and chave in {"cisco", "paloalto", "apache", "nginx"} and indice < 3)
            if cenario == "controlado" and corrigido_no_cenario and chave in {"paloalto", "apache", "nginx"} and indice == 1:
                exposto = True
            numero = sum(len(lista) for lista in ativos_por_perfil.values()) + 1
            ativo = Ativo.objects.create(tipo=tipo, nome=f"DEMO · {nome} — unidade {indice + 1:02}",
                fabricante=fabricante, modelo=modelo, sistema_operacional=produto, versao=versao,
                sala=sala, ip=f"192.0.2.{numero}", exposto_internet=exposto, criticidade=4 if chave in {"cisco", "paloalto", "postgres"} else 3,
                responsavel="Equipe Aurora fictícia", atributos={"origem": "simulação universitária",
                    "cenario_aurora": cenario, "funcao": nome, "unidade": indice + 1,
                    "configuracao": "condições das incidências são hipóteses; não representam detecção real"})
            ativos_por_perfil[chave].append(ativo)
            software = Software.objects.create(ativo=ativo, nome=produto, fornecedor=fabricante, versao=versao)
            for aviso in avisos_produto:
                incidencia = Incidencia.objects.create(id=f"INC-AURORA-{numero:03}-{aviso['cve'][4:]}",
                    ativo=ativo, vulnerabilidade=vulnerabilidades[aviso["cve"]],
                    software=None if corrigido_no_cenario else software, versao_afetada=vulneravel,
                    status="TRATAMENTO" if cenario == "conturbado" and indice % 4 == 3 else "ABERTA",
                    observacoes="SIMULAÇÃO: versão e configuração hipotéticas. " + aviso["condicao"])
                if corrigido_no_cenario:
                    _corrigir(incidencia, atores, corrigido)

    # Direção: o consumidor depende de um fornecedor. Os pesos são fictícios.
    switches = ativos_por_perfil["cisco"]
    for chave, grupo in ativos_por_perfil.items():
        if chave == "cisco":
            continue
        for indice, ativo in enumerate(grupo):
            Dependencia.objects.create(dependente=ativo, fornecedor=switches[indice % len(switches)], peso=.14,
                                       descricao="Demonstração: dependência hipotética do núcleo de rede")
            if chave in {"apache", "nginx", "libpq"}:
                fornecedores = ativos_por_perfil["postgres"] if chave in {"apache", "libpq"} else ativos_por_perfil["apache"]
                Dependencia.objects.create(dependente=ativo, fornecedor=fornecedores[indice % len(fornecedores)], peso=.16,
                                           descricao="Demonstração: dependência hipotética de serviço")
