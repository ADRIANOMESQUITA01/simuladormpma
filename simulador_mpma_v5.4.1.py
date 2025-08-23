import json
import streamlit as st

## PD_SHIM_START
try:
    pd  # type: ignore[name-defined]
except NameError:
    import pandas as pd  # fallback import
## PD_SHIM_END
# === Salvaguardas para variáveis usadas em gráficos/KPIs ===
# idx_sel: índice da hipótese selecionada (padrão = 0)
try:
    idx_sel
except NameError:
    idx_sel = 0

# carga_atual: carga horária considerada para as escalas das réguas
try:
    carga_atual  # já definida em outro ponto
except NameError:
    try:
        carga_atual = carga_usada
    except Exception:
        try:
            carga_atual = carga
        except Exception:
            carga_atual = "30h"
# === Fim das salvaguardas ===

# === Salvaguardas complementares (evita NameError antes de simular) ===
try:
    possibilidades
except NameError:
    possibilidades = []
try:
    aq_novo_pct
except NameError:
    aq_novo_pct = 0.0
try:
    ats_pct
except NameError:
    ats_pct = 0.0
try:
    total_atual_com_61
except NameError:
    total_atual_com_61 = 0.0
try:
    linhas
except NameError:
    linhas = []
# === Fim das salvaguardas complementares ===


# === Utils de formatação & UI ===
import math
from typing import Optional
def fmt_moeda(v: float) -> str:
    try:
        v = float(v)
    except Exception:
        v = 0.0
    s = f"R$ {v:,.2f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")
def fmt_pct(x: float, casas: int = 2) -> str:
    try:
        val = float(x)
    except Exception:
        return "0%"
    return f"{val:.{casas}f}%"
def badge(texto: str, cor: str = "#2E7D32") -> str:
    return f"""
    <span style="display:inline-block;padding:2px 8px;
                 border-radius:999px;font-size:12px;font-weight:600;
                 color:white;background:{cor};margin-left:6px">
        {texto}
    </span>
    """
def linha_kpi(label: str, valor: str, subtitulo: Optional[str] = None) -> str:
    sub = f"<div style='font-size:12px;color:#666'>{subtitulo}</div>" if subtitulo else ""
    return f"""
    <div style="padding:10px 12px;border:1px solid #eee;border-radius:8px">
      <div style="font-size:12px;color:#666">{label}</div>
      <div style="font-size:20px;font-weight:700">{valor}</div>
      {sub}
    </div>
    """
def percentil(valor: float, minimo: float, maximo: float) -> float:
    if maximo <= minimo:
        return 50.0
    pos = (valor - minimo) * 100.0 / (maximo - minimo)
    return max(0.0, min(100.0, pos))
# ==== Régua com seta e cor dinâmica ====
def _clamp(v, lo, hi):
    return max(lo, min(hi, v))
def _posicao_percentual(valor, minimo, maximo):
    try:
        valor = float(valor)
    except Exception:
        return 50.0
    if maximo <= minimo:
        return 50.0
    return _clamp((valor - minimo) * 100.0 / (maximo - minimo), 0.0, 100.0)
def _cor_da_seta(pos_0a100, pos_medio_0a100):
    dist = pos_0a100 - pos_medio_0a100
    lim_baixo = -30.0
    lim_alto  =  30.0
    if dist < lim_baixo:
        return "tab:blue"
    elif dist > lim_alto:
        return "tab:red"
    else:
        return "tab:green"
