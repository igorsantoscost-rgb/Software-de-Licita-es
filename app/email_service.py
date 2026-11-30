"""
Servico de envio de e-mails via Resend.
Remetente fixo: contato@licitabidfy.com.br

Gatilhos:
  1. Nova licitacao cadastrada -> email pro cliente e assessores
  2. Lembrete 1 dia antes do pregao -> email pro cliente
  3. Assessor comenta -> email pro cliente
"""

import os
import logging
import requests
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "")
REMETENTE = "Bidfy <contato@licitabidfy.com.br>"
BASE_URL = os.environ.get("BASE_URL", "https://licitabidfy.com.br")


def _enviar(destinatarios, assunto, html, anexos=None):
    """Envia um e-mail via Resend API. Retorna True se deu certo.
    anexos: lista de (nome_do_arquivo, caminho_no_disco)."""
    if not RESEND_API_KEY:
        logger.warning("RESEND_API_KEY nao configurada — e-mail nao enviado.")
        return False
    if not destinatarios:
        return False
    # Garante lista
    if isinstance(destinatarios, str):
        destinatarios = [destinatarios]
    try:
        corpo = {
            "from": REMETENTE,
            "to": destinatarios,
            "subject": assunto,
            "html": html,
        }
        if anexos:
            import base64
            corpo["attachments"] = []
            for nome, caminho in anexos:
                with open(caminho, "rb") as f:
                    corpo["attachments"].append({
                        "filename": nome,
                        "content": base64.b64encode(f.read()).decode("ascii"),
                    })
        resp = requests.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {RESEND_API_KEY}"},
            json=corpo,
            timeout=60 if anexos else 15,
        )
        if resp.status_code in (200, 201):
            logger.info(f"E-mail enviado para {destinatarios}: {assunto}")
            return True
        else:
            logger.error(f"Resend erro {resp.status_code}: {resp.text}")
            return False
    except Exception as e:
        logger.error(f"Erro ao enviar e-mail: {e}")
        return False


def _emails_do_cliente(cliente):
    """Retorna lista de e-mails dos usuarios vinculados ao cliente
    mais o email_contato cadastrado (se houver)."""
    if not cliente:
        return []
    emails = []
    # Email de contato do cadastro do cliente (campo de avisos)
    if cliente.email_contato:
        emails.append(cliente.email_contato)
    # Emails dos usuarios vinculados
    if cliente.usuarios:
        for u in cliente.usuarios:
            if u.email and u.email not in emails:
                emails.append(u.email)
    return emails


def _emails_assessores():
    """Retorna lista de e-mails de todos os assessores."""
    from app.models import User
    assessores = User.query.filter_by(perfil="assessor").all()
    return [u.email for u in assessores if u.email]


def _formatar_data(dt):
    """Formata datetime para exibicao amigavel."""
    if not dt:
        return "Nao definida"
    return dt.strftime("%d/%m/%Y as %H:%M")


