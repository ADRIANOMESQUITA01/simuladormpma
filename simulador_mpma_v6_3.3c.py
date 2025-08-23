# -*- coding: utf-8 -*-
import json
import streamlit as st
import pandas as pd

# =========================
# Estado e helpers básicos
# =========================
if "simulou" not in st.session_state:
    st.session_state.simulou = False

LETRAS = list("ABCDEFGHIJK")
NIVEIS_ORD = ["I", "II", "III", "IV"]

def fmt_moeda(v):
    try:
        v = float(v or 0.0)
    except Exception:
        v = 0.0
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

def classe_por_padrao(p):
    try:
        p = int(p)
    except Exception:
        return "A"
    if 1 <= p <= 5:
        return "A"
    if 6 <= p <= 10:
        return "B"
    return "C"

def ats_percent(anos_servico):
    try:
        q = max(0, int(anos_servico)//5)
    except Exception:
        q = 0
    q = min(q, 7)  # teto 35%
    return q * 0.05

def extrair_celulas_da_tabela(tabela_nova):
    """Transforma dict {nivel: {letra: vb}} -> lista de (nivel, letra, vb) ordenada."""
    celulas = []
    if not isinstance(tabela_nova, dict):
        return celulas
    for nv in NIVEIS_ORD:
        linha = tabela_nova.get(nv, {})
        if not isinstance(linha, dict):
            continue
        for lt in LETRAS:
            vb = linha.get(lt)
            if vb is None:
                continue
            try:
                vb = float(vb)
            except Exception:
                continue
            celulas.append((nv, lt, vb))
    celulas.sort(key=lambda x: (x[2], NIVEIS_ORD.index(x[0]) if x[0] in NIVEIS_ORD else 99, LETRAS.index(x[1]) if x[1] in LETRAS else 99))
    return celulas

def buscar_enquadramentos(valor_ref, tabela_nova):
    """Regra: valor igual; na ausência, o(s) menor(es) imediatamente superior(es)."""
    try:
        vr = float(valor_ref or 0.0)
    except Exception:
        vr = 0.0
    cel = extrair_celulas_da_tabela(tabela_nova)
    if not cel:
        return []
    # Iguais
    iguais = [(nv, lt, vb) for nv, lt, vb in cel if abs(vb - vr) < 1e-6]
    if iguais:
        return iguais
    # Menor(is) imediatamente superior(es)
    superiores = [(nv, lt, vb) for nv, lt, vb in cel if vb >= vr - 1e-6]
    if not superiores:
        return []
    superiores.sort(key=lambda x: x[2])
    menor_vb = superiores[0][2]
    return [(nv, lt, vb) for nv, lt, vb in superiores if abs(vb - menor_vb) < 1e-6]

# =========================
# Carregamento do dicionário
# =========================
st.title("Simulador MPMA – Enquadramento (com dicionario.json)")

def carregar_dicionario() -> dict:
    # 1) tentar no diretório local
    try:
        with open("dicionario.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        pass
    # 2) tentar em session_state
    if "DIC" in st.session_state and isinstance(st.session_state["DIC"], dict):
        return st.session_state["DIC"]
    # 3) uploader
    up = st.file_uploader("Envie o arquivo dicionario.json", type=["json"], accept_multiple_files=False)
    if up is not None:
        try:
            data = json.loads(up.read().decode("utf-8"))
            st.session_state["DIC"] = data
            return data
        except Exception as _e:
            st.error(f"Não foi possível ler o JSON enviado: {_e}")
    return {}

DIC = carregar_dicionario()
if not DIC:
    st.warning("Carregue o **dicionario.json** para simular.")
    st.stop()

# =========================
# Formulário de entrada
# =========================
with st.form("form_simulacao", clear_on_submit=False):
    c1, c2, c3 = st.columns([1.2, 1, 1])
    with c1:
        cargos_disponiveis = list(DIC.get("FGV", {}).get("30h", {}).keys() or ["Analista Ministerial","Técnico Ministerial","Auxiliar Ministerial"])
        cargo = st.selectbox("Cargo", cargos_disponiveis, index=0)
    with c2:
        padrao = st.number_input("Padrão atual (1 a 15)", min_value=1, max_value=15, value=15, step=1)
    with c3:
        cargas_disponiveis = list(DIC.get("FGV", {}).keys() or ["30h","35h"])
        if "30h" in cargas_disponiveis:
            idx_carga = cargas_disponiveis.index("30h")
        else:
            idx_carga = 0
        carga = st.selectbox("Carga horária (plano FGV)", cargas_disponiveis, index=idx_carga)

    c4, c5, c6 = st.columns(3)
    with c4:
        titulos = list(DIC.get("AQ_atual", {}).keys() or ["Nenhum","Graduacao","Especializacao","Mestrado","Doutorado"])
        titulo_atual = st.selectbox("Título atual (AQ atual)", titulos, index=0)
    with c5:
        titulos_novo = list(DIC.get("AQ_novo", {}).keys() or titulos)
        titulo_novo = st.selectbox("Título novo (AQ novo)", titulos_novo, index=0)
    with c6:
        anos_servico = st.number_input("Anos de serviço (ATS)", min_value=0, max_value=50, value=18, step=1)

    idade = st.number_input("Idade atual", min_value=18, max_value=74, value=40, step=1)

    st.info(f"Classe atual inferida pelo Padrão {int(padrao)}: {classe_por_padrao(padrao)} (A:1–5, B:6–10, C:11–15)")
    submit = st.form_submit_button("Simular")

if submit:
    st.session_state.simulou = True
    st.session_state.cargo = cargo
    st.session_state.padrao = int(padrao)
    st.session_state.carga = carga
    st.session_state.titulo_atual = titulo_atual
    st.session_state.titulo_novo = titulo_novo
    st.session_state.anos_servico = int(anos_servico)
    st.session_state.idade = int(idade)

# =========================
# Resultados (após clicar)
# =========================
if st.session_state.simulou:
    cargo = st.session_state.get("cargo")
    padrao = st.session_state.get("padrao")
    carga = st.session_state.get("carga")
    titulo_atual = st.session_state.get("titulo_atual")
    titulo_novo = st.session_state.get("titulo_novo")
    anos_servico = st.session_state.get("anos_servico", 0)
    idade = st.session_state.get("idade", 40)

    # AQ por dicionário
    aq_atual_pct = float(DIC.get("AQ_atual", {}).get(titulo_atual, 0.0) or 0.0)
    aq_novo_pct  = float(DIC.get("AQ_novo",  {}).get(titulo_novo,  0.0) or 0.0)
    ats_pct      = ats_percent(anos_servico)

    # Vencimento atual (DIC["atual"][cargo][classe][str(padrao)])
    classe = classe_por_padrao(padrao)
    try:
        venc_atual = float(DIC.get("atual", {}).get(cargo, {}).get(classe, {}).get(str(padrao), 0.0) or 0.0)
    except Exception:
        venc_atual = 0.0

    total_atual_com_61 = venc_atual * (1 + aq_atual_pct + ats_pct) * 1.061 if venc_atual else 0.0
    valor_ref = venc_atual * 1.061 if venc_atual else 0.0

    # Tabela nova FGV (DIC["FGV"][carga][cargo])
    tabela_nova = DIC.get("FGV", {}).get(carga, {}).get(cargo, {})
    possibilidades = buscar_enquadramentos(valor_ref, tabela_nova)

    # KPIs iniciais
    try:
        st.markdown("### KPIs – VB atual, Valor de Referência e VB novo")
        c1, c2, c3 = st.columns(3)
        with c1: st.metric("VB Atual", fmt_moeda(venc_atual), "Vencimento base atualmente percebido pelo servidor")
        with c2: st.metric("Valor de Referência (VB×1,061)", fmt_moeda(valor_ref), "VB atual reajustado em 6,1%, conforme proposta")
        if possibilidades:
            n1, p1, vb1 = possibilidades[0]
            with c3: st.metric(f"Vencimento base novo ({n1}/{p1})", fmt_moeda(vb1), "Vencimento resultante após enquadramento na nova tabela")
        else:
            with c3: st.metric("Vencimento base novo", "—", "Sem hipótese encontrada")
    except Exception as _e:
        st.caption(f"Não foi possível renderizar os KPIs iniciais: {_e}")

    # Grade de hipóteses
    st.subheader("Hipóteses de enquadramento")
    if not possibilidades:
        st.info("Nenhuma hipótese encontrada com os parâmetros atuais. Ajuste os filtros e clique em **Simular**.")
        st.stop()

    linhas = []
    for nivel, pad_letra, vb_novo in possibilidades:
        total_novo      = vb_novo * (1 + aq_novo_pct + ats_pct)
        ganho_vb_abs    = vb_novo - venc_atual
        ganho_vb_pct    = (ganho_vb_abs / venc_atual * 100) if venc_atual else 0.0
        ganho_total_abs = total_novo - total_atual_com_61
        aumento_pct     = (ganho_total_abs / total_atual_com_61 * 100) if total_atual_com_61 else 0.0

        linhas.append({
            "Nível": nivel,
            "Padrão": pad_letra,
            "Vencimento base atual": fmt_moeda(venc_atual),
            "Vencimento base novo": fmt_moeda(vb_novo),
            "Ganho VB (R$)": fmt_moeda(ganho_vb_abs),
            "Ganho VB (%)": f"{ganho_vb_pct:.2f}%",
            "AQ Novo": f"{int(aq_novo_pct*100)}%",
            "ATS Novo": f"{int(ats_pct*100)}%",
            "Total Atual (c/ 6,1%)": fmt_moeda(total_atual_com_61),
            "Total Novo": fmt_moeda(total_novo),
            "Ganho total (R$)": fmt_moeda(ganho_total_abs),
            "% de aumento total": f"{aumento_pct:.2f}%",
        })

    st.dataframe(pd.DataFrame(linhas), use_container_width=True)

    # KPIs – Ganho no VB e Ganho total (ordem invertida, 1ª hipótese)
    n1, p1, vb1 = possibilidades[0]
    ganho_vb_abs_1    = vb1 - venc_atual
    ganho_vb_pct_1    = (ganho_vb_abs_1 / venc_atual * 100) if venc_atual else 0.0
    total_novo_1      = vb1 * (1 + aq_novo_pct + ats_pct)
    ganho_total_abs_1 = total_novo_1 - total_atual_com_61
    ganho_total_pct_1 = (ganho_total_abs_1 / total_atual_com_61 * 100) if total_atual_com_61 else 0.0

    st.subheader("KPIs – Ganho no VB e Ganho total (hipótese selecionada)")
    k1, k2, k3, k4 = st.columns(4)
    with k1: st.metric("Ganho no VB (R$)", fmt_moeda(ganho_vb_abs_1))
    with k2: st.metric("Ganho no VB (%)", f"{ganho_vb_pct_1:.2f}%")
    with k3: st.metric("Ganho total (R$)", fmt_moeda(ganho_total_abs_1))
    with k4: st.metric("Ganho total (%)", f"{ganho_total_pct_1:.2f}%")

    # Comparativo textual simples (sem gráficos)
    try:
        carga_atual = carga
        media_abs = 823.44  # fallback 30h
        media_pct = 5.43    # fallback 30h
        st.info(
            f"Comparativo vs. média ({carga_atual}):\n\n"
            f"• Ganho total: {fmt_moeda(ganho_total_abs_1)} ({ganho_total_pct_1:.2f}%) "
            f"— {'acima' if ganho_total_abs_1 >= media_abs else 'abaixo'} da média de {fmt_moeda(media_abs)} e {media_pct:.2f}%.\n"
            f"• Observação: a média é agregada; use as trilhas abaixo para o passo a passo da evolução."
        )
    except Exception as _e:
        st.caption(f"Comparativo simples indisponível: {_e}")

else:
    st.info("Defina os parâmetros acima e clique em **Simular** para ver as hipóteses e KPIs.")