def desenhar_regua_ganho_arrow(titulo, minimo, medio, maximo, valor, unidade="R$"):
    import matplotlib.pyplot as plt
    p_min   = 0.0
    p_max   = 100.0
    p_med   = _posicao_percentual(medio, minimo, maximo)
    p_val   = _posicao_percentual(valor, minimo, maximo)
    cor_seta = _cor_da_seta(p_val, p_med)
    fig, ax = plt.subplots(figsize=(7.5, 1.6))
    ax.set_xlim(0, 100); ax.set_ylim(0, 1)
    ax.get_yaxis().set_visible(False)
    ax.hlines(0.5, 0, 100, linewidth=6)
    for p, rot in [(p_min, minimo), (p_med, medio), (p_max, maximo)]:
        ax.vlines(p, 0.35, 0.65, linewidth=2)
        if unidade == "R$":
            txt = f"{unidade} {rot:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        else:
            txt = f"{rot:.2f}%"
        ax.text(p, 0.82, txt, ha="center", va="bottom", fontsize=9)
    if unidade == "R$":
        val_txt = f"{unidade} {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    else:
        val_txt = f"{valor:.2f}%"
    ax.annotate(
        f"Ganho do servidor\n{val_txt}",
        xy=(p_val, 0.52), xycoords=("data", "data"),
        xytext=(p_val, 0.95), textcoords=("data", "data"),
        ha="center", va="bottom", fontsize=9, color=cor_seta,
        arrowprops=dict(arrowstyle="->", color=cor_seta, lw=2)
    )
    ax.set_title(titulo, fontsize=11)
    try:
        plt.show()
    except Exception:
        pass
    return fig
def desenhar_regua_ganho_dinamica_arrow(titulo, valor, unidade='R$', carga='30h'):
    """Wrapper dinâmico: usa ESCALAS_DINAMICAS (ou fallback) e chama a régua com seta."""
    import matplotlib.pyplot as plt
    s = None
    if 'ESCALAS_DINAMICAS' in globals() and isinstance(ESCALAS_DINAMICAS, dict):
        s = ESCALAS_DINAMICAS.get(carga)
    if not s and 'ESCALA_30H' in globals():
        s = {"ganho_abs": ESCALA_30H["ganho_abs"], "ganho_pct": ESCALA_30H["ganho_pct"]}
    if not s:
        return None
    if unidade == 'R$':
        minimo, medio, maximo = s["ganho_abs"]["min"], s["ganho_abs"]["mean"], s["ganho_abs"]["max"]
    else:
        minimo, medio, maximo = s["ganho_pct"]["min"], s["ganho_pct"]["mean"], s["ganho_pct"]["max"]
    fig = desenhar_regua_ganho_arrow(titulo, minimo, medio, maximo, valor, unidade=unidade)
    return fig
# ===== Escala de Ganho (derivada da base 30h) =====
ESCALA_30H = {
    "ganho_abs": {"min": 26.80, "mean": 823.44, "max": 3171.42},
    "ganho_pct": {"min": 0.24,  "mean": 5.43,   "max": 13.36}
}
def _clamp(v, lo, hi):
    return max(lo, min(hi, v))
def posicao_na_escala(valor, minimo, maximo):
    """Retorna posição percentual (0–100) do valor entre mínimo e máximo."""
    try:
        valor = float(valor)
    except Exception:
        return 0.0
    if maximo <= minimo:
        return 50.0
    return _clamp((valor - minimo) * 100.0 / (maximo - minimo), 0.0, 100.0)
def desenhar_regua_ganho(titulo, minimo, medio, maximo, valor, unidade="R$"):
    import matplotlib.pyplot as plt
    # normalizar
    def _pos(v):
        if maximo <= minimo:
            return 50.0
        return _clamp((v - minimo) * 100.0 / (maximo - minimo), 0.0, 100.0)
    pos = _pos(valor)
    pos_medio = _pos(medio)
    # figura
    fig, ax = plt.subplots(figsize=(7.0, 1.2))
    ax.set_xlim(0, 100); ax.set_ylim(0, 1)
    ax.get_yaxis().set_visible(False)
    # trilho
    ax.hlines(0.5, 0, 100, linewidth=6)
    # ticks: min, mean, max
    for p, label_val in [(0, minimo), (pos_medio, medio), (100, maximo)]:
        ax.vlines(p, 0.35, 0.65, linewidth=2)
        if unidade == "R$":
            txt = f"{unidade} {label_val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        else:
            txt = f"{label_val:.2f}%"
        ax.text(p, 0.8, txt, ha="center", va="bottom", fontsize=9)
    # marcador do caso
    marker = "▲"
    if unidade == "R$":
        valor_fmt = f"{unidade} {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    else:
        valor_fmt = f"{valor:.2f}%"
    ax.text(pos, 0.2, f"{marker} {valor_fmt}", ha="center", va="top", fontsize=10)
    ax.set_title(titulo, fontsize=11)
    try:
        import matplotlib.pyplot as plt
        plt.show()
    except Exception:
        pass
    return fig
