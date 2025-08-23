
import json
import streamlit as st
import pandas as pd

st.set_page_config(page_title="Simulador MPMA – v6", layout="wide")
st.title("Simulador MPMA – v6")

# ------------ Utilidades ------------
def fmt_moeda(v):
    try:
        v = float(v)
    except Exception:
        v = 0.0
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

# === Utils adicionais (v5 -> v6) ===
from typing import Optional
import math

def fmt_pct(x: float, casas: int = 2) -> str:
    try:
        val = float(x)
    except Exception:
        return "0%"
    return f"{val:.{casas}f}%"

def badge(texto: str, cor: str = "#2E7D32") -> str:
    return """
    <span style="display:inline-block;padding:2px 8px;
                 border-radius:999px;font-size:12px;font-weight:600;
                 color:white;background:%s;margin-left:6px">
        %s
    </span>
    """ % (cor, texto)

def linha_kpi(label: str, valor: str, subtitulo: Optional[str] = None) -> str:
    sub = "<div style='font-size:12px;color:#666'>%s</div>" % subtitulo if subtitulo else ""
    return """
    <div style="padding:10px 12px;border:1px solid #eee;border-radius:8px">
      <div style="font-size:12px;color:#666">%s</div>
      <div style="font-size:20px;font-weight:700">%s</div>
      %s
    </div>
    """ % (label, valor, sub)

# ==== Régua com seta e cor dinâmica ====
def _clamp(v, lo, hi): return max(lo, min(hi, v))

def _posicao_percentual(valor, minimo, maximo):
    try: valor = float(valor)
    except Exception: return 50.0
    if maximo <= minimo: return 50.0
    return _clamp((valor - minimo) * 100.0 / (maximo - minimo), 0.0, 100.0)

def _cor_da_seta(pos_0a100, pos_medio_0a100):
    dist = pos_0a100 - pos_medio_0a100
    if dist < -30.0: return "tab:blue"
    elif dist > 30.0: return "tab:red"
    else: return "tab:green"

def desenhar_regua_ganho_arrow(titulo, minimo, medio, maximo, valor, unidade="R$"):
    import matplotlib.pyplot as plt
    p_min, p_max = 0.0, 100.0
    p_med = _posicao_percentual(medio, minimo, maximo)
    p_val = _posicao_percentual(valor, minimo, maximo)
    cor_seta = _cor_da_seta(p_val, p_med)

    fig, ax = plt.subplots(figsize=(7.5, 1.6))
    ax.set_xlim(0, 100); ax.set_ylim(0, 1); ax.get_yaxis().set_visible(False)
    ax.hlines(0.5, 0, 100, linewidth=6)
    for p_, rot in [(p_min, minimo), (p_med, medio), (p_max, maximo)]:
        ax.vlines(p_, 0.35, 0.65, linewidth=2)
        txt = f"{unidade} {rot:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") if unidade=="R$" else f"{rot:.2f}%"
        ax.text(p_, 0.82, txt, ha="center", va="bottom", fontsize=9)
    val_txt = f"{unidade} {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") if unidade=="R$" else f"{valor:.2f}%"
    ax.annotate(f"Ganho do servidor\n{val_txt}", xy=(p_val, 0.52), xycoords=("data","data"),
                xytext=(p_val, 0.95), textcoords=("data","data"),
                ha="center", va="bottom", fontsize=9, color=cor_seta,
                arrowprops=dict(arrowstyle="->", color=cor_seta, lw=2))
    ax.set_title(titulo, fontsize=11)
    try: plt.show()
    except Exception: pass
    return fig

# ===== Escala de Ganho (fallback 30h) =====
ESCALA_30H = {"ganho_abs": {"min": 26.80, "mean": 823.44, "max": 3171.42},
              "ganho_pct": {"min": 0.24, "mean": 5.43, "max": 13.36}}

