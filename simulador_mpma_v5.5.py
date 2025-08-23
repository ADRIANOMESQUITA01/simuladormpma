
import json
import streamlit as st
import pandas as pd

st.set_page_config(page_title="Simulador MPMA – v5 (clean)", layout="wide")
st.title("Simulador MPMA – v5 (clean)")

# ------------ Utilidades ------------
def fmt_moeda(v):
    try:
        v = float(v)
    except Exception:
        v = 0.0
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

LETRAS = ["A","B","C","D","E","F","G","H","I","J","K"]
NIVEL_IDX = {"I":1, "II":2, "III":3, "IV":4}

def classe_por_padrao(p):
    if 1 <= p <= 5: return "A"
    if 6 <= p <= 10: return "B"
    if 11 <= p <= 15: return "C"
    return None

def normaliza_cargo(c):
    c = (c or "").strip().lower()
    if "analista" in c: return "Analista Ministerial"
    if "auxiliar" in c: return "Auxiliar Ministerial"
    if "téc" in c or "tecn" in c: return "Técnico Ministerial"
    return c

def ats_percent(anos):
    blocos = max(0, anos // 5)
    return min(blocos * 0.05, 0.35)

def buscar_enquadramentos(valor_ref, tabela_nova):
    iguais, superiores = [], []
    min_sup = None
    for nivel, linha in tabela_nova.items():
        for padrao, valor in linha.items():
            if abs(valor - valor_ref) < 1e-2:
                iguais.append((nivel, padrao, valor))
            elif valor > valor_ref:
                if (min_sup is None) or (valor < min_sup):
                    min_sup = valor
                    superiores = [(nivel, padrao, valor)]
                elif abs(valor - min_sup) < 1e-9:
                    superiores.append((nivel, padrao, valor))
    if iguais:
        return sorted(iguais, key=lambda x: (x[0], x[1]))
    return sorted(superiores, key=lambda x: (x[0], x[1]))

# ---------- Carregamento de dados ----------
JSON_PATH = "dicionario.json"
@st.cache_data
def carregar_tabelas():
    with open(JSON_PATH, "r", encoding="utf-8") as f:
        return json.load(f)
tabelas = carregar_tabelas()
AQ_ATUAL = tabelas["AQ_atual"]
AQ_NOVO  = tabelas["AQ_novo"]

def cargas_disponiveis_para_cargo(cargo_norm):
    return [ck for ck, cmap in tabelas.get("FGV", {}).items() if cargo_norm in cmap]

# ---------- Entradas ----------
c1, c2, c3 = st.columns([1.2, 1, 1])
with c1:
    cargo = st.selectbox("Cargo", ["Analista Ministerial", "Técnico Ministerial", "Auxiliar Ministerial"])
with c2:
    padrao = st.number_input("Padrão atual (1 a 15)", min_value=1, max_value=15, value=15, step=1)
with c3:
    carga = st.selectbox("Carga horária (plano FGV)", ["30h", "35h"])

c4, c5, c6 = st.columns(3)
with c4:
    titulo_atual = st.selectbox("Título atual (AQ atual)", ["Nenhum","Graduacao","Especializacao","Mestrado","Doutorado"])
with c5:
    titulo_novo = st.selectbox("Título novo (AQ novo)", ["Nenhum","Graduacao","Especializacao","Mestrado","Doutorado"])
with c6:
    anos_servico = st.number_input("Anos de serviço (ATS)", min_value=0, max_value=50, value=18, step=1)

idade = st.number_input("Idade atual", min_value=18, max_value=74, value=40, step=1)
anos_restantes = max(0, 75 - idade)

classe = classe_por_padrao(padrao)
st.info(f"Classe atual inferida pelo Padrão {padrao}: {classe} (A:1–5, B:6–10, C:11–15)")

# ---------- Validações ----------
cargo_norm = normaliza_cargo(cargo)
if cargo_norm == "Auxiliar Ministerial" and carga == "35h":
    st.error("Auxiliar Ministerial não possui tabela FGV de 35h. Selecione 30h.")
    st.stop()

venc_atual = (
    tabelas.get("atual", {})
           .get(cargo_norm, {})
           .get(classe, {})
           .get(str(padrao), None)
)
if venc_atual is None:
    st.error("Combinação não encontrada na carreira atual.")
    st.stop()

cargas_ok = cargas_disponiveis_para_cargo(cargo_norm)
carga_usada = carga if (carga in tabelas.get("FGV", {}) and cargo_norm in tabelas["FGV"][carga]) else (cargas_ok[0] if cargas_ok else None)
if carga_usada is None:
    st.error("Não há nenhuma carga horária disponível para este cargo no dicionário FGV.")
    st.stop()
tabela_nova = tabelas["FGV"][carga_usada][cargo_norm]

# ---------- Simular ----------
if st.button("Simular"):
    st.session_state["simulou"] = True
    valor_ref = venc_atual * 1.061
    possibilidades = buscar_enquadramentos(valor_ref, tabela_nova)

    aq_atual_pct = AQ_ATUAL.get(titulo_atual, 0.0)
    aq_novo_pct  = AQ_NOVO.get(titulo_novo, 0.0)
    ats_pct      = ats_percent(anos_servico)

    total_atual_com_61 = (venc_atual + (aq_atual_pct * venc_atual) + (ats_pct * venc_atual)) * 1.061

    st.session_state["possibilidades_cache"] = possibilidades
    st.session_state["total_atual_com_61"] = total_atual_com_61
    st.session_state["aq_novo_pct"] = aq_novo_pct
    st.session_state["ats_pct"] = ats_pct
    st.session_state["carga_atual_key"] = str(carga_usada)

# ---------- Pós-simulação (condicionado) ----------
if st.session_state.get("simulou"):
    possibilidades = st.session_state.get("possibilidades_cache", [])
    total_atual_com_61 = st.session_state.get("total_atual_com_61", 0.0)
    aq_novo_pct = st.session_state.get("aq_novo_pct", 0.0)
    ats_pct = st.session_state.get("ats_pct", 0.0)

    st.subheader("Hipóteses de enquadramento")
    linhas = []
    tot_novos = []
    for nivel, pad_letra, vb_novo in possibilidades:
        total_novo = vb_novo * (1 + aq_novo_pct + ats_pct)
        tot_novos.append(total_novo)
        aumento_pct = ((total_novo - total_atual_com_61) / total_atual_com_61 * 100) if total_atual_com_61 else 0.0
        linhas.append({
            "Nível": nivel,
            "Padrão": pad_letra,
            "Vencimento base atual": fmt_moeda(venc_atual),
            "Vencimento base novo": fmt_moeda(vb_novo),
            "AQ Novo": f"{int(aq_novo_pct*100)}%",
            "ATS Novo": f"{int(ats_pct*100)}%",
            "Total Atual (c/ 6,1%)": fmt_moeda(total_atual_com_61),
            "Total Novo": fmt_moeda(total_novo),
            "% de aumento total": f"{aumento_pct:.2f}%",
            "Selecionada": False
        })
    st.dataframe(linhas, use_container_width=True)

    # Seletor: rádio + "Selecionar todas"
    if possibilidades:
        opcoes = [f"{n}/{p}" for (n,p,_) in possibilidades]
        selecionar_todas = False
        if len(opcoes) >= 2:
            selecionar_todas = st.checkbox("Selecionar todas as hipóteses", value=st.session_state.get("selecionar_todas", False))
            st.session_state["selecionar_todas"] = selecionar_todas
        if selecionar_todas:
            idx_sel = st.session_state.get("idx_sel", 0)
            selecionados = list(range(len(opcoes)))
        else:
            idx_sel = st.radio("Selecione uma hipótese", list(range(len(opcoes))), format_func=lambda i: opcoes[i], horizontal=True, index=st.session_state.get("idx_sel", 0))
            st.session_state["idx_sel"] = idx_sel
            selecionados = [idx_sel]

        sel_pairs = set((str(possibilidades[i][0]), str(possibilidades[i][1])) for i in selecionados)
        for _row in linhas:
            _row["Selecionada"] = (str(_row.get("Nível")), str(_row.get("Padrão"))) in sel_pairs

    # Tabela de carreira com destaque âmbar
    st.markdown(f"#### Tabela de carreira (carga: **{carga_usada}**, cargo: **{cargo_norm}**)")
    niveis = ["I","II","III","IV"]
    letras = LETRAS
    import numpy as np
    data = []
    for nv in niveis:
        linha = []
        for lt in letras:
            try:
                val = float(tabela_nova.get(nv, {}).get(lt)) if tabela_nova.get(nv, {}).get(lt) is not None else np.nan
            except Exception:
                val = np.nan
            linha.append(val)
        data.append(linha)
    df_carreira = pd.DataFrame(data, index=niveis, columns=letras)

    marcacoes = set()
    if possibilidades:
        if st.session_state.get("selecionar_todas", False):
            for (nv, lt, _vb) in possibilidades:
                marcacoes.add((str(nv), str(lt)))
        else:
            idx = st.session_state.get("idx_sel", 0)
            n_sel, p_sel, _vb = possibilidades[idx]
            marcacoes.add((str(n_sel), str(p_sel)))

    def _hl(cell): return "background-color: #FFE08A; font-weight: 700;"
    styles = pd.DataFrame("", index=df_carreira.index, columns=df_carreira.columns)
    for (nv, lt) in marcacoes:
        if nv in styles.index and lt in styles.columns:
            styles.loc[nv, lt] = _hl(df_carreira.loc[nv, lt])
    st.dataframe(df_carreira.style.format(lambda v: fmt_moeda(v) if pd.notna(v) else "-").apply(lambda df: styles, axis=None), use_container_width=True)

    # KPIs e Gráficos (após Simular)
    st.markdown("---")
    st.subheader("KPIs – Ganho total com o enquadramento")
    if tot_novos:
        total_novo_ref = tot_novos[0]
        ganho_ref_abs = total_novo_ref - total_atual_com_61
        ganho_ref_pct = (ganho_ref_abs / total_atual_com_61 * 100) if total_atual_com_61 else 0.0
        col1, col2 = st.columns(2)
        col1.metric("Ganho absoluto", fmt_moeda(ganho_ref_abs))
        col2.metric("Ganho percentual", f"{ganho_ref_pct:.2f}%")

    with st.expander("Gráficos – Ganho no enquadramento (hipótese selecionada)", expanded=False):
        try:
            if possibilidades:
                n1, p1, vb_novo = possibilidades[st.session_state.get("idx_sel", 0)]
                total_novo = vb_novo * (1 + aq_novo_pct + ats_pct)
                ganho_abs_enq = total_novo - total_atual_com_61
                ganho_pct_enq = (ganho_abs_enq / total_atual_com_61 * 100) if total_atual_com_61 else 0.0

                import matplotlib.pyplot as plt
                # gráfico simples (placeholder) – barra com dois valores
                fig1, ax1 = plt.subplots(figsize=(5,2.5))
                ax1.bar(["Ganho (R$)"], [ganho_abs_enq])
                ax1.set_title("Ganho absoluto no enquadramento")
                st.pyplot(fig1)

                fig2, ax2 = plt.subplots(figsize=(5,2.5))
                ax2.bar(["Ganho (%)"], [ganho_pct_enq])
                ax2.set_title("Ganho percentual no enquadramento")
                st.pyplot(fig2)
        except Exception as e:
            st.warning(f"Falha ao gerar gráficos: {e}")

else:
    st.info("Defina os parâmetros e clique em **Simular**.")
