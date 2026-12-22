from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model
import hmac
from django.shortcuts import redirect, render
from django.utils import timezone
from django.db import transaction
from django.views.decorators.http import require_http_methods
from django_otp import login as login_otp
from django_otp.plugins.otp_totp.models import TOTPDevice
from inventario.aplicacao.mfa_email import (
    configuracao_valida,
    desafio_pendente,
    email_valido,
    enviar_codigo,
    verificar_codigo,
    mascarar,
    ErroMFAEmail,
)
from inventario.infraestrutura.auditoria import registrar_evento
from inventario.seguranca_mfa import usuario_privilegiado


@login_required
@require_http_methods(["GET", "POST"])
def verificar_mfa(request):
    erro = ""
    aviso = ""
    dispositivos = TOTPDevice.objects.filter(user=request.user)
    if request.method == "POST":
        acao = request.POST.get("acao", "totp")
        if acao == "enviar_email":
            try:
                request.session["sauron_email_desafio"] = enviar_codigo(request.user)
                aviso = "O servidor de e-mail aceitou o envio. Confira sua caixa de entrada e spam."
            except ErroMFAEmail as exc:
                erro = str(exc)
        elif acao == "verificar_email":
            dispositivo = verificar_codigo(
                request.user,
                request.session.get("sauron_email_desafio", ""),
                request.POST.get("token", ""),
                request.POST.get("password", ""),
            )
            if dispositivo:
                request.session.pop("sauron_email_desafio", None)
                login_otp(request, dispositivo)
                request.session["sauron_mfa_privilegiado"] = usuario_privilegiado(request.user)
                request.session["sauron_reauth_em"] = timezone.now().timestamp()
                return redirect("/")
            erro = "Senha ou código de e-mail inválido, expirado ou bloqueado. Confira os dados e tente novamente."
        elif acao == "totp":
            identificador = request.POST.get("dispositivo", "")
            identificador_valido = identificador.isascii() and identificador.isdigit() and len(identificador) < 19
            candidato = dispositivos.filter(pk=int(identificador)).first() if identificador_valido else None
            pode_verificar = bool(candidato and candidato.verify_is_allowed()[0])
            credencial = (get_user_model().objects.filter(pk=request.user.pk, is_active=True).only("password").first()
                          if pode_verificar else None)
            senha_valida = bool(credencial and credencial.check_password(request.POST.get("password", "")))
            with transaction.atomic():
                # Em SQLite, obtenha a trava de escrita antes de contar tentativas.
                from inventario.infraestrutura.auditoria import travar_escrita

                travar_escrita()
                device = (
                    dispositivos.select_for_update().filter(pk=int(identificador)).first()
                    if identificador_valido else None
                )
                senha_atual = get_user_model().objects.filter(pk=request.user.pk, is_active=True).values_list("password", flat=True).first()
                senha_valida = bool(senha_valida and senha_atual and hmac.compare_digest(senha_atual, credencial.password))
                if device and pode_verificar and not senha_valida and device.verify_is_allowed()[0]:
                    device.throttle_increment()
                if device and senha_valida and device.verify_token(request.POST.get("token", "")):
                    if not device.confirmed:
                        device.confirmed = True
                        device.save(update_fields=["confirmed"])
                    login_otp(request, device)
                    request.session["sauron_mfa_privilegiado"] = usuario_privilegiado(request.user)
                    request.session["sauron_reauth_em"] = timezone.now().timestamp()
                    registrar_evento("MFA_VERIFICADO", "Autenticacao", request.user.username)
                    return redirect("/")
            erro = "Senha ou código do autenticador inválido ou expirado; aguarde e tente novamente com um código novo."
        else:
            erro = "Escolha um método de verificação válido."
    try:
        configuracao_valida()
        configurado = True
    except ErroMFAEmail:
        configurado = False
    return render(
        request,
        "inventario/mfa.html",
        {
            "dispositivos": dispositivos,
            "erro": erro,
            "aviso": aviso,
            "email_valido": email_valido(request.user.email),
            "email_mascarado": mascarar(request.user.email),
            "email_configurado": configurado,
            "privilegiado": usuario_privilegiado(request.user),
            "email_pendente": bool(
                request.session.get("sauron_email_desafio")
                and request.session.get("sauron_email_desafio") == desafio_pendente(request.user)
            ),
        },
    )