def desenhar_regua_ganho_dinamica_arrow(titulo, valor, unidade='R$', carga='30h'):
    import matplotlib.pyplot as plt
    s = None
    if 'ESCALAS_DINAMICAS' in globals() and isinstance(ESCALAS_DINAMICAS, dict):
        s = ESCALAS_DINAMICAS.get(carga)
    if not s and 'ESCALA_30H' in globals():
        s = {"ganho_abs": ESCALA_30H["ganho_abs"], "ganho_pct": ESCALA_30H["ganho_pct"]}
    if not s: return None
    if unidade=='R$':
        minimo, medio, maximo = s["ganho_abs"]["min"], s["ganho_abs"]["mean"], s["ganho_abs"]["max"]
    else:
        minimo, medio, maximo = s["ganho_pct"]["min"], s["ganho_pct"]["mean"], s["ganho_pct"]["max"]
    return desenhar_regua_ganho_arrow(titulo, minimo, medio, maximo, valor, unidade=unidade)


LETRAS = ["A","B","C","D","E","F","G","H","I","J","K"]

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

# --- Helpers para trilhas-resumo (tempo mínimo até IV/K) ---
LETRAS_TRILHA = ["A","B","C","D","E","F","G","H","I","J","K"]
NIVEL_IDX_TRILHA = {"I":1, "II":2, "III":3, "IV":4}

def horizontais_ate_k(letra):
    try:
        return max(0, LETRAS_TRILHA.index("K") - LETRAS_TRILHA.index(str(letra)))
    except ValueError:
        return None

def verticais_restantes(nivel):
    return max(0, NIVEL_IDX_TRILHA.get("IV",4) - NIVEL_IDX_TRILHA.get(str(nivel),4))

def passos_minimos(nivel, letra):
    h = horizontais_ate_k(letra)
    v = verticais_restantes(nivel)
    if h is None:
        return None
    return h + v, h, v  # total, horizontais, verticais

def anos_ate_topo(passos, intersticio):
    return passos * intersticio

def mini_trilhas(possibilidades, anos_restantes):
    linhas = []
    for (nivel, pad_letra, vb) in possibilidades:
        calc = passos_minimos(nivel, pad_letra)
        if calc is None:
            continue
        total, h, v = calc
        a2 = anos_ate_topo(total, 2)
        a3 = anos_ate_topo(total, 3)
        linhas.append({
            "Hipótese": f"{nivel}/{pad_letra}",
            "Passos (h+v)": f"{total} ({h}+{v})",
            "Interstício 2a": f"{a2} {'(OK)' if a2<=anos_restantes else '(excede)'}",
            "Interstício 3a": f"{a3} {'(OK)' if a3<=anos_restantes else '(excede)'}",
        })
    return linhas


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
    st.session_state["venc_atual"] = venc_atual
    st.session_state["tabela_nova"] = tabela_nova
    st.session_state["cargo_norm"] = cargo_norm