st.set_page_config(page_title="Simulador MPMA – v5", layout="wide")
st.title("Simulador MPMA – v5")
JSON_PATH = "dicionario.json"
@st.cache_data
def carregar_tabelas():
    with open(JSON_PATH, "r", encoding="utf-8") as f:
        return json.load(f)
tabelas = carregar_tabelas()
AQ_ATUAL = tabelas["AQ_atual"]
AQ_NOVO  = tabelas["AQ_novo"]
# ---------------------- Utilidades ----------------------
def normaliza_cargo(c):
    c = (c or "").strip().lower()
    if "analista" in c:
        return "Analista Ministerial"
    if "auxiliar" in c:
        return "Auxiliar Ministerial"
    if "técn" in c or "tecn" in c:
        return "Técnico Ministerial"
    return c
def classe_por_padrao(p):
    # A: 1-5; B: 6-10; C: 11-15
    if 1 <= p <= 5:
        return "A"
    if 6 <= p <= 10:
        return "B"
    if 11 <= p <= 15:
        return "C"
    return None
def ats_percent(anos):
    # 5% a cada 5 anos; teto 35%
    blocos = max(0, anos // 5)
    return min(blocos * 0.05, 0.35)
def buscar_enquadramentos(valor_ref, tabela_nova):
    # Regra de enquadramento:
    # 1) retorna TODAS as posições (nível/padrão) com valor exatamente igual ao valor de referência;
    # 2) se não houver, retorna TODAS as posições com o MENOR valor imediatamente superior.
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
def fmt_moeda(v):
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
def cargas_disponiveis_para_cargo(cargo_norm):
    disponiveis = []
    for carga_key, cargos_map in tabelas.get("FGV", {}).items():
        if cargo_norm in cargos_map:
            disponiveis.append(carga_key)
    return disponiveis
# --- Trilhas / tempo até o topo ---
LETRAS = ["A","B","C","D","E","F","G","H","I","J","K"]
NIVEL_IDX = {"I":1, "II":2, "III":3, "IV":4}
def horizontais_ate_k(letra):
    try:
        return max(0, LETRAS.index("K") - LETRAS.index(letra))
    except ValueError:
        return None
def verticais_restantes(nivel):
    return max(0, NIVEL_IDX.get("IV",4) - NIVEL_IDX.get(nivel,4))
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
# ---------------------- Entradas ----------------------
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
# Classe é derivada automaticamente do padrão
classe = classe_por_padrao(padrao)
st.info(f"Classe atual inferida pelo Padrão {padrao}: {classe} (A:1–5, B:6–10, C:11–15)")
# ---------------------- Validações e dados ----------------------
cargo_norm = normaliza_cargo(cargo)
# Guard-rail: Auxiliar não possui 35h
if cargo_norm == "Auxiliar Ministerial" and carga == "35h":
    st.error("Auxiliar Ministerial não possui tabela FGV de 35h. Selecione 30h.")
    st.stop()
# Vencimento base atual
venc_atual = (
    tabelas.get("atual", {})
           .get(cargo_norm, {})
           .get(classe, {})
           .get(str(padrao), None)
)
if venc_atual is None:
    classes_disp = list(tabelas.get("atual", {}).get(cargo_norm, {}).keys())
    padroes_disp = list(tabelas.get("atual", {}).get(cargo_norm, {}).get(classe, {}).keys())
    msg_extra = f"Padrões disponíveis na classe {classe}: {', '.join(padroes_disp) if padroes_disp else '—'}"
    st.error(
        "Combinação não encontrada na carreira atual.\n\n"
        f"- Cargo informado: {cargo} (interno: {cargo_norm})\n"
        f"- Classe inferida: {classe} • Padrão: {padrao}\n\n"
        f"Classes disponíveis para {cargo_norm}: {', '.join(classes_disp) if classes_disp else '—'}\n"
        f"{msg_extra}"
    )
    st.stop()
# Tabela FGV alvo (com fallback de carga, se necessário)
def cargas_disponiveis_para_cargo(cargo_norm):
    disponiveis = []
    for carga_key, cargos_map in tabelas.get("FGV", {}).items():
        if cargo_norm in cargos_map:
            disponiveis.append(carga_key)
    return disponiveis
cargas_ok = cargas_disponiveis_para_cargo(cargo_norm)
carga_usada = carga
if carga not in tabelas.get("FGV", {}) or cargo_norm not in tabelas["FGV"][carga]:
    if cargas_ok:
        carga_usada = cargas_ok[0]  # primeira disponível
        st.warning(f"A combinação {cargo_norm} / {carga} não existe no dicionário. "
                   f"Usando automaticamente {carga_usada} (disponível para este cargo).")
    else:
        st.error("Não há nenhuma carga horária disponível para este cargo no dicionário FGV.")
        st.stop()
tabela_nova = tabelas["FGV"][carga_usada][cargo_norm]
# ---------------------- Ação ----------------------
if st.button("Simular"):
            # Cache das hipóteses para persistir seleção entre reruns
    st.session_state["possibilidades_cache"] = possibilidades
    valor_ref = venc_atual * 1.061  # 6,1%
    possibilidades = buscar_enquadramentos(valor_ref, tabela_nova)
    aq_atual_pct = AQ_ATUAL.get(titulo_atual, 0.0)
    aq_novo_pct  = AQ_NOVO.get(titulo_novo, 0.0)
    ats_pct      = ats_percent(anos_servico)
    total_atual_com_61 = (venc_atual + (aq_atual_pct * venc_atual) + (ats_pct * venc_atual)) * 1.061
    # KPIs principais
    if carga_usada != carga:
        st.caption(f"Obs.: cálculos realizados com a tabela {carga_usada} por indisponibilidade de {carga} para este cargo no dicionário.")
    if not possibilidades:
        st.warning("Nenhuma posição encontrada igual ao valor de referência ou com o menor valor imediatamente superior.")
    else:        # === KPIs principais (após hipóteses): VB Atual, Valor de Referência e VB novo (hipótese selecionada) ===
        try:
            n1, p1, vb_novo_primeira = possibilidades[idx_sel] if 'idx_sel' in locals() and possibilidades else possibilidades[0]
            k1, k2, k3 = st.columns(3)
            k1.metric("VB Atual", fmt_moeda(venc_atual))
            k2.metric("Valor de Referência (VB×1,061)", fmt_moeda(valor_ref))
            k3.metric("Vencimento base novo", fmt_moeda(vb_novo_primeira))
            k1.caption("Vencimento base atualmente percebido pelo servidor")
            k2.caption("VB atual reajustado em 6,1%, conforme proposta")
            k3.caption("Vencimento resultante após enquadramento na nova tabela")
        except Exception:
            pass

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
                "% de aumento total": f"{aumento_pct:.2f}%"
            })
        st.subheader("Hipóteses de enquadramento")
    st.dataframe(linhas, use_container_width=True)
    

