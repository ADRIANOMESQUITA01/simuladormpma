
import json
import streamlit as st

st.set_page_config(page_title="Simulador MPMA – v3_p2 (corrigido)", layout="wide")
st.title("Simulador MPMA – v3_p2 (corrigido) – fallback de carga, KPIs, Trilhas e Mini-Conclusão")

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
    valor_ref = venc_atual * 1.061  # 6,1%
    possibilidades = buscar_enquadramentos(valor_ref, tabela_nova)

    aq_atual_pct = AQ_ATUAL.get(titulo_atual, 0.0)
    aq_novo_pct  = AQ_NOVO.get(titulo_novo, 0.0)
    ats_pct      = ats_percent(anos_servico)

    total_atual_com_61 = (venc_atual + (aq_atual_pct * venc_atual) + (ats_pct * venc_atual)) * 1.061

    # KPIs principais
    k1, k2, k3 = st.columns(3)
    k1.metric("VB Atual", fmt_moeda(venc_atual))
    k2.metric("Valor de Referência (VB×1,061)", fmt_moeda(valor_ref))
    k3.metric("Total Atual (c/ 6,1%)", fmt_moeda(total_atual_com_61))

    if carga_usada != carga:
        st.caption(f"Obs.: cálculos realizados com a tabela {carga_usada} por indisponibilidade de {carga} para este cargo no dicionário.")

    if not possibilidades:
        st.warning("Nenhuma posição encontrada igual ao valor de referência ou com o menor valor imediatamente superior.")
    else:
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
            g3.metric("Total atual (c/ 6,1%)", fmt_moeda(total_atual_com_61))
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