# ---------- Pós-simulação ----------
if st.session_state.get("simulou"):
    possibilidades = st.session_state.get("possibilidades_cache", [])
    total_atual_com_61 = st.session_state.get("total_atual_com_61", 0.0)
    aq_novo_pct = st.session_state.get("aq_novo_pct", 0.0)
    ats_pct = st.session_state.get("ats_pct", 0.0)
    venc_atual = st.session_state.get("venc_atual", 0.0)
    tabela_nova = st.session_state.get("tabela_nova", {})
    cargo_norm = st.session_state.get("cargo_norm", "")

    
    # === KPIs iniciais: VB atual, Valor de Referência e VB novo (1ª hipótese) ===
    if possibilidades:
        try:
            n1, p1, vb_novo_primeira = possibilidades[0]
            st.markdown("### KPIs – VB atual, Valor de Referência e VB novo")
            k1, k2, k3 = st.columns(3)
            k1.metric("VB Atual", fmt_moeda(venc_atual), "Vencimento base atualmente percebido pelo servidor")
            valor_ref = venc_atual * 1.061 if venc_atual else 0.0
            k2.metric("Valor de Referência (VB×1,061)", fmt_moeda(valor_ref), "VB atual reajustado em 6,1%, conforme proposta")
            k3.metric(f"Vencimento base novo ({n1}/{p1})", fmt_moeda(vb_novo_primeira), "Vencimento resultante após enquadramento na nova tabela")
        except Exception as e:
            st.warning(f"Não foi possível calcular os KPIs iniciais: {e}")

    
    # === KPIs – VB atual, Valor de Referência e VB novo (ANTES das hipóteses) ===
    try:
        valor_ref = venc_atual * 1.061 if venc_atual else 0.0
        if possibilidades:
            n1, p1, vb_novo_primeira = possibilidades[0]
            st.markdown("---")
            st.subheader("KPIs – VB atual, Valor de Referência e VB novo")
            col_k1, col_k2, col_k3 = st.columns(3)
            with col_k1:
                st.markdown(linha_kpi("VB Atual", fmt_moeda(venc_atual), "Vencimento base atualmente percebido pelo servidor"), unsafe_allow_html=True)
            with col_k2:
                st.markdown(linha_kpi("Valor de Referência (VB×1,061)", fmt_moeda(valor_ref), "VB atual reajustado em 6,1%, conforme proposta"), unsafe_allow_html=True)
            with col_k3:
                titulo = f"Vencimento base novo ({n1}/{p1})"
                st.markdown(linha_kpi(titulo, fmt_moeda(vb_novo_primeira), "Vencimento resultante após enquadramento na nova tabela"), unsafe_allow_html=True)
    except Exception as _e:
        try: st.caption(f"Não foi possível renderizar os KPIs iniciais: {_e}")
        except Exception: pass

    st.subheader("Hipóteses de enquadramento")
    linhas = []
    tot_novos = []
    for nivel, pad_letra, vb_novo in possibilidades:
        total_novo = vb_novo * (1 + aq_novo_pct + ats_pct)
        tot_novos.append(total_novo)

        ganho_vb_abs = vb_novo - venc_atual
        ganho_vb_pct = (ganho_vb_abs / venc_atual * 100) if venc_atual else 0.0
        ganho_total_abs = total_novo - total_atual_com_61
        aumento_pct = (ganho_total_abs / total_atual_com_61 * 100) if total_atual_com_61 else 0.0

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
            "% de aumento total": f"{aumento_pct:.2f}%"
        })
    cols_order = ["Nível","Padrão","Vencimento base atual","Vencimento base novo","Ganho VB (R$)","Ganho VB (%)","AQ Novo","ATS Novo","Total Atual (c/ 6,1%)","Total Novo","Ganho total (R$)","% de aumento total"]
    st.dataframe(pd.DataFrame(linhas)[cols_order], use_container_width=True)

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


    # KPIs – VB Atual | Valor de Referência (VB×1,061) | VB novo (hipótese escolhida)
    st.markdown("---")
    st.subheader("KPIs – VB atual, Valor de Referência e VB novo")
    if possibilidades:
        idx_ref = st.session_state.get("idx_sel", 0) if not st.session_state.get("selecionar_todas", False) else 0
        idx_ref = min(max(idx_ref, 0), len(possibilidades)-1)
        vb_novo_sel = possibilidades[idx_ref][2]
    else:
        vb_novo_sel = None

    col_k1, col_k2, col_k3 = st.columns(3)
    with col_k1:
        st.metric("VB Atual", fmt_moeda(venc_atual))
        st.caption("Vencimento base atualmente percebido pelo servidor")
    with col_k2:
        valor_ref = venc_atual * 1.061 if venc_atual else 0.0
        st.metric("Valor de Referência (VB×1,061)", fmt_moeda(valor_ref))
        st.caption("VB atual reajustado em 6,1%, conforme proposta")
    with col_k3:
        if vb_novo_sel is not None:
            st.metric("Vencimento base novo", fmt_moeda(vb_novo_sel))
        else:
            st.metric("Vencimento base novo", "-")
        st.caption("Vencimento resultante após enquadramento na nova tabela")

    # Tabela de carreira com destaque âmbar (IV -> I)
    st.markdown(f"#### Tabela de carreira (carga: **{st.session_state.get('carga_atual_key','')}**, cargo: **{cargo_norm}**)")
    niveis = ["IV","III","II","I"]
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

    # KPIs – total + VB (hipótese selecionada)
    st.markdown("---")
    st.subheader("KPIs – Ganho total com o enquadramento")

    # === KPI – Ganho ao chegar ao topo (IV/K) ===
    try:
        vb_top = tabela_nova.get("IV", {}).get("K")
    except Exception:
        vb_top = None
    if vb_top is not None:
        try:
            total_top = vb_top * (1 + aq_novo_pct + ats_pct)
            ganho_abs_top = total_top - total_atual_com_61
            ganho_pct_top = (ganho_abs_top / total_atual_com_61 * 100) if total_atual_com_61 else 0.0

            st.markdown("""---""")
            st.subheader("KPI – Ganho ao chegar ao topo (IV/K)")
            g1, g2, g3, g4 = st.columns(4)
            g1.metric("VB topo (IV/K)", fmt_moeda(vb_top))
            g2.metric("Total no topo (AQ novo + ATS)", fmt_moeda(total_top))
            g3.metric("Total atual (c/ 6,1%)", fmt_moeda(total_atual_com_61))
            g4.metric("Ganho total no topo", fmt_moeda(ganho_abs_top), f"{ganho_pct_top:.2f}%")
        except Exception as _e:
            try:
                st.warning(f"Falha no KPI topo: {_e}")
            except Exception:
                pass

    # --- Trilhas de Evolução (tempo mínimo até IV/K) ---
    st.markdown("""---""")
    st.markdown("### Trilhas de Evolução (tempo mínimo até IV/K)")
    try:
        trilhas = mini_trilhas(possibilidades, anos_restantes)
        if trilhas:
            import pandas as _pd
            st.dataframe(_pd.DataFrame(trilhas), use_container_width=True)
            st.caption("Cálculo mínimo: passos = horizontais até K + verticais restantes; tempo ≈ passos × interstício (2a ou 3a). Vertical mantém o mesmo padrão no nível seguinte.")
        else:
            st.info("Não foi possível calcular trilhas para as hipóteses encontradas.")
    except Exception as _e:
        try:
            st.warning(f"Erro ao calcular trilhas-resumo: {_e}")
        except Exception:
            pass

    # --- Mini-Conclusão ---
    st.markdown("""---""")
    st.markdown("### Mini-Conclusão")
    try:
        if possibilidades:
            n0, p0, vb0 = possibilidades[0]
            total_novo0 = vb0 * (1 + aq_novo_pct + ats_pct)
            aumento0 = ((total_novo0 - total_atual_com_61) / total_atual_com_61) * 100 if total_atual_com_61 else 0.0
            msg = (
                "Foram encontradas {} hipótese(s) de enquadramento. Exemplo (1ª hipótese {} / {}): "
                "VB novo {}, Total Novo {} vs. Total Atual {} → {:.2f}%. "
                "As trilhas acima mostram o tempo mínimo estimado para atingir IV/K com interstícios de 2 e 3 anos."
            ).format(len(possibilidades), n0, p0, fmt_moeda(vb0), fmt_moeda(total_novo0), fmt_moeda(total_atual_com_61), aumento0)
            st.success(msg)
        else:
            st.info("Sem hipóteses de enquadramento para concluir.")
    except Exception as _e:
        try:
            st.warning(f"Erro na mini-conclusão: {_e}")
        except Exception:
            pass

    if tot_novos:
        idx_ref = st.session_state.get("idx_sel", 0) if not st.session_state.get("selecionar_todas", False) else 0
        idx_ref = min(max(idx_ref, 0), len(tot_novos)-1)
        total_novo_ref = tot_novos[idx_ref]
        ganho_total_abs = total_novo_ref - total_atual_com_61
        ganho_total_pct = (ganho_total_abs / total_atual_com_61 * 100) if total_atual_com_61 else 0.0
        ganho_total_pct = (ganho_total_abs / total_atual_com_61 * 100) if total_atual_com_61 else 0.0
        vb_escolhido = possibilidades[idx_ref][2] if possibilidades else venc_atual
        ganho_vb_abs = vb_escolhido - venc_atual
        ganho_vb_pct = (ganho_vb_abs / venc_atual * 100) if venc_atual else 0.0
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Ganho total (R$)", fmt_moeda(ganho_total_abs))
        c2.metric("Ganho total (%)", f"{ganho_total_pct:.2f}%")
        c3.metric("Ganho no VB (R$)", fmt_moeda(ganho_vb_abs))
        c4.metric("Ganho no VB (%)", f"{ganho_vb_pct:.2f}%")

    
    # Réguas (com seta) para ganho absoluto e percentual – estilo v5
    try:
        carga_atual = st.session_state.get('carga_atual_key', '30h')
        ganho_abs = ganho_total_abs
        ganho_pct = ganho_total_pct
        fig_abs = desenhar_regua_ganho_dinamica_arrow(f"Escala de Ganho Absoluto ({carga_atual}) – com seta", valor=ganho_abs, unidade="R$", carga=carga_atual)
        if fig_abs: st.pyplot(fig_abs)
        fig_pct = desenhar_regua_ganho_dinamica_arrow(f"Escala de Ganho Percentual ({carga_atual}) – com seta", valor=ganho_pct, unidade="%", carga=carga_atual)
        if fig_pct: st.pyplot(fig_pct)
    except Exception as _e:
        try: st.caption(f"Não foi possível renderizar as réguas: {_e}")
        except Exception: pass

