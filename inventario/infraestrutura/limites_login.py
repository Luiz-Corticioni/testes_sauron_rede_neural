"""Reserva tentativas antes de autenticar, sem segurar lock durante hash/sleep.

Instâncias web/CLI devem usar o mesmo banco. SQLite continua limitado a um host;
PostgreSQL usa a trava transacional compartilhada já adotada pela aplicação.
"""
from datetime import timedelta
import hashlib
import uuid
from django.db import transaction
from django.utils import timezone
from inventario.models import LimiteLogin
from inventario.infraestrutura.auditoria import travar_escrita

JANELA = 900
LIMITE_PAR = 5
LIMITE_IP = 20


def digest(texto):
    return hashlib.sha256(texto.encode()).hexdigest()


def reservar(nome, origem):
    nome = nome[:150].strip().casefold()
    chaves = ('par:' + digest(nome + '|' + origem), 'ip:' + digest(origem), 'usuario:' + digest(nome))
    agora = timezone.now()
    with transaction.atomic():
        travar_escrita()
        LimiteLogin.objects.filter(expira_em__lte=agora).delete()
        padrao = {'expira_em': agora + timedelta(seconds=JANELA)}
        ip = LimiteLogin.objects.get_or_create(chave=chaves[1], defaults=padrao)[0]
        if not isinstance(ip.usuarios, list) or len(ip.usuarios) >= LIMITE_IP:
            return None
        par = LimiteLogin.objects.get_or_create(chave=chaves[0], defaults=padrao)[0]
        if not isinstance(par.reservas_pendentes, list) or par.quantidade >= LIMITE_PAR:
            return None
        usuario = LimiteLogin.objects.get_or_create(chave=chaves[2], defaults=padrao)[0]
        token = uuid.uuid4().hex
        par.quantidade += 1
        par.reservas_pendentes = [*par.reservas_pendentes, token]
        usuario.quantidade = min(usuario.quantidade + 1, 1_000_000_000)
        ip.usuarios = sorted(set(ip.usuarios) | {digest(nome)})
        for registro in (par, ip, usuario):
            registro.save()
        return {'chaves': chaves, 'usuario_hash': digest(nome), 'falhas': par.quantidade,
                'globais': usuario.quantidade, 'geracao': str(par.geracao), 'token': token,
                'geracao_ip': str(ip.geracao), 'geracao_usuario': str(usuario.geracao)}


def concluir(reserva, sucesso):
    # A reserva já contabiliza falhas mesmo se o processo terminar antes daqui.
    with transaction.atomic():
        travar_escrita()
        par, ip, usuario = reserva['chaves']
        atual = LimiteLogin.objects.filter(chave=par).first()
        if (atual is None or str(atual.geracao) != reserva.get('geracao')
                or not isinstance(atual.reservas_pendentes, list)
                or reserva.get('token') not in atual.reservas_pendentes):
            return  # Resposta antiga não pode limpar uma nova janela.
        atual.reservas_pendentes.remove(reserva['token'])
        if not sucesso:
            atual.save(update_fields=['reservas_pendentes'])
            return
        atual.quantidade = max(0, atual.quantidade - 1)
        if atual.quantidade:
            atual.save(update_fields=['quantidade', 'reservas_pendentes'])
        else:
            atual.delete()
        registro = LimiteLogin.objects.filter(chave=usuario).first()
        if registro and str(registro.geracao) == reserva.get('geracao_usuario'):
            registro.quantidade = max(0, registro.quantidade - 1)
            registro.save(update_fields=['quantidade'])
        registro = LimiteLogin.objects.filter(chave=ip).first()
        if registro and not atual.quantidade and str(registro.geracao) == reserva.get('geracao_ip'):
            registro.usuarios = [u for u in registro.usuarios if u != reserva['usuario_hash']]
            registro.save(update_fields=['usuarios'])