def _template_base(conteudo):
    """Wrapper HTML com estilo Bidfy."""
    return f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
      <div style="background: #0d2b23; padding: 16px 24px; border-radius: 8px 8px 0 0; text-align: center;">
        <img src="{BASE_URL}/static/img/logo-bidfy-email.png" width="180" height="50" alt="BIDFY"
             style="display: inline-block; border: 0; color: #f6f5f2; font-size: 22px; font-weight: 700; letter-spacing: 1px;">
      </div>
      <div style="border: 1px solid #e5e7eb; border-top: none; border-radius: 0 0 8px 8px; padding: 24px;">
        {conteudo}
      </div>
      <p style="color: #9ca3af; font-size: 12px; text-align: center; margin-top: 16px;">
        Este e-mail foi enviado automaticamente pela plataforma Bidfy.<br>
        Nao responda a este e-mail.
      </p>
    </div>
    """


# ─── GATILHO 1: Nova licitacao cadastrada ────────────────────────────────────

def notificar_nova_licitacao(lic):
    """Envia e-mail para o cliente e assessores quando uma licitacao e criada."""
    cliente = lic.cliente
    destinatarios = _emails_do_cliente(cliente) + _emails_assessores()
    # Remove duplicatas mantendo ordem
    destinatarios = list(dict.fromkeys(destinatarios))
    if not destinatarios:
        return

    assunto = f"Nova licitacao cadastrada — {lic.orgao_licitante}"

    conteudo = f"""
    <h2 style="color: #14532d; margin-top: 0;">Nova Licitacao Cadastrada</h2>
    <p>Uma nova licitacao foi cadastrada para <strong>{cliente.nome}</strong>.</p>
    <table style="width: 100%; border-collapse: collapse; margin: 16px 0;">
      <tr><td style="padding: 8px; border-bottom: 1px solid #e5e7eb; color: #6b7280;">Orgao Licitante</td>
          <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; font-weight: 600;">{lic.orgao_licitante}</td></tr>
      <tr><td style="padding: 8px; border-bottom: 1px solid #e5e7eb; color: #6b7280;">Pregao</td>
          <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; font-weight: 600;">{lic.numero_pregao}</td></tr>
      <tr><td style="padding: 8px; border-bottom: 1px solid #e5e7eb; color: #6b7280;">UASG</td>
          <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; font-weight: 600;">{lic.uasg or '—'}</td></tr>
      <tr><td style="padding: 8px; border-bottom: 1px solid #e5e7eb; color: #6b7280;">Portal</td>
          <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; font-weight: 600;">{lic.portal or '—'}</td></tr>
      <tr><td style="padding: 8px; border-bottom: 1px solid #e5e7eb; color: #6b7280;">Data da Disputa</td>
          <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; font-weight: 600;">{_formatar_data(lic.data_disputa)}</td></tr>
    </table>
    <p><a href="{BASE_URL}/licitacoes/{lic.id}" style="background: #14532d; color: #fff; padding: 10px 20px;
        border-radius: 6px; text-decoration: none; display: inline-block;">Ver Licitacao</a></p>
    """
    _enviar(destinatarios, assunto, _template_base(conteudo))


# ─── Resumo diario para o cliente (unico e-mail de oportunidades) ────────────

STATUS_FORA_DO_RESUMO = ("sem participacao", "interesse nao manifestado", "cancelada", "revogada")


def _linhas_resumo(lics):
    from html import escape
    linhas = []
    for lic in lics:
        prazo = lic.prazo_precos.strftime("%d/%m às %Hh") if getattr(lic, "prazo_precos", None) else "—"
        valor = _brl(lic.valor_estimado) if lic.valor_estimado else "—"
        linhas.append(
            f'<tr><td style="padding:8px;border-bottom:1px solid #eef2ee;">'
            f'<a href="{BASE_URL}/licitacoes/{lic.id}" style="color:#14532d;font-weight:600;text-decoration:none;">'
            f'{escape(lic.orgao_licitante or "")}</a><br>'
            f'<span style="color:#6b7280;font-size:12px;">Pregão {escape(lic.numero_pregao or "")}'
            f'{" · " + escape(lic.portal) if lic.portal else ""}</span></td>'
            f'<td style="padding:8px;border-bottom:1px solid #eef2ee;white-space:nowrap;">{_formatar_data(lic.data_disputa).replace(" as ", " ")}</td>'
            f'<td style="padding:8px;border-bottom:1px solid #eef2ee;white-space:nowrap;text-align:right;">{valor}</td>'
            f'<td style="padding:8px;border-bottom:1px solid #eef2ee;white-space:nowrap;">{prazo}</td></tr>')
    return "".join(linhas)


def enviar_resumo_diario():
    """Um e-mail por cliente com as oportunidades criadas desde o ultimo resumo
    e as autorizacoes de acesso a portal aguardando resposta. Roda as 8h."""
    from html import escape
    from app.models import Cliente, Licitacao, SolicitacaoAcessoPortal
    from app import db
    agora = datetime.utcnow()
    enviados, clientes_com_novidade = 0, 0
    for cliente in Cliente.query.order_by(Cliente.nome).all():
        novas = Licitacao.query.filter(Licitacao.cliente_id == cliente.id,
                                       Licitacao.cliente_avisado_em.is_(None)).all()
        fora = [l for l in novas if l.status in STATUS_FORA_DO_RESUMO]
        novas = sorted([l for l in novas if l.status not in STATUS_FORA_DO_RESUMO],
                       key=lambda l: l.data_disputa or datetime.max)
        for l in fora:
            l.cliente_avisado_em = agora
        pendentes = SolicitacaoAcessoPortal.query.filter_by(cliente_id=cliente.id, status="pendente").all()
        if not novas and not pendentes:
            continue
        clientes_com_novidade += 1
        destinatarios = _emails_do_cliente(cliente)
        if not destinatarios:
            continue

        blocos = [f'<h2 style="color:#14532d;margin-top:0;">Resumo do dia</h2>'
                  f'<p>Olá, <strong>{escape(cliente.nome)}</strong>.</p>']
        if novas:
            blocos.append(
                f'<p>{"Uma nova oportunidade foi cadastrada" if len(novas) == 1 else f"{len(novas)} novas oportunidades foram cadastradas"} para você:</p>'
                '<table style="width:100%;border-collapse:collapse;font-size:13px;margin:12px 0;">'
                '<tr style="background:#f1f7f2;color:#14532d;text-align:left;">'
                '<th style="padding:8px;">Órgão</th><th style="padding:8px;">Disputa</th>'
                '<th style="padding:8px;text-align:right;">Valor estimado</th><th style="padding:8px;">Prazo p/ preços</th></tr>'
                + _linhas_resumo(novas) + '</table>')
        if pendentes:
            itens = "".join(
                f'<li style="margin-bottom:6px;"><a href="{BASE_URL}/licitacoes/{s.licitacao_id}" style="color:#14532d;">'
                f'{escape(s.portal)}</a>{" — " + escape(s.licitacao.orgao_licitante) if s.licitacao else ""}</li>'
                for s in pendentes)
            blocos.append(
                '<div style="background:#fff8e6;border:1px solid #f1d58a;border-radius:8px;padding:12px 16px;margin:16px 0;">'
                f'<strong>Autorização de acesso a portal aguardando sua resposta ({len(pendentes)})</strong>'
                f'<ul style="margin:8px 0 0;padding-left:18px;">{itens}</ul></div>')
        blocos.append(
            f'<a href="{BASE_URL}/painel" style="display:inline-block;background:#14532d;color:#fff;padding:12px 24px;'
            'border-radius:8px;text-decoration:none;font-weight:600;margin-top:8px;">Ir para o painel do Bidfy</a>')
        assunto = (f"Bidfy: {len(novas)} nova(s) oportunidade(s)" if novas
                   else "Bidfy: autorização de acesso a portal pendente")
        if _enviar(destinatarios, assunto, _template_base("".join(blocos))):
            enviados += 1
            for l in novas:
                l.cliente_avisado_em = agora
    db.session.commit()
    return {"clientes": clientes_com_novidade, "enviados": enviados}


# ─── GATILHO 2: Lembrete 1 dia antes do pregao ──────────────────────────────

def _tabela_pregoes_amanha(lics, mostrar_cliente):
    """Tabela com os pregoes de amanha; avisa itens sem valor minimo."""
    from html import escape
    td = 'style="padding:8px;border-bottom:1px solid #eef2ee;vertical-align:top;"'
    linhas = []
    for lic in lics:
        sem_valor = len([i for i in lic.itens if i.valor_minimo is None])
        aviso = (f'<span style="color:#b45309;font-weight:600;">{sem_valor} item(ns) sem valor mínimo</span>'
                 if sem_valor else '<span style="color:#15803d;">Parâmetros ok</span>')
        cliente = (f'<span style="color:#6b7280;font-size:12px;">{escape(lic.cliente.nome)}</span><br>'
                   if mostrar_cliente and lic.cliente else "")
        linhas.append(
            f'<tr><td {td}>{cliente}'
            f'<a href="{BASE_URL}/licitacoes/{lic.id}" style="color:#14532d;font-weight:600;text-decoration:none;">'
            f'{escape(lic.orgao_licitante or "")}</a><br>'
            f'<span style="color:#6b7280;font-size:12px;">Pregão {escape(lic.numero_pregao or "")}'
            f'{" · " + escape(lic.portal) if lic.portal else ""}</span></td>'
            f'<td {td}><strong style="color:#dc2626;">{lic.data_disputa.strftime("%H:%M")}</strong></td>'
            f'<td {td}>{aviso}</td></tr>')
    return ('<table style="width:100%;border-collapse:collapse;font-size:13px;margin:12px 0;">'
            '<tr style="background:#f1f7f2;color:#14532d;text-align:left;">'
            '<th style="padding:8px;">Licitação</th><th style="padding:8px;">Horário</th>'
            '<th style="padding:8px;">Valores mínimos</th></tr>' + "".join(linhas) + '</table>')


def enviar_lembretes_diarios():
    """Um unico e-mail por pessoa com todos os pregoes de amanha.
    O cliente recebe os dele; assessores recebem todos.
    Deve ser chamado uma vez por dia (ex: via cron as 8h)."""
    from app.models import Licitacao

    amanha = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    fim_amanha = amanha.replace(hour=23, minute=59, second=59)

    lics = Licitacao.query.filter(
        Licitacao.data_disputa >= amanha,
        Licitacao.data_disputa <= fim_amanha,
        Licitacao.status == "agendada",
    ).order_by(Licitacao.data_disputa).all()
    if not lics:
        return {"total": 0, "enviados": 0}

    # Quem recebe o que: cada e-mail -> conjunto de licitacoes
    por_email = {}
    for lic in lics:
        for e in _emails_do_cliente(lic.cliente):
            por_email.setdefault(e.strip().lower(), set()).add(lic.id)
    for e in _emails_assessores():
        por_email[e.strip().lower()] = {l.id for l in lics}

    # Junta quem recebe exatamente a mesma lista num envio so
    grupos = {}
    for e, ids in por_email.items():
        grupos.setdefault(frozenset(ids), []).append(e)

    data_txt = amanha.strftime("%d/%m")
    enviados = 0
    for ids, destinatarios in grupos.items():
        selecionadas = [l for l in lics if l.id in ids]
        clientes = {l.cliente_id for l in selecionadas}
        n = len(selecionadas)
        qtd = "1 pregão" if n == 1 else f"{n} pregões"
        pendentes = sum(1 for l in selecionadas if any(i.valor_minimo is None for i in l.itens))
        aviso = ""
        if pendentes:
            aviso = (
                '<div style="background:#fef3c7;border-left:4px solid #f59e0b;padding:12px 16px;margin:16px 0;border-radius:4px;">'
                f'<strong style="color:#92400e;">Atenção:</strong> {pendentes} licitação(ões) com item sem valor mínimo. '
                'Preencha os parâmetros antes da disputa para que seu assessor participe com os valores corretos.</div>')
        conteudo = (
            f'<h2 style="color:#14532d;margin-top:0;">Pregões de amanhã ({data_txt})</h2>'
            f'<p>{"Esta disputa acontecerá" if n == 1 else "Estas disputas acontecerão"} <strong>amanhã</strong>:</p>'
            + _tabela_pregoes_amanha(selecionadas, mostrar_cliente=len(clientes) > 1)
            + aviso +
            f'<p><a href="{BASE_URL}/calendario" style="background:#14532d;color:#fff;padding:10px 20px;'
            'border-radius:6px;text-decoration:none;display:inline-block;">Ver no calendário</a></p>')
        assunto = f"Lembrete: {qtd} amanhã ({data_txt})"
        if _enviar(sorted(destinatarios), assunto, _template_base(conteudo)):
            enviados += 1

    return {"total": len(lics), "enviados": enviados}


# ─── GATILHO 4: Documentos que vencem no mês (dia 1 de cada mês) ─────────────

def enviar_alertas_vencimento_mensal():
    """Dia 1 de cada mes: envia e-mail listando documentos que vencem neste mes.
    Vai para o cliente e assessores."""
    from app.models import Cliente, DocumentoCliente, DOCUMENTOS_CLIENTE
    from datetime import timedelta

    hoje = datetime.now().date()
    # Ultimo dia do mes atual
    if hoje.month == 12:
        fim_mes = hoje.replace(month=12, day=31)
    else:
        fim_mes = hoje.replace(month=hoje.month + 1, day=1) - timedelta(days=1)

    # Mapa slug -> rotulo legivel
    rotulos = {slug: label for slug, label in DOCUMENTOS_CLIENTE}

    clientes = Cliente.query.all()
    enviados = 0
    for cliente in clientes:
        docs = DocumentoCliente.query.filter(
            DocumentoCliente.cliente_id == cliente.id,
            DocumentoCliente.validade >= hoje,
            DocumentoCliente.validade <= fim_mes,
            DocumentoCliente.nao_se_aplica == False,
        ).order_by(DocumentoCliente.validade.asc()).all()

        if not docs:
            continue

        destinatarios = _emails_do_cliente(cliente) + _emails_assessores()
        destinatarios = list(dict.fromkeys(destinatarios))
        if not destinatarios:
            continue

        linhas = ""
        for d in docs:
            rotulo = rotulos.get(d.tipo, d.tipo)
            dias_restantes = (d.validade - hoje).days
            cor = "#dc2626" if dias_restantes <= 7 else "#92400e" if dias_restantes <= 15 else "#374151"
            linhas += f"""
            <tr>
              <td style="padding:8px;border-bottom:1px solid #e5e7eb;">{rotulo}</td>
              <td style="padding:8px;border-bottom:1px solid #e5e7eb;font-weight:600;color:{cor};">
                {d.validade.strftime('%d/%m/%Y')}
              </td>
              <td style="padding:8px;border-bottom:1px solid #e5e7eb;color:{cor};">{dias_restantes} dia(s)</td>
            </tr>"""

        assunto = f"Documentos com vencimento em {hoje.strftime('%B/%Y')} — {cliente.nome}"
        conteudo = f"""
        <h2 style="color:#14532d;margin-top:0;">Documentos com Vencimento Este Mes</h2>
        <p>Os documentos abaixo de <strong>{cliente.nome}</strong> vencem durante
        <strong>{hoje.strftime('%B de %Y')}</strong>. Providencie a renovacao com antecedencia.</p>
        <table style="width:100%;border-collapse:collapse;margin:16px 0;">
          <thead>
            <tr style="background:#f3f4f6;">
              <th style="padding:8px;text-align:left;border-bottom:2px solid #e5e7eb;">Documento</th>
              <th style="padding:8px;text-align:left;border-bottom:2px solid #e5e7eb;">Validade</th>
              <th style="padding:8px;text-align:left;border-bottom:2px solid #e5e7eb;">Dias restantes</th>
            </tr>
          </thead>
          <tbody>{linhas}</tbody>
        </table>
        <p><a href="{BASE_URL}/clientes/documentos" style="background:#14532d;color:#fff;padding:10px 20px;
            border-radius:6px;text-decoration:none;display:inline-block;">Ver Documentos</a></p>
        """
        if _enviar(destinatarios, assunto, _template_base(conteudo)):
            enviados += 1

    return {"clientes_alertados": enviados}


# ─── GATILHO 5: Documentos que vencem na semana (segunda a sexta) ─────────────

def enviar_alertas_vencimento_semanal():
    """Toda segunda-feira: envia alerta de documentos que vencem nos proximos 7 dias.
    Vai para o cliente e assessores."""
    from app.models import Cliente, DocumentoCliente, DOCUMENTOS_CLIENTE
    from datetime import timedelta

    hoje = datetime.now().date()
    fim_semana = hoje + timedelta(days=7)

    rotulos = {slug: label for slug, label in DOCUMENTOS_CLIENTE}

    clientes = Cliente.query.all()
    enviados = 0
    for cliente in clientes:
        docs = DocumentoCliente.query.filter(
            DocumentoCliente.cliente_id == cliente.id,
            DocumentoCliente.validade >= hoje,
            DocumentoCliente.validade <= fim_semana,
            DocumentoCliente.nao_se_aplica == False,
        ).order_by(DocumentoCliente.validade.asc()).all()

        if not docs:
            continue

        destinatarios = _emails_do_cliente(cliente) + _emails_assessores()
        destinatarios = list(dict.fromkeys(destinatarios))
        if not destinatarios:
            continue

        linhas = ""
        for d in docs:
            rotulo = rotulos.get(d.tipo, d.tipo)
            dias_restantes = (d.validade - hoje).days
            linhas += f"""
            <tr>
              <td style="padding:8px;border-bottom:1px solid #e5e7eb;">{rotulo}</td>
              <td style="padding:8px;border-bottom:1px solid #e5e7eb;font-weight:600;color:#dc2626;">
                {d.validade.strftime('%d/%m/%Y')}
              </td>
              <td style="padding:8px;border-bottom:1px solid #e5e7eb;color:#dc2626;font-weight:600;">
                {"Hoje!" if dias_restantes == 0 else f"{dias_restantes} dia(s)"}
              </td>
            </tr>"""

        assunto = f"URGENTE: documentos vencem esta semana — {cliente.nome}"
        conteudo = f"""
        <h2 style="color:#dc2626;margin-top:0;">⚠️ Documentos Vencem Esta Semana</h2>
        <p>Os documentos abaixo de <strong>{cliente.nome}</strong> vencem nos
        <strong>proximos 7 dias</strong>. Renove com urgencia para nao perder habilitacao em licitacoes.</p>
        <table style="width:100%;border-collapse:collapse;margin:16px 0;">
          <thead>
            <tr style="background:#fef2f2;">
              <th style="padding:8px;text-align:left;border-bottom:2px solid #fecaca;">Documento</th>
              <th style="padding:8px;text-align:left;border-bottom:2px solid #fecaca;">Validade</th>
              <th style="padding:8px;text-align:left;border-bottom:2px solid #fecaca;">Prazo</th>
            </tr>
          </thead>
          <tbody>{linhas}</tbody>
        </table>
        <p><a href="{BASE_URL}/clientes/documentos" style="background:#dc2626;color:#fff;padding:10px 20px;
            border-radius:6px;text-decoration:none;display:inline-block;">Renovar Documentos</a></p>
        """
        if _enviar(destinatarios, assunto, _template_base(conteudo)):
            enviados += 1

    return {"clientes_alertados": enviados}


def notificar_novo_comentario(comentario, licitacao):
    """Envia e-mail para o cliente quando o assessor escreve um comentario."""
    cliente = licitacao.cliente
    destinatarios = _emails_do_cliente(cliente)
    if not destinatarios:
        return

    assunto = f"Novo comentario na licitacao — {licitacao.orgao_licitante}"

    conteudo = f"""
    <h2 style="color: #14532d; margin-top: 0;">Novo Comentario</h2>
    <p>O assessor <strong>{comentario.autor.nome}</strong> adicionou um comentario na licitacao:</p>
    <table style="width: 100%; border-collapse: collapse; margin: 12px 0;">
      <tr><td style="padding: 8px; border-bottom: 1px solid #e5e7eb; color: #6b7280;">Orgao</td>
          <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; font-weight: 600;">{licitacao.orgao_licitante}</td></tr>
      <tr><td style="padding: 8px; border-bottom: 1px solid #e5e7eb; color: #6b7280;">Pregao</td>
          <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; font-weight: 600;">{licitacao.numero_pregao}</td></tr>
    </table>
    <div style="background: #f3f4f6; padding: 14px 18px; border-radius: 6px; margin: 16px 0; border-left: 4px solid #14532d;">
      <p style="margin: 0; white-space: pre-wrap;">{comentario.texto}</p>
    </div>
    <p><a href="{BASE_URL}/licitacoes/{licitacao.id}" style="background: #14532d; color: #fff; padding: 10px 20px;
        border-radius: 6px; text-decoration: none; display: inline-block;">Ver Licitacao</a></p>
    """
    _enviar(destinatarios, assunto, _template_base(conteudo))


# ─── GATILHO 6: Novo empenho cadastrado ──────────────────────────────────────

def notificar_novo_empenho(emp):
    """Envia e-mail para o cliente e assessores quando um empenho é cadastrado."""
    cliente = emp.cliente
    destinatarios = _emails_do_cliente(cliente) + _emails_assessores()
    destinatarios = list(dict.fromkeys(destinatarios))
    if not destinatarios:
        return

    lic = emp.licitacao
    assunto = f"Novo empenho recebido — {lic.orgao_licitante}"
    conteudo = f"""
    <h2 style="color:#14532d;margin-top:0;">Novo Empenho Cadastrado</h2>
    <p>Um novo empenho foi registrado para <strong>{cliente.nome}</strong>.</p>
    <table style="width:100%;border-collapse:collapse;margin:16px 0;">
      <tr><td style="padding:8px;border-bottom:1px solid #e5e7eb;color:#6b7280;">N. Empenho</td>
          <td style="padding:8px;border-bottom:1px solid #e5e7eb;font-weight:600;">{emp.numero_empenho or '—'}</td></tr>
      <tr><td style="padding:8px;border-bottom:1px solid #e5e7eb;color:#6b7280;">Licitacao</td>
          <td style="padding:8px;border-bottom:1px solid #e5e7eb;font-weight:600;">{lic.orgao_licitante} — {lic.numero_pregao}</td></tr>
      <tr><td style="padding:8px;border-bottom:1px solid #e5e7eb;color:#6b7280;">Contrato</td>
          <td style="padding:8px;border-bottom:1px solid #e5e7eb;font-weight:600;">{emp.contrato or 'Sem contrato'}</td></tr>
      <tr><td style="padding:8px;border-bottom:1px solid #e5e7eb;color:#6b7280;">Tipo</td>
          <td style="padding:8px;border-bottom:1px solid #e5e7eb;font-weight:600;">{emp.tipo.title()}</td></tr>
      <tr><td style="padding:8px;border-bottom:1px solid #e5e7eb;color:#6b7280;">Valor</td>
          <td style="padding:8px;border-bottom:1px solid #e5e7eb;font-weight:600;">R$ {emp.valor_total:,.2f}</td></tr>
      <tr><td style="padding:8px;border-bottom:1px solid #e5e7eb;color:#6b7280;">Prazo Entrega</td>
          <td style="padding:8px;border-bottom:1px solid #e5e7eb;font-weight:600;">{emp.prazo_entrega.strftime('%d/%m/%Y') if emp.prazo_entrega else '—'}</td></tr>
    </table>
    <div style="background:#fef3c7;border-left:4px solid #f59e0b;padding:12px 16px;margin:16px 0;border-radius:4px;">
      <strong style="color:#92400e;">Acao necessaria:</strong> O cliente precisa confirmar a ciencia do recebimento deste empenho no sistema.
    </div>
    <p><a href="{BASE_URL}/empenhos/{emp.id}" style="background:#14532d;color:#fff;padding:10px 20px;
        border-radius:6px;text-decoration:none;display:inline-block;">Ver Empenho</a></p>
    """
    _enviar(destinatarios, assunto, _template_base(conteudo))


# ─── GATILHO 7: Lembrete empenho sem ciencia (2 dias) ────────────────────────

def enviar_lembretes_empenho_ciencia():
    """Envia lembrete para empenhos com status 'recebido' ha mais de 2 dias."""
    from app.models import Empenho
    from datetime import timedelta

    limite = datetime.now() - timedelta(days=2)
    empenhos = Empenho.query.filter(
        Empenho.status == "recebido",
        Empenho.criado_em <= limite,
    ).all()

    enviados = 0
    for emp in empenhos:
        cliente = emp.cliente
        destinatarios = _emails_do_cliente(cliente) + _emails_assessores()
        destinatarios = list(dict.fromkeys(destinatarios))
        if not destinatarios:
            continue

        dias = (datetime.now() - emp.criado_em).days
        assunto = f"LEMBRETE: empenho aguardando ciencia ha {dias} dias — {emp.licitacao.orgao_licitante}"
        conteudo = f"""
        <h2 style="color:#dc2626;margin-top:0;">Empenho Aguardando Ciencia</h2>
        <p>O empenho abaixo de <strong>{cliente.nome}</strong> foi cadastrado ha
        <strong>{dias} dias</strong> e ainda nao teve a ciencia confirmada.</p>
        <table style="width:100%;border-collapse:collapse;margin:16px 0;">
          <tr><td style="padding:8px;border-bottom:1px solid #e5e7eb;color:#6b7280;">N. Empenho</td>
              <td style="padding:8px;border-bottom:1px solid #e5e7eb;font-weight:600;">{emp.numero_empenho or '—'}</td></tr>
          <tr><td style="padding:8px;border-bottom:1px solid #e5e7eb;color:#6b7280;">Licitacao</td>
              <td style="padding:8px;border-bottom:1px solid #e5e7eb;font-weight:600;">{emp.licitacao.orgao_licitante} — {emp.licitacao.numero_pregao}</td></tr>
          <tr><td style="padding:8px;border-bottom:1px solid #e5e7eb;color:#6b7280;">Prazo Entrega</td>
              <td style="padding:8px;border-bottom:1px solid #e5e7eb;font-weight:600;color:#dc2626;">{emp.prazo_entrega.strftime('%d/%m/%Y') if emp.prazo_entrega else '—'}</td></tr>
        </table>
        <p><a href="{BASE_URL}/empenhos/{emp.id}" style="background:#dc2626;color:#fff;padding:10px 20px;
            border-radius:6px;text-decoration:none;display:inline-block;">Confirmar Ciencia</a></p>
        """
        if _enviar(destinatarios, assunto, _template_base(conteudo)):
            enviados += 1
    return {"total": len(empenhos), "enviados": enviados}


# ─── GATILHO 8: Prazo entrega empenho < 10 dias ──────────────────────────────

def enviar_lembretes_prazo_empenho():
    """Envia alerta de empenhos com prazo de entrega nos proximos 10 dias."""
    from app.models import Empenho
    from datetime import timedelta

    hoje = datetime.now().date()
    limite = hoje + timedelta(days=10)

    empenhos = Empenho.query.filter(
        Empenho.prazo_entrega >= hoje,
        Empenho.prazo_entrega <= limite,
        Empenho.status.in_(["recebido", "em atendimento"]),
    ).all()

    enviados = 0
    for emp in empenhos:
        cliente = emp.cliente
        destinatarios = _emails_do_cliente(cliente) + _emails_assessores()
        destinatarios = list(dict.fromkeys(destinatarios))
        if not destinatarios:
            continue

        dias = (emp.prazo_entrega - hoje).days
        urgencia = "HOJE" if dias == 0 else f"em {dias} dia(s)"
        assunto = f"PRAZO: entrega do empenho {urgencia} — {emp.licitacao.orgao_licitante}"
        conteudo = f"""
        <h2 style="color:#dc2626;margin-top:0;">Prazo de Entrega Proximo</h2>
        <p>O empenho abaixo de <strong>{cliente.nome}</strong> vence <strong>{urgencia}</strong>.</p>
        <table style="width:100%;border-collapse:collapse;margin:16px 0;">
          <tr><td style="padding:8px;border-bottom:1px solid #e5e7eb;color:#6b7280;">N. Empenho</td>
              <td style="padding:8px;border-bottom:1px solid #e5e7eb;font-weight:600;">{emp.numero_empenho or '—'}</td></tr>
          <tr><td style="padding:8px;border-bottom:1px solid #e5e7eb;color:#6b7280;">Licitacao</td>
              <td style="padding:8px;border-bottom:1px solid #e5e7eb;font-weight:600;">{emp.licitacao.orgao_licitante} — {emp.licitacao.numero_pregao}</td></tr>
          <tr><td style="padding:8px;border-bottom:1px solid #e5e7eb;color:#6b7280;">Prazo</td>
              <td style="padding:8px;border-bottom:1px solid #e5e7eb;font-weight:700;color:#dc2626;">{emp.prazo_entrega.strftime('%d/%m/%Y')} ({urgencia})</td></tr>
          <tr><td style="padding:8px;border-bottom:1px solid #e5e7eb;color:#6b7280;">Status</td>
              <td style="padding:8px;border-bottom:1px solid #e5e7eb;">{emp.status.title()}</td></tr>
        </table>
        <p><a href="{BASE_URL}/empenhos/{emp.id}" style="background:#dc2626;color:#fff;padding:10px 20px;
            border-radius:6px;text-decoration:none;display:inline-block;">Ver Empenho</a></p>
        """
        if _enviar(destinatarios, assunto, _template_base(conteudo)):
            enviados += 1
    return {"total": len(empenhos), "enviados": enviados}


# ─── Financeiro: fatura completa por e-mail ──────────────────────────────────

def _brl(v):
    return "R$ " + f"{float(v or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def emails_financeiro(cliente):
    """E-mail financeiro do cadastro; sem ele, os e-mails de aviso do cliente."""
    if cliente and cliente.email_financeiro:
        return [e.strip() for e in cliente.email_financeiro.replace(";", ",").split(",") if e.strip()]
    return _emails_do_cliente(cliente)


def enviar_fatura_completa(fatura):
    """Envia a fatura (discriminacao + boleto + relatorio anexados).
    Retorna (ok, destinatarios, anexos_enviados)."""
    destinatarios = emails_financeiro(fatura.cliente)
    if not destinatarios:
        return False, [], []

    anexos = []
    if fatura.boleto_caminho and os.path.exists(fatura.boleto_caminho):
        anexos.append((fatura.boleto_nome or "boleto.pdf", fatura.boleto_caminho))
    if fatura.relatorio_caminho and os.path.exists(fatura.relatorio_caminho):
        anexos.append((fatura.relatorio_nome or "relatorio.pdf", fatura.relatorio_caminho))

    linhas = [("Taxa mensal de consultoria", fatura.taxa_consultoria)]
    if fatura.taxa_implantacao and fatura.taxa_implantacao > 0:
        linhas.append(("Taxa de implantação (única)", fatura.taxa_implantacao))
    for item in fatura.itens:
        linhas.append((item.descricao, item.valor))
    from html import escape
    tabela = "".join(
        f'<tr><td style="padding:8px;border-bottom:1px solid #eef2ee;">{escape(str(d))}</td>'
        f'<td style="padding:8px;border-bottom:1px solid #eef2ee;text-align:right;white-space:nowrap;">{_brl(v)}</td></tr>'
        for d, v in linhas)
    lista_anexos = "".join(f"<li>{escape(nome)}</li>" for nome, _ in anexos) or "<li>Nenhum arquivo anexado.</li>"

    conteudo = f"""
      <h2 style="color:#14532d;margin-top:0;">Fatura {fatura.nome_mes}</h2>
      <p>Olá, <strong>{escape(fatura.cliente.nome)}</strong>.</p>
      <p>Segue a fatura da consultoria referente a <strong>{fatura.nome_mes}</strong>,
         com vencimento em <strong>{fatura.vencimento.strftime('%d/%m/%Y')}</strong>.</p>
      <table style="width:100%;border-collapse:collapse;font-size:14px;margin:16px 0;">
        {tabela}
        <tr><td style="padding:10px 8px;font-weight:700;">Total</td>
            <td style="padding:10px 8px;font-weight:700;text-align:right;color:#14532d;">{_brl(fatura.total)}</td></tr>
      </table>
      <p style="margin-bottom:4px;"><strong>Anexos:</strong></p>
      <ul style="margin-top:0;">{lista_anexos}</ul>
      <a href="{BASE_URL}/financeiro/fatura/{fatura.id}"
         style="display:inline-block;background:#14532d;color:#fff;padding:12px 24px;border-radius:8px;text-decoration:none;font-weight:600;margin-top:8px;">
        Ver fatura no Bidfy
      </a>
    """
    ok = _enviar(destinatarios, f"Fatura {fatura.nome_mes} — {fatura.cliente.nome}",
                 _template_base(conteudo), anexos=anexos)
    return ok, destinatarios, [n for n, _ in anexos]


# ─── GATILHO: Cliente registrou preco (valor minimo) ────────────────────────

ESPERA_AVISO_PRECO = 180  # segundos: junta varios itens preenchidos em sequencia num e-mail so


def _emails_assessores_do_cliente(cliente):
    """Assessores vinculados ao cliente + masters. Se ninguem tiver e-mail, cai pra todos os assessores."""
    from app.models import User
    emails = []
    if cliente:
        for u in cliente.assessores:
            if u.email and u.email not in emails:
                emails.append(u.email)
    for u in User.query.filter_by(perfil="master").all():
        if u.email and u.email not in emails:
            emails.append(u.email)
    return emails or _emails_assessores()


def notificar_preco_registrado(lic, itens, usuario):
    """Chamado quando o cliente registra preco. Agenda UM e-mail pra daqui a alguns
    minutos com todos os precos registrados nesse intervalo (evita 1 e-mail por item)."""
    import threading
    from flask import current_app
    from sqlalchemy import text
    from app import db
    from app.models import agora_brasilia

    agora = agora_brasilia()
    limite = agora - timedelta(seconds=ESPERA_AVISO_PRECO)
    # Marca atomica: so o primeiro registro da janela agenda o e-mail (vale entre workers)
    res = db.session.execute(text("""
        UPDATE licitacoes SET aviso_preco_enviado_em = :agora
        WHERE id = :id AND (aviso_preco_enviado_em IS NULL OR aviso_preco_enviado_em < :limite)
    """), {"agora": agora, "id": lic.id, "limite": limite})
    db.session.commit()
    if res.rowcount != 1:
        return  # ja tem e-mail agendado que vai incluir este preco

    app = current_app._get_current_object()
    nome_usuario = usuario.nome
    t = threading.Timer(ESPERA_AVISO_PRECO, _enviar_aviso_preco, args=(app, lic.id, agora, nome_usuario))
    t.daemon = True
    t.start()


def _enviar_aviso_preco(app, lic_id, desde, nome_usuario):
    with app.app_context():
        from app.models import Licitacao
        lic = Licitacao.query.get(lic_id)
        if not lic:
            return
        itens = [i for i in lic.itens
                 if i.valor_minimo is not None and i.valor_registrado_em and i.valor_registrado_em >= desde]
        if not itens:
            return
        destinatarios = _emails_assessores_do_cliente(lic.cliente)
        if not destinatarios:
            return

        prazo = lic.prazo_precos
        fora = any(i.fora_do_prazo for i in itens)
        cliente_nome = lic.cliente.nome if lic.cliente else "Cliente"

        aviso_prazo = ""
        if fora:
            aviso_prazo = f"""
            <div style="background:#fee2e2;border-left:4px solid #dc2626;padding:12px 16px;margin:16px 0;border-radius:4px;">
              <strong style="color:#991b1b;">Fora do prazo:</strong> o combinado era ate
              <strong>{_formatar_data(prazo)}</strong> (12h do dia anterior ao certame).
            </div>"""
        elif prazo:
            aviso_prazo = f"""<p style="color:#6b7280;font-size:13px;">Dentro do prazo (limite: {_formatar_data(prazo)}).</p>"""

        linhas = ""
        for i in sorted(itens, key=lambda x: x.valor_registrado_em):
            valor = f"R$ {i.valor_minimo:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
            cor = "#dc2626" if i.fora_do_prazo else "#111827"
            linhas += f"""
            <tr><td style="padding:6px 8px;border-bottom:1px solid #e5e7eb;">{i.numero_item or '—'}</td>
                <td style="padding:6px 8px;border-bottom:1px solid #e5e7eb;">{(i.descricao or '')[:90]}</td>
                <td style="padding:6px 8px;border-bottom:1px solid #e5e7eb;font-weight:600;white-space:nowrap;">{valor}</td>
                <td style="padding:6px 8px;border-bottom:1px solid #e5e7eb;color:{cor};white-space:nowrap;">{i.valor_registrado_em.strftime('%d/%m %H:%M')}</td></tr>"""

        assunto = f"{'[FORA DO PRAZO] ' if fora else ''}{cliente_nome} registrou precos — {lic.orgao_licitante}"
        conteudo = f"""
        <h2 style="color:#14532d;margin-top:0;">Cliente registrou precos</h2>
        <p><strong>{nome_usuario}</strong> ({cliente_nome}) registrou {len(itens)} preco(s) na licitacao abaixo.
           Ha interesse do cliente nesta disputa.</p>
        <table style="width:100%;border-collapse:collapse;margin:12px 0;">
          <tr><td style="padding:6px 8px;color:#6b7280;">Orgao</td><td style="padding:6px 8px;font-weight:600;">{lic.orgao_licitante}</td></tr>
          <tr><td style="padding:6px 8px;color:#6b7280;">Pregao</td><td style="padding:6px 8px;font-weight:600;">{lic.numero_pregao}</td></tr>
          <tr><td style="padding:6px 8px;color:#6b7280;">Disputa</td><td style="padding:6px 8px;font-weight:600;">{_formatar_data(lic.data_disputa)}</td></tr>
        </table>
        {aviso_prazo}
        <table style="width:100%;border-collapse:collapse;margin:12px 0;font-size:13px;">
          <tr style="background:#f3f4f6;"><th style="padding:6px 8px;text-align:left;">Item</th><th style="padding:6px 8px;text-align:left;">Descricao</th>
              <th style="padding:6px 8px;text-align:left;">Valor min.</th><th style="padding:6px 8px;text-align:left;">Registrado</th></tr>
          {linhas}
        </table>
        <p><a href="{BASE_URL}/licitacoes/{lic.id}" style="background:#14532d;color:#fff;padding:10px 20px;
            border-radius:6px;text-decoration:none;display:inline-block;">Ver Licitacao</a></p>
        """
        _enviar(destinatarios, assunto, _template_base(conteudo))


# ─── GATILHO: Cliente comentou -> avisa o assessor ──────────────────────────

def notificar_comentario_cliente(comentario, licitacao):
    """Envia e-mail para os assessores do cliente quando o CLIENTE escreve um comentario."""
    from html import escape
    destinatarios = _emails_assessores_do_cliente(licitacao.cliente)
    if not destinatarios:
        return
    cliente_nome = licitacao.cliente.nome if licitacao.cliente else "Cliente"
    assunto = f"{cliente_nome} comentou — {licitacao.orgao_licitante}"
    conteudo = f"""
    <h2 style="color: #14532d; margin-top: 0;">Novo comentario do cliente</h2>
    <p><strong>{escape(comentario.autor.nome)}</strong> ({escape(cliente_nome)}) comentou na licitacao:</p>
    <table style="width: 100%; border-collapse: collapse; margin: 12px 0;">
      <tr><td style="padding: 8px; border-bottom: 1px solid #e5e7eb; color: #6b7280;">Orgao</td>
          <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; font-weight: 600;">{licitacao.orgao_licitante}</td></tr>
      <tr><td style="padding: 8px; border-bottom: 1px solid #e5e7eb; color: #6b7280;">Pregao</td>
          <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; font-weight: 600;">{licitacao.numero_pregao}</td></tr>
      <tr><td style="padding: 8px; border-bottom: 1px solid #e5e7eb; color: #6b7280;">Disputa</td>
          <td style="padding: 8px; border-bottom: 1px solid #e5e7eb; font-weight: 600;">{_formatar_data(licitacao.data_disputa)}</td></tr>
    </table>
    <div style="background: #fef9c3; padding: 14px 18px; border-radius: 6px; margin: 16px 0; border-left: 4px solid #eab308;">
      <p style="margin: 0; white-space: pre-wrap;">{escape(comentario.texto)}</p>
    </div>
    <p><a href="{BASE_URL}/licitacoes/{licitacao.id}" style="background: #14532d; color: #fff; padding: 10px 20px;
        border-radius: 6px; text-decoration: none; display: inline-block;">Ver Licitacao</a></p>
    """
    _enviar(destinatarios, assunto, _template_base(conteudo))


# ─── Cliente respondeu a consulta de acesso a portal ────────────────────────

def notificar_resposta_acesso_portal(sol):
    """Avisa os assessores do cliente (e o master) da resposta do cliente."""
    from html import escape
    cliente = sol.cliente
    destinatarios = list(dict.fromkeys(_emails_assessores_do_cliente(cliente)))
    if not destinatarios:
        return
    lic = sol.licitacao
    if sol.status == "autorizada":
        titulo = f"Cliente autorizou a compra do acesso ao portal {sol.portal}"
        detalhe = f"Plano escolhido: <strong>{escape(sol.rotulo_plano)}</strong> — {_brl(sol.valor_escolhido)}."
    else:
        titulo = f"Cliente não autorizou a compra do acesso ao portal {sol.portal}"
        detalhe = ""
    obs = f"<p>Observação do cliente: {escape(sol.resposta_obs)}</p>" if sol.resposta_obs else ""
    conteudo = f"""
      <h2 style="color:#14532d;margin-top:0;">{escape(titulo)}</h2>
      <p><strong>{escape(cliente.nome)}</strong>{" — " + escape(lic.orgao_licitante) + " (Pregão " + escape(lic.numero_pregao or "") + ")" if lic else ""}</p>
      <p>{detalhe}</p>{obs}
      <a href="{BASE_URL}/licitacoes/{sol.licitacao_id}" style="display:inline-block;background:#14532d;color:#fff;padding:10px 20px;border-radius:6px;text-decoration:none;">Ver licitação</a>
    """
    _enviar(destinatarios, f"{titulo} — {cliente.nome}", _template_base(conteudo))



# ─── Cliente sem interesse na licitacao ─────────────────────────────────────

def notificar_desinteresse_cliente(lic, usuario, motivo=""):
    """Avisa os assessores do cliente (e o master) que o cliente desistiu da licitacao."""
    from html import escape
    destinatarios = _emails_assessores_do_cliente(lic.cliente)
    if not destinatarios:
        return
    cliente_nome = lic.cliente.nome if lic.cliente else "Cliente"
    bloco_motivo = (f'''<div style="background:#f1f5f9;padding:12px 16px;border-radius:6px;margin:14px 0;border-left:4px solid #64748b;">
      <p style="margin:0;white-space:pre-wrap;">{escape(motivo)}</p></div>''' if motivo else "")
    conteudo = f"""
    <h2 style="color:#14532d;margin-top:0;">Cliente sem interesse na licitação</h2>
    <p><strong>{escape(usuario.nome)}</strong> ({escape(cliente_nome)}) informou que não tem interesse.
       A licitação passou para <strong>Interesse não manifestado</strong>.</p>
    <table style="width:100%;border-collapse:collapse;margin:12px 0;">
      <tr><td style="padding:8px;border-bottom:1px solid #e5e7eb;color:#6b7280;">Órgão</td>
          <td style="padding:8px;border-bottom:1px solid #e5e7eb;font-weight:600;">{escape(lic.orgao_licitante or "")}</td></tr>
      <tr><td style="padding:8px;border-bottom:1px solid #e5e7eb;color:#6b7280;">Pregão</td>
          <td style="padding:8px;border-bottom:1px solid #e5e7eb;font-weight:600;">{escape(lic.numero_pregao or "")}</td></tr>
      <tr><td style="padding:8px;border-bottom:1px solid #e5e7eb;color:#6b7280;">Disputa</td>
          <td style="padding:8px;border-bottom:1px solid #e5e7eb;font-weight:600;">{_formatar_data(lic.data_disputa)}</td></tr>
    </table>
    {bloco_motivo}
    <p><a href="{BASE_URL}/licitacoes/{lic.id}" style="background:#14532d;color:#fff;padding:10px 20px;
        border-radius:6px;text-decoration:none;display:inline-block;">Ver licitação</a></p>
    """
    _enviar(destinatarios, f"[SEM INTERESSE] {cliente_nome} — {lic.orgao_licitante}", _template_base(conteudo))


# ─── Sugestoes de melhoria ──────────────────────────────────────────────────

def notificar_nova_sugestao(sug):
    """Avisa o(s) master(s) de uma sugestao nova."""
    from html import escape
    from app.models import User
    destinatarios = [u.email for u in User.query.filter_by(perfil="master").all() if u.email]
    if not destinatarios:
        return
    anexos = f"<p style=\"color:#6b7280;\">{len(sug.anexos)} anexo(s)</p>" if sug.anexos else ""
    conteudo = f"""
    <h2 style="color:#14532d;margin-top:0;">Nova sugestão de melhoria</h2>
    <p><strong>{escape(sug.autor.nome)}</strong> enviou: <strong>{escape(sug.titulo)}</strong></p>
    <div style="background:#f1f5f9;padding:12px 16px;border-radius:6px;margin:14px 0;">
      <p style="margin:0;white-space:pre-wrap;">{escape(sug.texto or "")}</p></div>
    {anexos}
    <p><a href="{BASE_URL}/sugestoes/{sug.id}" style="background:#14532d;color:#fff;padding:10px 20px;
        border-radius:6px;text-decoration:none;display:inline-block;">Ver sugestão</a></p>
    """
    _enviar(destinatarios, f"Sugestão de melhoria — {sug.titulo}", _template_base(conteudo))


def notificar_decisao_sugestao(sug):
    """Avisa o autor que a sugestao foi acatada ou recusada."""
    from html import escape
    if not (sug.autor and sug.autor.email):
        return
    rotulo = "acatada ✅" if sug.status == "acatada" else "recusada"
    resposta = (f'''<div style="background:#f1f5f9;padding:12px 16px;border-radius:6px;margin:14px 0;">
      <p style="margin:0;white-space:pre-wrap;">{escape(sug.resposta)}</p></div>''' if sug.resposta else "")
    conteudo = f"""
    <h2 style="color:#14532d;margin-top:0;">Sua sugestão foi {rotulo}</h2>
    <p><strong>{escape(sug.titulo)}</strong></p>
    {resposta}
    <p><a href="{BASE_URL}/sugestoes/{sug.id}" style="background:#14532d;color:#fff;padding:10px 20px;
        border-radius:6px;text-decoration:none;display:inline-block;">Ver sugestão</a></p>
    """
    _enviar([sug.autor.email], f"Sugestão {rotulo.split()[0]} — {sug.titulo}", _template_base(conteudo))