# -- Selecionar hipótese de enquadramento --
try:
    poss = st.session_state.get("possibilidades_cache", possibilidades)
    opcoes = [f"{n}/{p}" for (n,p,_) in poss] if poss else []
    if opcoes:
        # Controle "Selecionar todas"
        selecionar_todas = False
        if len(opcoes) >= 2:
            selecionar_todas = st.checkbox("Selecionar todas as hipóteses", value=st.session_state.get("selecionar_todas", False))
            st.session_state["selecionar_todas"] = selecionar_todas

        if selecionar_todas:
            idx_sel = 0  # índice base; usaremos todas na marcação
            st.session_state["idx_sel"] = idx_sel
            selecionados = list(range(len(opcoes)))
        else:
            idx_sel = st.radio("Selecione uma hipótese", list(range(len(opcoes))), format_func=lambda i: opcoes[i], horizontal=True, index=st.session_state.get("idx_sel", 0))
            st.session_state["idx_sel"] = idx_sel
            selecionados = [idx_sel]

        # Atualizar coluna "Selecionada" em 'linhas'
        try:
            sel_pairs = set((str(poss[i][0]), str(poss[i][1])) for i in selecionados)
            for _row in linhas:
                try:
                    _row["Selecionada"] = (str(_row.get("Nível")), str(_row.get("Padrão"))) in sel_pairs
                except Exception:
                    _row["Selecionada"] = False
        except Exception:
            pass

