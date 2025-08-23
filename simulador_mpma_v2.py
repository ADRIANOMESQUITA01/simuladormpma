
import json
import streamlit as st

JSON_PATH = r"dicionario.json"

@st.cache_data
def carregar_tabelas():
    with open(JSON_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

tabelas = carregar_tabelas()

AQ_ATUAL = tabelas["AQ_atual"]
AQ_NOVO = tabelas["AQ_novo"]

def ats_percent(anos):
    # 5% a cada 5 anos, teto 35%
    blocos = max(0, anos // 5)
    return min(blocos * 0.05, 0.35)

def buscar_enquadramentos(valor_ref, tabela_nova):
    """Regra:
    - retornar TODAS as posições (nível/padrão) com valor exatamente igual ao valor de referência.
    - se não houver iguais, retornar TODAS as posições cujo valor seja o MENOR valor imediatamente superior ao valor de referência.
    """
    iguais = []
    superiores = []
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

# ---------- UI ----------
st.set_page_config(page_title="Simulador MPMA v2 (KPIs)", layout="wide")
st.title("Simulador MPMA – v2 (KPIs)")

with st.expander("Parâmetros de entrada", expanded=True):
    col1, col2, col3 = st.columns(3)
    with col1:
        cargo = st.selectbox("Cargo", ["Analista Ministerial", "Técnico Ministerial", "Auxiliar Ministerial"])
    with col2:
        classe = st.selectbox("Classe (A/B/C)", ["A","B","C"])
    with col3:
        padrao = st.number_input("Padrão (1 a 15)", min_value=1, max_value=15, step=1, value=15)

    col4, col5, col6 = st.columns(3)
    with col4:
        carga = st.selectbox("Carga horária nova", ["30h","35h"])
    with col5:
        titulo = st.selectbox("Título (AQ)", ["Nenhum","Graduacao","Especializacao","Mestrado","Doutorado"])
    with col6:
        anos_servico = st.number_input("Anos de serviço (ATS)", min_value=0, max_value=50, value=10, step=1)

# Recupera vencimento base atual da combinação solicitada
venc_atual = None
if cargo in tabelas["atual"] and classe in tabelas["atual"][cargo] and str(padrao) in tabelas["atual"][cargo][classe]:
    venc_atual = tabelas["atual"][cargo][classe][str(padrao)]

# Carrega tabela nova correspondente
tem_tabela = (carga in tabelas["FGV"]) and (cargo in tabelas["FGV"][carga])
tabela_nova = tabelas["FGV"][carga][cargo] if tem_tabela else None

simular = st.button("Simular")

if not simular:
    st.info("Defina os parâmetros e clique em **Simular**.")
else:
    if venc_atual is None:
        st.error("Combinação de carreira atual não encontrada (verifique Classe e Padrão).")
        st.stop()
    if not tem_tabela:
        st.error("Não há tabela FGV para a combinação escolhida (ex.: Auxiliar não possui 35h).")
        st.stop()

    # ------------------ Cálculos principais ------------------
    valor_ref = venc_atual * 1.061  # regra do 6,1%
    possibilidades = buscar_enquadramentos(valor_ref, tabela_nova)

    aq_atual_pct = AQ_ATUAL.get(titulo, 0.0)
    aq_novo_pct  = AQ_NOVO.get(titulo, 0.0)
    ats_pct = ats_percent(anos_servico)

    total_atual_com_61 = (venc_atual + (aq_atual_pct * venc_atual) + (ats_pct * venc_atual)) * 1.061

    # Preparação da lista de resultados detalhados
    linhas = []
    for nivel, pad, vb_novo in possibilidades:
        total_novo = vb_novo * (1 + aq_novo_pct + ats_pct)
        aumento_total = ((total_novo - total_atual_com_61) / total_atual_com_61) * 100 if total_atual_com_61 else 0.0
        linhas.append({
            "Nível": nivel,
            "Padrão": pad,
            "Vencimento base atual": f"R$ {venc_atual:,.2f}",
            "Vencimento base novo": f"R$ {vb_novo:,.2f}",
            "AQ Novo": f"{aq_novo_pct*100:.0f}%",
            "ATS Novo": f"{ats_pct*100:.0f}%",
            "Total Novo": f"R$ {total_novo:,.2f}",
            "Total Atual (com 6,1% embutido)": f"R$ {total_atual_com_61:,.2f}",
            "% de aumento total": f"{aumento_total:.2f}%",
        })

    # ------------------ KPIs (cards) ------------------
    # Aqui usamos a primeira possibilidade como "referência" para os KPIs resumidos.
    vb_novo_ref = possibilidades[0][2] if possibilidades else 0.0
    total_novo_ref = vb_novo_ref * (1 + aq_novo_pct + ats_pct) if vb_novo_ref else 0.0
    aumento_ref = ((total_novo_ref - total_atual_com_61) / total_atual_com_61) * 100 if total_atual_com_61 else 0.0

    st.subheader("KPIs")
    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("Valor de Referência (VB×1,061)", f"R$ {valor_ref:,.2f}")
    k2.metric("Posições elegíveis", f"{len(possibilidades)}")
    k3.metric("VB novo (ref.)", f"R$ {vb_novo_ref:,.2f}")
    k4.metric("Total Atual (com 6,1%)", f"R$ {total_atual_com_61:,.2f}")
    k5.metric("Total Novo (ref.)", f"R$ {total_novo_ref:,.2f}")
    k6.metric("Aumento total (ref.)", f"{aumento_ref:.2f}%")

    # Linha de KPIs secundários (AQ/ATS)
    s1, s2 = st.columns(2)
    s1.metric("AQ novo aplicado", f"{aq_novo_pct*100:.0f}%")
    s2.metric("ATS aplicado", f"{ats_pct*100:.0f}%")

    # ------------------ Tabela de resultados ------------------
    st.subheader("Resultado do enquadramento")
    st.dataframe(linhas, use_container_width=True)

    # ------------------ Nota explicativa ------------------
    st.markdown(
        f"""
**Notas de cálculo**  
• **Valor de referência** = VB atual × 1,061 = **R$ {valor_ref:,.2f}**.  
• **Regra de enquadramento**: todas as posições com valor **igual** ao de referência; na ausência, todas as posições com o **menor valor imediatamente superior**.  
• **AQ atual aplicado** = **{int(aq_atual_pct*100)}%**; **AQ novo aplicado** = **{int(aq_novo_pct*100)}%**.  
• **ATS** (5% a cada 5 anos, teto 35%) para {anos_servico} anos = **{int(ats_pct*100)}%**.  
• **Total Atual (com 6,1% embutido)** = (VB atual + AQ_atual×VB atual + ATS×VB atual) × 1,061.  
• **Total Novo** = VB novo × (1 + AQ_novo + ATS).
"""
    )

    # ------------------ Trilhas possíveis (resumo) ------------------
    st.markdown("---")
    st.markdown("### Trilhas Possíveis de Progressão (resumo)")
    st.markdown(
        """
**Regras usadas no resumo**  
- **Interstício**: simulamos 2 anos e 3 anos.  
- **Horizontal**: sobe 1 letra (…H→I→J→K).  
- **Vertical**: quando o título é apresentado, vai para o **mesmo padrão** no **nível acima** (ex.: III/J → IV/J).  
- **Limites**: Níveis I→II→III→IV (máximo em IV/K).  
- **Observação**: as trilhas abaixo são cenários-resumo. O uso real de títulos (especialização/mestrado/doutorado/450h) define **quando** ocorrem as verticais.
"""
    )

    # Para cada possibilidade encontrada, mostramos um "resumo" de tempo até o topo considerando um caminho rápido.
    for (nivel, pad, vb_novo) in possibilidades:
        # Mapeia letra para índice para contar horizontais até K
        letras = ["A","B","C","D","E","F","G","H","I","J","K"]
        idx_pad = letras.index(pad)

        # Funções auxiliares de "estimativa mínima" de passos até IV/K:
        # Considera cenário otimista em títulos (quando ainda existem verticais possíveis).
        def passos_ate_topo(nivel_atual, pad_idx):
            # passos horizontais até K no nível atual:
            horizontais = max(0, len(letras)-1 - pad_idx)  # até K
            if nivel_atual == "IV":
                # só horizontais
                return horizontais, 0  # (horizontais, verticais)
            elif nivel_atual == "III":
                # 1 vertical (se houver título) + horizontais até K em IV
                return horizontais + 1 + 0, 1  # (aprox, 1 vertical)
            elif nivel_atual == "II":
                # 2 verticais + horizontais até K nos níveis acima
                # modelo simples: vertical no mesmo padrão, depois horizontais finais em IV
                return horizontais + 2 + 0, 2
            elif nivel_atual == "I":
                # 3 verticais (I→II→III→IV) + horizontais
                return horizontais + 3 + 0, 3
            else:
                return horizontais, 0

        min_passos, n_verticais = passos_ate_topo(nivel, idx_pad)

        st.markdown(f"**Hipótese**: {nivel}/{pad} (VB novo = R$ {vb_novo:,.2f})")
        c2, c3 = st.columns(2)
        with c2:
            anos_min_2 = min_passos * 2
            st.info(f"Interstício **2 anos** → tempo estimado mínimo: **{anos_min_2} anos** "
                    f"(pressupõe {n_verticais} verticais possíveis acionadas em ciclos úteis).")
        with c3:
            anos_min_3 = min_passos * 3
            st.info(f"Interstício **3 anos** → tempo estimado mínimo: **{anos_min_3} anos** "
                    f"(pressupõe {n_verticais} verticais possíveis acionadas em ciclos úteis).")

    # ------------------ Mini-conclusão ------------------
    st.markdown("---")
    st.markdown("### Mini-conclusão")
    if possibilidades:
        st.success(
            f"Foram encontradas **{len(possibilidades)}** hipóteses de enquadramento. "
            f"O **VB novo de referência** é **R$ {vb_novo_ref:,.2f}**; com AQ novo de **{aq_novo_pct*100:.0f}%** e ATS de **{ats_pct*100:.0f}%**, "
            f"o **Total Novo (ref.)** fica em **R$ {total_novo_ref:,.2f}**, frente ao **Total Atual** de **R$ {total_atual_com_61:,.2f}** "
            f"(com 6,1% embutido), resultando em **{aumento_ref:.2f}%** de aumento total."
        )
    else:
        st.warning("Nenhuma posição encontrada acima do valor de referência.")
