
# Simulador de Enquadramento e Progressão - MPMA (completo e corrigido)

import streamlit as st
import json
import pandas as pd

# --- Configuração da página ---
st.set_page_config(page_title="Simulador de Enquadramento MPMA", layout="wide")

# --- Carregar dicionário de tabelas FGV corrigido ---
with open("dicionario_tabelas_fgv.json", "r", encoding="utf-8") as f:
    tabelas_fgv = json.load(f)
    
# --- corrigir listas → dicionário (A-K) ---
PADROES_FGV = list("ABCDEFGHIJK")          # ['A','B',...,'K']

for carga in tabelas_fgv:                  # "30h", "35h"
    for cargo in tabelas_fgv[carga]:       # Analista, Técnico, …
        for nivel, linha in tabelas_fgv[carga][cargo].items():
            if isinstance(linha, list):
                # transforma [v1,v2,...,v11] em {'A':v1, 'B':v2, …}
                tabelas_fgv[carga][cargo][nivel] = {
                    PADROES_FGV[i]: v for i, v in enumerate(linha)
                }


# --- Tabelas da carreira atual ---
tabela_atual = {
    "Analista Ministerial": {
        f"C{15-i}": v for i, v in enumerate([
            16706.30, 16063.75, 15445.91, 14851.84, 14280.62,
            13731.36, 13203.23, 12695.41, 12207.13, 11737.62,
            11286.18, 10852.09, 10434.70, 10033.37, 9647.47
        ])
    },
    "Técnico Ministerial": {
        f"C{15-i}": v for i, v in enumerate([
            9276.41, 8919.62, 8576.57, 8246.69, 7929.51,
            7624.54, 7331.28, 7049.31, 6778.18, 6517.48,
            6266.82, 6025.78, 5794.02, 5571.17, 5356.90
        ])
    },
    "Auxiliar Ministerial": {
        f"C{15-i}": v for i, v in enumerate([
            5590.93, 5375.90, 5169.13, 4970.32, 4779.15,
            4595.33, 4418.60, 4248.65, 4085.24, 3928.12,
            3777.03, 3631.76, 3492.07, 3357.77, 3228.62
        ])
    }
}

aq_percentuais = {
    "Graduação": 0.10,
    "Especialização": 0.15,
    "Mestrado": 0.20,
    "Doutorado": 0.25
}

# --- Função para buscar enquadramento ---
def buscar_enquadramento(valor_referencia, nova_tabela):
    correspondentes = []
    valores_possiveis = []

    for nivel, linha in nova_tabela.items():
        for padrao, valor in linha.items():
            if valor == valor_referencia:
                correspondentes.append((nivel, padrao, valor))
            else:
                valores_possiveis.append((nivel, padrao, valor))

    if correspondentes:
        return correspondentes

    # Nenhum valor idêntico encontrado, buscar menores imediatamente superiores
    superiores = sorted([item for item in valores_possiveis if item[2] > valor_referencia], key=lambda x: x[2])
    if superiores:
        menor_valor = superiores[0][2]
        return [item for item in superiores if item[2] == menor_valor]

    return []

# --- Interface Streamlit ---
st.title("Simulador de Enquadramento - Novo Plano de Cargos MPMA")

cargo = st.selectbox("Cargo", ["Analista Ministerial", "Técnico Ministerial", "Auxiliar Ministerial"])
classe_padrao = st.selectbox("Padrão Atual (Classe C)", sorted(tabela_atual[cargo].keys()))
titulacao = st.selectbox("Titulação", list(aq_percentuais.keys()))
idade = st.number_input("Idade atual", min_value=18, max_value=75, value=40)
tempo_servico = st.number_input("Tempo de serviço no cargo (anos)", min_value=0, max_value=40, value=10)
carga_horaria = st.selectbox("Carga Horária Atual", ["30h", "35h"])

if st.button("Simular Enquadramento"):
    valor_base_atual = tabela_atual[cargo][classe_padrao]
    aq = valor_base_atual * aq_percentuais[titulacao]
    ats = valor_base_atual * min((tempo_servico // 5) * 0.05, 0.35)
    total_atual = valor_base_atual + aq + ats
    valor_referencia = round(valor_base_atual * 1.061, 2)

    tabela_nova = tabelas_fgv[carga_horaria][cargo]
    possibilidades = buscar_enquadramento(valor_referencia, tabela_nova)

    resultados = []
    for nivel, padrao, novo_venc in possibilidades:
        novo_aq = novo_venc * aq_percentuais[titulacao]
        novo_ats = novo_venc * min((tempo_servico // 5) * 0.05, 0.35)
        novo_total = novo_venc + novo_aq + novo_ats
        aumento_absoluto = novo_total - total_atual
        aumento_percentual = (aumento_absoluto / total_atual) * 100

        resultados.append({
            "Nível": nivel,
            "Padrão": padrao,
            "Vencimento Base Novo (R$)": novo_venc,
            "AQ (R$)": round(novo_aq, 2),
            "ATS (R$)": round(novo_ats, 2),
            "Total Novo (R$)": round(novo_total, 2),
            "Total Atual (R$)": round(total_atual, 2),
            "Aumento (R$)": round(aumento_absoluto, 2),
            "Aumento (%)": round(aumento_percentual, 2)
        })

    df = pd.DataFrame(resultados)
    st.dataframe(df)

    csv = df.to_csv(index=False).encode('utf-8')
    st.download_button("Baixar Resultados (.csv)", csv, "simulacao_resultado.csv")