except Exception:
    pass
# Marcar "Selecionada" e oferecer CSV
    try:
        if possibilidades:
            n_sel, p_sel, _vb_sel = possibilidades[idx_sel]
            for _row in linhas:
                try:
                    _row["Selecionada"] = (str(_row.get("Nível")) == str(n_sel)) and (str(_row.get("Padrão")) == str(p_sel))
                except Exception:
                    _row["Selecionada"] = False
        else:
            for _row in linhas:
                _row["Selecionada"] = False
    except Exception as _e:
        pass

# === Tabela de carreira correspondente (cargo & carga em análise) ===
try:
    cargo_norm = normaliza_cargo(cargo)
    carga_key = str(carga_usada)
    mapa_cargo = tabelas.get("FGV", {}).get(carga_key, {}).get(cargo_norm, {})
    if mapa_cargo:
        niveis = ["I","II","III","IV"]
        letras = ["A","B","C","D","E","F","G","H","I","J","K"]
        import numpy as np
        data = []
        for nv in niveis:
            linha = []
            for lt in letras:
                try:
                    val = float(mapa_cargo.get(nv, {}).get(lt)) if mapa_cargo.get(nv, {}).get(lt) is not None else np.nan
                except Exception:
                    val = np.nan
                linha.append(val)
            data.append(linha)
        import pandas as pd
        df_carreira = pd.DataFrame(data, index=niveis, columns=letras)

        # Destaque das hipóteses de enquadramento
        marcacoes = set()
        try:
            poss = st.session_state.get("possibilidades_cache", possibilidades)
            selecionar_todas = st.session_state.get("selecionar_todas", False)
            if poss:
                if selecionar_todas:
                    for (nv, lt, _vb) in poss:
                        marcacoes.add((str(nv), str(lt)))
                else:
                    idx_sel = st.session_state.get("idx_sel", 0)
                    n_sel, p_sel, _vb = poss[idx_sel]
                    marcacoes.add((str(n_sel), str(p_sel)))
        except Exception:
            pass

        def _hl_func(cell):
            return "background-color: #FFE08A; font-weight: 700;"

        def highlight(df):
            styles = pd.DataFrame("", index=df.index, columns=df.columns)
            for (nv, lt) in marcacoes:
                if nv in styles.index and lt in styles.columns:
                    styles.loc[nv, lt] = _hl_func(df.loc[nv, lt])
            return styles

        styled = df_carreira.style.format(lambda v: fmt_moeda(v) if pd.notna(v) else "-").apply(highlight, axis=None)
        st.markdown("#### Tabela de carreira (carga: **%s**, cargo: **%s**)" % (carga_key, cargo_norm))
        st.dataframe(styled, use_container_width=True)
    else:
        st.info("Tabela de carreira não encontrada para este cargo/carga.")
except Exception as _e:
    try:
        st.warning(f"Falha ao exibir tabela de carreira: {_e}")
    except Exception:
        pass