# Trilhas (destino -> topo K)
    with st.expander("Trilhas de carreira (hipótese selecionada)", expanded=False):
        try:
            if possibilidades:
                idx_ref = st.session_state.get("idx_sel", 0)
                idx_ref = min(max(idx_ref, 0), len(possibilidades)-1)
                nv_sel, pad_sel, vb_sel = possibilidades[idx_ref]
                vb_top = None
                try:
                    vb_top = float(tabela_nova.get(nv_sel, {}).get("K"))
                except Exception:
                    vb_top = None
                trilhas_linhas = []
                trilhas_linhas.append({"Etapa":"Destino (enquadramento)","Nível":nv_sel,"Padrão":pad_sel,"VB":fmt_moeda(vb_sel)})
                if vb_top is not None:
                    trilhas_linhas.append({"Etapa":"Topo do nível (K)","Nível":nv_sel,"Padrão":"K","VB":fmt_moeda(vb_top)})
                    ganho_topo_abs = vb_top - vb_sel
                    ganho_topo_pct = (ganho_topo_abs / vb_sel * 100) if vb_sel else 0.0
                    st.metric("Ganho até o topo (VB)", fmt_moeda(ganho_topo_abs), f"{ganho_topo_pct:.2f}%")
                st.dataframe(trilhas_linhas, use_container_width=True)
            else:
                st.info("Sem hipóteses para montar trilhas.")
        except Exception as _e:
            try:
                st.warning(f"Falha ao montar trilhas: {_e}")
            except Exception:
                pass


    
    # ==========================
    # TRILHAS COMPLETAS DE PROGRESSÃO (CENÁRIOS 2 e 3 ANOS, topo = IV/K)
    # ==========================
    st.markdown("---")
    st.subheader("Trilhas completas de progressão (horizontal e/ou vertical)")

    with st.expander("Notas sobre as regras usadas nesta simulação", expanded=False):
        st.markdown("""
        - **Horizontal**: avança de uma letra para a próxima dentro do **mesmo nível** (ex.: C → D → ... → K).
        - **Vertical**: se houver **título novo** (Graduação, Especialização, Mestrado, Doutorado, curso 450h), 
          a simulação permite **um acesso vertical** para o **próximo nível**, mantendo o **mesmo padrão** (ex.: III/J → II/J → IV/J).
        - **Topo da carreira**: considerado **Nível IV / Letra K**.
        - **Horizonte**: a simulação é interrompida ao chegar ao topo da carreira **ou** quando a **idade prevista ≥ 75**.
        """)

    LETRAS = list("ABCDEFGHIJK")
    ordem_niveis = ["IV","III","II","I"]

    def _letra_idx(letra):
        try:
            return LETRAS.index(str(letra))
        except Exception:
            return 0
    def _proxima_letra(letra):
        i = _letra_idx(letra)
        return LETRAS[i+1] if i < len(LETRAS)-1 else None
    def _nivel_acima(nv):
        if nv not in ordem_niveis:
            return None
        i = ordem_niveis.index(nv)
        if i < len(ordem_niveis)-1:
            return ordem_niveis[i+1]
        return None
    def _is_topo(nv, letra):
        return str(nv) == "IV" and str(letra) == "K"

    vertical_disponivel = str(titulo_novo) != "Nenhum"

    from datetime import date
    ano_base = date.today().year

    def trilha_progresso(nv_ini, letra_ini, idade_ini, intersticio, tabela, permitir_vertical, prioridade_vertical):
        passos = []
        idade_atual = int(idade_ini)
        anos_passados = 0
        nv = str(nv_ini)
        lt = str(letra_ini)

        def registrar(nv, lt, anos_passados):
            try:
                vb = float(tabela.get(nv, {}).get(lt))
            except Exception:
                vb = None
            passos.append({
                "Ano": ano_base + anos_passados,
                "Idade": idade_atual + anos_passados,
                "Nível": nv,
                "Padrão": lt,
                "VB": vb
            })

        registrar(nv, lt, anos_passados)
        fez_vertical = False

        for _ in range(200):
            if _is_topo(nv, lt): break
            if idade_atual + anos_passados >= 75: break

            movimento = None
            if prioridade_vertical and permitir_vertical and not fez_vertical:
                proximo_nv = _nivel_acima(nv)
                if proximo_nv is not None:
                    movimento = "V"
                else:
                    movimento = "H"
            else:
                prox_lt = _proxima_letra(lt)
                if prox_lt is not None:
                    movimento = "H"
                else:
                    if permitir_vertical and not fez_vertical:
                        proximo_nv = _nivel_acima(nv)
                        if proximo_nv is not None:
                            movimento = "V"
                        else:
                            movimento = None
                    else:
                        movimento = None

            if movimento is None: break
            anos_passados += intersticio

            if movimento == "H":
                lt = _proxima_letra(lt)
                registrar(nv, lt, anos_passados)
            elif movimento == "V":
                nv_prox = _nivel_acima(nv)
                if nv_prox is None: break
                nv = nv_prox
                # mantém o mesmo padrão (não reinicia em A)
                fez_vertical = True
                registrar(nv, lt, anos_passados)

        for p in passos:
            p["VB_fmt"] = fmt_moeda(p["VB"]) if p["VB"] is not None else "-"
        return passos

    if possibilidades:
        idx_ref = st.session_state.get("idx_sel", 0) if not st.session_state.get("selecionar_todas", False) else 0
        idx_ref = min(max(idx_ref, 0), len(possibilidades)-1)
        nv_sel, pad_sel, vb_sel = possibilidades[idx_ref]

        # Sempre mostrar todos os cenários (2 e 3 anos × horizontal/vertical)
        for interX in [2,3]:
            for estrategia, prioridade_vertical in [("Horizontal primeiro", False), ("Vertical primeiro", True)]:
                st.markdown(f"### Cenário: interstício {interX} anos – {estrategia}")
                trilha_out = trilha_progresso(
                    nv_sel, pad_sel, idade, interX, tabela_nova,
                    permitir_vertical=vertical_disponivel,
                    prioridade_vertical=prioridade_vertical
                )
                if not trilha_out:
                    st.info("Sem progressões possíveis.")
                    continue
                anos_totais = (trilha_out[-1]["Ano"] - ano_base)
                idade_final = trilha_out[-1]["Idade"]
                chegou_topo = _is_topo(trilha_out[-1]["Nível"], trilha_out[-1]["Padrão"])

                k1, k2, k3 = st.columns(3)
                k1.metric("Duração da trilha (anos)", f"{anos_totais}")
                k2.metric("Idade ao final", f"{idade_final}")
                k3.metric("Chegou ao topo IV/K?", "Sim" if chegou_topo else "Não")

                df_trilha = pd.DataFrame(trilha_out)[["Ano","Idade","Nível","Padrão","VB_fmt"]]
                df_trilha = df_trilha.rename(columns={"VB_fmt":"Vencimento Base"})
                st.dataframe(df_trilha, use_container_width=True)

                try:
                    import matplotlib.pyplot as plt
                    xs = [p["Ano"] for p in trilha_out]
                    ys = [p["Idade"] for p in trilha_out]
                    labels = [f'{p["Nível"]}/{p["Padrão"]}' for p in trilha_out]
                    fig, ax = plt.subplots(figsize=(7, 2.8))
                    ax.plot(xs, ys, marker="o")
                    for i, lbl in enumerate(labels):
                        ax.text(xs[i], ys[i], f" {lbl}", fontsize=8, va="bottom")
                    ax.set_xlabel("Ano")
                    ax.set_ylabel("Idade")
                    ax.set_title(f"Linha do tempo – {estrategia}, interstício {interX}")
                    st.pyplot(fig)
                except Exception as e:
                    st.warning(f"Falha ao gerar timeline: {e}")

    else:
        st.info("Faça a simulação e selecione uma hipótese de enquadramento para ver as trilhas.")