# === KPI – Ganho total com o enquadramento (1ª hipótese, menor e maior) ===
        if tot_novos:
            total_novo_ref = tot_novos[0]  # 1ª hipótese (ordenada por nível/padrão)
            ganho_ref_abs = total_novo_ref - total_atual_com_61
            ganho_ref_pct = (ganho_ref_abs / total_atual_com_61 * 100) if total_atual_com_61 else 0.0
            total_novo_min = min(tot_novos)
            total_novo_max = max(tot_novos)
            ganho_min_abs = total_novo_min - total_atual_com_61
            ganho_min_pct = (ganho_min_abs / total_atual_com_61 * 100) if total_atual_com_61 else 0.0
            ganho_max_abs = total_novo_max - total_atual_com_61
            ganho_max_pct = (ganho_max_abs / total_atual_com_61 * 100) if total_atual_com_61 else 0.0
            st.markdown("---")
            st.subheader("KPIs – Ganho total com o enquadramento")
            e1, e2, e3 = st.columns(3)
            e1.metric("Referência (1ª hipótese)", fmt_moeda(ganho_ref_abs), f"{ganho_ref_pct:.2f}%")
            e2.metric("Menor ganho", fmt_moeda(ganho_min_abs), f"{ganho_min_pct:.2f}%")
            e3.metric("Maior ganho", fmt_moeda(ganho_max_abs), f"{ganho_max_pct:.2f}%")
        # KPI – Ganho ao chegar ao topo (IV/K)
        vb_top = tabelas["FGV"][carga_usada][cargo_norm]["IV"].get("K")
        if vb_top is not None:
            total_top = vb_top * (1 + aq_novo_pct + ats_pct)
            ganho_abs = total_top - total_atual_com_61
            ganho_pct = (ganho_abs / total_atual_com_61 * 100) if total_atual_com_61 else 0.0
            st.markdown("---")
            st.subheader("KPI – Ganho ao chegar ao topo (IV/K)")
            g1, g2, g3, g4 = st.columns(4)
            g1.metric("VB topo (IV/K)", fmt_moeda(vb_top))
            g2.metric("Total no topo (AQ novo + ATS)", fmt_moeda(total_top))
            g4.metric("Ganho total no topo", fmt_moeda(ganho_abs), f"{ganho_pct:.2f}%")
        # --- Trilhas de Evolução (resumo) ---
        st.markdown("---")
        st.markdown("### Trilhas de Evolução (tempo mínimo até IV/K)")
        trilhas = mini_trilhas(possibilidades, anos_restantes)
        if trilhas:
            st.dataframe(trilhas, use_container_width=True)
            st.caption("Cálculo mínimo: passos = horizontais até K + verticais restantes; tempo ≈ passos × interstício (2a ou 3a). Vertical mantém o mesmo padrão no nível seguinte.")
        else:
            st.info("Não foi possível calcular trilhas para as hipóteses encontradas.")
        # --- Mini-Conclusão (corrigida) ---
        st.markdown("---")
        st.markdown("### Mini-Conclusão")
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
else:
    st.info("Defina os parâmetros e clique em **Simular**.")


with st.expander("Critério para KPIs/gráficos", expanded=False):
    try:
        idx_sel
    except NameError:
        idx_sel = 0
    criterios = ["Primeira hipótese", "Maior ganho absoluto", "Maior ganho percentual"]
    crit = st.selectbox("Critério para KPIs/gráficos", criterios, index=0)
    if possibilidades:
        enr = []
        for i, (n_, p_, vb_) in enumerate(possibilidades):
            total_novo_ = vb_ * (1 + aq_novo_pct + ats_pct)
            ganho_abs_ = total_novo_ - total_atual_com_61
            ganho_pct_ = (ganho_abs_ / total_atual_com_61 * 100) if total_atual_com_61 else 0.0
            enr.append((i, total_novo_, ganho_abs_, ganho_pct_))
        if crit == "Maior ganho absoluto":
            idx_sel = max(enr, key=lambda t: t[2])[0]
        elif crit == "Maior ganho percentual":
            idx_sel = max(enr, key=lambda t: t[3])[0]

with st.expander("Gráficos – Ganho no enquadramento (hipótese selecionada)", expanded=False):
    if possibilidades:
        n1, p1, vb_novo_primeira = possibilidades[idx_sel]
        total_novo_primeira = vb_novo_primeira * (1 + aq_novo_pct + ats_pct)
        ganho_abs_enq = total_novo_primeira - total_atual_com_61
        ganho_pct_enq = (ganho_abs_enq / total_atual_com_61 * 100) if total_atual_com_61 else 0.0
        fig_abs_enq = desenhar_regua_ganho_dinamica_arrow(
            f"Escala de Ganho Absoluto no Enquadramento ({carga_atual}) – com seta",
            valor=ganho_abs_enq, unidade="R$", carga=carga_atual
        )
        if fig_abs_enq:
            with st.expander("Gráfico", expanded=False):
                st.pyplot(fig_abs_enq)
        fig_pct_enq = desenhar_regua_ganho_dinamica_arrow(
            f"Escala de Ganho Percentual no Enquadramento ({carga_atual}) – com seta",
            valor=ganho_pct_enq, unidade="%", carga=carga_atual
        )
        if fig_pct_enq:
            with st.expander("Gráfico", expanded=False):
                st.pyplot(fig_pct_enq)
    else:
        st.info("Sem hipóteses para gerar gráficos.")


# ===== Escalas dinâmicas a partir de CSV =====
import pandas as pd
def _calc_stats_from_csv(csv_path):
    try:
        df = pd.read_csv(csv_path)
    except Exception:
        return None
    # Normalizar nomes de colunas conhecidos
    # Esperado: 'Ganho_absoluto', 'Ganho_percentual(%)'
    if 'Ganho_absoluto' not in df.columns:
        # tentar variantes
        for alt in ['Ganho Absoluto','ganho_absoluto','Ganho_abs','Ganho (R$)']:
            if alt in df.columns:
                df['Ganho_absoluto'] = pd.to_numeric(df[alt], errors='coerce')
                break
    else:
        df['Ganho_absoluto'] = pd.to_numeric(df['Ganho_absoluto'], errors='coerce')
    if 'Ganho_percentual(%)' not in df.columns:
        for alt in ['Ganho Percentual','ganho_percentual','Ganho_%','Ganho (%)']:
            if alt in df.columns:
                df['Ganho_percentual(%)'] = pd.to_numeric(df[alt], errors='coerce')
                break
    else:
        df['Ganho_percentual(%)'] = pd.to_numeric(df['Ganho_percentual(%)'], errors='coerce')
    if 'Ganho_absoluto' not in df.columns or 'Ganho_percentual(%)' not in df.columns:
        return None
    df = df.dropna(subset=['Ganho_absoluto','Ganho_percentual(%)'])
    if df.empty:
        return None
    return {
        "ganho_abs": {
            "min": float(df['Ganho_absoluto'].min()),
            "mean": float(df['Ganho_absoluto'].mean()),
            "max": float(df['Ganho_absoluto'].max())
        },
        "ganho_pct": {
            "min": float(df['Ganho_percentual(%)'].min()),
            "mean": float(df['Ganho_percentual(%)'].mean()),
            "max": float(df['Ganho_percentual(%)'].max())
        },
        "n": int(len(df))
    }
def carregar_escalas_dinamicas():
    """Tenta carregar escalas de 30h e 35h de CSVs no diretório do app.
       Retorna um dicionário {'30h': {...}, '35h': {...}} quando possível.
    """
    import os
    # Candidatos 30h
    candidates_30 = [
        'ganhos_enquadramento_30h_COMPLETA2_enriquecido.csv',
        'ganhos_enquadramento_30h_COMPLETA2_ordenado.csv',
        'ganhos_enquadramento_30h_enriquecido.csv'
    ]
    # Candidatos 35h (se existir)
    candidates_35 = [
        'ganhos_enquadramento_35h_enriquecido.csv',
        'ganhos_enquadramento_35h_ordenado.csv'
    ]
    esc = {}
    for c in candidates_30:
        if os.path.exists(c):
            s = _calc_stats_from_csv(c)
            if s:
                esc['30h'] = s
                break
    for c in candidates_35:
        if os.path.exists(c):
            s = _calc_stats_from_csv(c)
            if s:
                esc['35h'] = s
                break
    return esc
# Tentar carregar escalas dinâmicas no início do app
try:
    ESCALAS_DINAMICAS = carregar_escalas_dinamicas()
except Exception:
    ESCALAS_DINAMICAS = {}
def desenhar_regua_ganho_dinamica(titulo, valor, unidade='R$', carga='30h'):
    """Desenha régua usando a escala dinâmica da carga (30h ou 35h).
       Se não houver escala dinâmica, cai para ESCALA_30H fixa.
    """
    import matplotlib.pyplot as plt
    s = None
    if isinstance(ESCALAS_DINAMICAS, dict) and carga in ESCALAS_DINAMICAS:
        s = ESCALAS_DINAMICAS[carga]
    # fallback para dados fixos 30h, se o dinâmico não existir
    if not s and 'ESCALA_30H' in globals():
        s = {"ganho_abs": ESCALA_30H["ganho_abs"], "ganho_pct": ESCALA_30H["ganho_pct"]}
    if not s:
        return None
    # Seleciona o conjunto pela unidade
    if unidade == 'R$':
        minimo, medio, maximo = s["ganho_abs"]["min"], s["ganho_abs"]["mean"], s["ganho_abs"]["max"]
    else:
        minimo, medio, maximo = s["ganho_pct"]["min"], s["ganho_pct"]["mean"], s["ganho_pct"]["max"]
    # Normalizar posição
    def _clamp(v, lo, hi):
        return max(lo, min(hi, v))
    def _pos(v):
        if maximo <= minimo:
            return 50.0
        return _clamp((v - minimo) * 100.0 / (maximo - minimo), 0.0, 100.0)
    pos = _pos(valor); pos_medio = _pos(medio)
    fig, ax = plt.subplots(figsize=(7.0, 1.2))
    ax.set_xlim(0, 100); ax.set_ylim(0, 1)
    ax.get_yaxis().set_visible(False)
    ax.hlines(0.5, 0, 100, linewidth=6)
    for p, label_val in [(0, minimo), (pos_medio, medio), (100, maximo)]:
        ax.vlines(p, 0.35, 0.65, linewidth=2)
        if unidade == "R$":
            txt = f"{unidade} {label_val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        else:
            txt = f"{label_val:.2f}%"
        ax.text(p, 0.8, txt, ha="center", va="bottom", fontsize=9)
    marker = "▲"
    if unidade == "R$":
        valor_fmt = f"{unidade} {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    else:
        valor_fmt = f"{valor:.2f}%"
    ax.text(pos, 0.2, f"{marker} {valor_fmt}", ha="center", va="top", fontsize=10)
    ax.set_title(titulo, fontsize=11)
    try:
        import matplotlib.pyplot as plt
        plt.show()
    except Exception:
        pass
    return fig
# === Escala com seta (dinâmica) ===
try:
    if 'ganho_abs' in globals() and 'ganho_pct' in globals():
        carga_atual = '30h'
        if 'carga_horaria' in globals():
            carga_atual = globals()['carga_horaria']
        # Régua de ganho absoluto
        fig_abs_a = desenhar_regua_ganho_dinamica_arrow(
            f"Escala de Ganho Absoluto ({carga_atual}) – com seta",
            valor=ganho_abs, unidade="R$", carga=carga_atual
        )
        if fig_abs_a:
            with st.expander("Gráfico", expanded=False):
                st.pyplot(fig_abs_a)
        # Régua de ganho percentual
        fig_pct_a = desenhar_regua_ganho_dinamica_arrow(
            f"Escala de Ganho Percentual ({carga_atual}) – com seta",
            valor=ganho_pct, unidade="%", carga=carga_atual
        )
        if fig_pct_a:
            with st.expander("Gráfico", expanded=False):
                st.pyplot(fig_pct_a)
except Exception as e:
    pass
# ===
# === Exibição direta da régua com seta (corrigido) ===
if 'ganho_abs' in globals() and 'ganho_pct' in globals():
    try:
        carga_atual = globals().get('carga_horaria', "30h")
        # Régua de ganho absoluto
        fig_abs_a = desenhar_regua_ganho_dinamica_arrow(
            f"Escala de Ganho Absoluto ({carga_atual}) – com seta",
            valor=ganho_abs, unidade="R$", carga=carga_atual
        )
        if fig_abs_a:
            with st.expander("Gráfico", expanded=False):
                st.pyplot(fig_abs_a)
        # Régua de ganho percentual
        fig_pct_a = desenhar_regua_ganho_dinamica_arrow(
            f"Escala de Ganho Percentual ({carga_atual}) – com seta",
            valor=ganho_pct, unidade="%", carga=carga_atual
        )
        if fig_pct_a:
            with st.expander("Gráfico", expanded=False):
                st.pyplot(fig_pct_a)
    except Exception as _e:
        try:
            st.warning(f"⚠️ Erro ao gerar régua: {_e}")
        except Exception:
            pass
# ===