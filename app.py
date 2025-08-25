import streamlit as st
import sqlite3
import pandas as pd
import io

st.markdown("""
<style>
/* Fundo da barra lateral */
section[data-testid="stSidebar"]{
  background: #1e293b;            /* azul-acinzentado escuro */
  padding: 20px 14px 28px;
  border-right: 1px solid #0f172a;
  font-family: 'Segoe UI', system-ui, -apple-system, Roboto, Arial, sans-serif;
}
.st-by {
 background-color: transparent !important;
    border-color: transparent !important;
    fill: transparent !important;
    color: transparent !important;
  }
  .st-emotion-cache-479nsk {
    font-family: "Source Sans", sans-serif;
    font-size: 1rem;
    color: rgb(255, 255, 255)!important;
}
//SEM BOLINHA 
.st-b9 {
    width: 0rem;
}
.st-by {
    background-color: rgba(0, 0, 0, 0.08)!important;
    border-color: transparent !important;
}
/* Título “Menu” */
.sb-title{
  color:#facc15;                   /* amarelo */
  font-weight:700;
  font-size:18px;
  margin: 4px 0 14px 4px;
}

/* Esconde o título “Navegação” padrão */
section[data-testid="stSidebar"] [data-testid="stRadio"] > label{
  display:none;
}
</style>
""", unsafe_allow_html=True)



from datetime import datetime
from PIL import Image as PILImage

# ReportLab
from reportlab.lib.pagesizes import A4
from reportlab.platypus import (BaseDocTemplate, Frame, PageTemplate,Table, TableStyle, Paragraph, Spacer, Image
)
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm

# ---------------- FUNÇÃO DE CONEXÃO ----------------
def get_connection():
    conn = sqlite3.connect("sistema.db", check_same_thread=False)
    return conn

# ---------------- MENU LATERAL FIXO ----------------
# ================================
# Menu lateral (estado + ícones)
# ================================
if "pagina" not in st.session_state:
    st.session_state["pagina"] = "Pedidos"

with st.sidebar:
    st.markdown('<div class="sb-title">📌 Menu</div>', unsafe_allow_html=True)

    opcoes = ["🧾 Pedidos", "👥 Clientes", "📦 Produtos", "📊 Relatórios", "⚙️ Configurações"]
    mapa_limpo = {o.split(" ",1)[1]: o for o in opcoes}          # {"Pedidos":"🧾 Pedidos", ...}
    idx_atual = list(mapa_limpo.keys()).index(st.session_state["pagina"]) \
                if st.session_state["pagina"] in mapa_limpo else 0

    escolha = st.radio(
        "Navegação",
        opcoes,
        index=idx_atual,
        key="nav_radio",
        label_visibility="collapsed"
    )

    # Atualiza a página atual (remove o emoji e guarda só o nome)
    st.session_state["pagina"] = escolha.split(" ", 1)[1]


# ===================================================
# -------------------- PEDIDOS ----------------------
# ===================================================
if st.session_state["pagina"] == "Pedidos":
    st.title("🧾 Gestão de Pedidos")

    conn = get_connection()
    df = pd.read_sql("SELECT * FROM pedidos", conn)

    # ---- Resumo ----
    if not df.empty:
        df_resumo = df.groupby(["numero_pedido", "cliente_nome", "data_pedido", "status"]).agg({
            "valor_total": "sum",
            "id": "count"
        }).reset_index().rename(columns={"id": "qtd_itens"})

        st.subheader("📦 Resumo dos Pedidos")
        st.dataframe(df_resumo)

        pedido_escolhido = st.selectbox("🔍 Ver detalhes do pedido", df_resumo["numero_pedido"].unique())
        df_itens = df[df["numero_pedido"] == pedido_escolhido]

        st.write(f"📑 Itens do Pedido {pedido_escolhido}")
        st.dataframe(df_itens[["produto_nome", "qtd", "valor_unit", "valor_total", "obs"]])
    else:
        st.info("Nenhum pedido cadastrado ainda.")

    st.markdown("---")

    # ---- Adicionar pedido ----
    st.subheader("➕ Adicionar Pedido")
    clientes = pd.read_sql("SELECT id, nome FROM clientes", conn)
    produtos = pd.read_sql("SELECT id, nome, venda_unit FROM produtos", conn)

    with st.form("novo_pedido"):
        data_pedido = st.date_input("Data do Pedido")

        cliente_id = st.selectbox("Cliente", clientes["id"].tolist() if not clientes.empty else [],
                                  format_func=lambda x: clientes.loc[clientes["id"] == x, "nome"].values[0] if not clientes.empty else "Nenhum cliente")

        produto_id = st.selectbox("Produto", produtos["id"].tolist() if not produtos.empty else [],
                                  format_func=lambda x: produtos.loc[produtos["id"] == x, "nome"].values[0] if not produtos.empty else "Nenhum produto")

        qtd = st.number_input("Quantidade", min_value=1, value=1)

        valor_unit = float(produtos.loc[produtos["id"] == produto_id, "venda_unit"].values[0]) if not produtos.empty else 0
        valor_total = qtd * valor_unit
        st.write(f"💲 Valor Unitário: R$ {valor_unit:.2f}")
        st.write(f"📊 Valor Total: R$ {valor_total:.2f}")

        frete = st.number_input("Frete", min_value=0.0, format="%.2f")
        status = st.selectbox("Status", ["Pedido", "Produção", "Entregue"])
        obs = st.text_area("Observações")

        submitted = st.form_submit_button("Salvar")
        if submitted:
            try:
                cliente_nome = clientes.loc[clientes["id"] == cliente_id, "nome"].values[0]

                # Verifica pedido existente
                existente = pd.read_sql(
                    "SELECT numero_pedido FROM pedidos WHERE cliente_nome=? AND data_pedido=? ORDER BY numero_pedido DESC LIMIT 1",
                    conn,
                    params=(cliente_nome, str(data_pedido))
                )

                if not existente.empty:
                    novo_pedido = int(existente.iloc[0]["numero_pedido"])
                else:
                    ultimo_pedido = pd.read_sql("SELECT MAX(numero_pedido) as max_pedido FROM pedidos", conn).iloc[0]["max_pedido"]
                    novo_pedido = int(ultimo_pedido) + 1 if pd.notna(ultimo_pedido) else 1

                ultimo_item = pd.read_sql("SELECT COUNT(*) as qtd FROM pedidos WHERE numero_pedido=?", conn, params=(novo_pedido,)).iloc[0]["qtd"]
                item_codigo = ultimo_item + 1

                conn.execute("""
                    INSERT INTO pedidos (numero_pedido, item_codigo, data_pedido, cliente_nome, produto_nome, qtd, valor_unit, valor_total, frete, status, obs)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    novo_pedido,
                    f"{item_codigo}",
                    str(data_pedido),
                    cliente_nome,
                    produtos.loc[produtos["id"] == produto_id, "nome"].values[0],
                    qtd,
                    valor_unit,
                    valor_total,
                    frete,
                    status,
                    obs
                ))
                conn.commit()
                st.success(f"✅ Item adicionado ao Pedido #{novo_pedido} com sucesso!")
            except Exception as e:
                st.error(f"Erro ao adicionar pedido: {e}")

    st.markdown("---")

    # ---- Editar / Excluir (individual) ----
    st.subheader("✏️ Editar ou Excluir Pedido (individual)")
    pedidos_list = pd.read_sql("SELECT id, numero_pedido, cliente_nome, data_pedido FROM pedidos", conn)
    if not pedidos_list.empty:
        pedido_id = st.selectbox(
            "Selecione o pedido para editar/excluir",
            pedidos_list["id"].tolist(),
            format_func=lambda x: f"Pedido #{pedidos_list.loc[pedidos_list['id'] == x, 'numero_pedido'].values[0]} - {pedidos_list.loc[pedidos_list['id'] == x, 'cliente_nome'].values[0]} - {pedidos_list.loc[pedidos_list['id'] == x, 'data_pedido'].values[0]}"
        )

        pedido_data = pd.read_sql(f"SELECT * FROM pedidos WHERE id = {pedido_id}", conn).iloc[0]

        with st.form("editar_pedido"):
            cliente_edit = st.text_input("Cliente", pedido_data["cliente_nome"])
            produto_edit = st.text_input("Produto", pedido_data["produto_nome"])
            qtd_edit = st.number_input("Quantidade", min_value=1, value=int(pedido_data["qtd"]))
            valor_unit_edit = st.number_input("Valor Unitário", min_value=0.0, format="%.2f", value=float(pedido_data["valor_unit"]))
            valor_total_edit = qtd_edit * valor_unit_edit
            frete_edit = st.number_input("Frete", min_value=0.0, format="%.2f", value=float(pedido_data["frete"]) if pedido_data["frete"] else 0.0)
            status_edit = st.selectbox("Status", ["Pedido", "Produção", "Entregue"], index=["Pedido", "Produção", "Entregue"].index(pedido_data["status"]))
            obs_edit = st.text_area("Observações", pedido_data["obs"])

            col1, col2 = st.columns(2)
            salvar = col1.form_submit_button("💾 Salvar Alterações")
            excluir = col2.form_submit_button("🗑️ Excluir Pedido")

            if salvar:
                try:
                    conn.execute("""
                        UPDATE pedidos 
                        SET cliente_nome=?, produto_nome=?, qtd=?, valor_unit=?, valor_total=?, frete=?, status=?, obs=?
                        WHERE id=?
                    """, (
                        cliente_edit, produto_edit, qtd_edit, valor_unit_edit,
                        valor_total_edit, frete_edit, status_edit, obs_edit, pedido_id
                    ))
                    conn.commit()
                    st.success("✅ Pedido atualizado com sucesso!")
                except Exception as e:
                    st.error(f"Erro ao atualizar pedido: {e}")

            if excluir:
                try:
                    conn.execute("DELETE FROM pedidos WHERE id=?", (pedido_id,))
                    conn.commit()
                    st.success("🗑️ Pedido excluído com sucesso!")
                except Exception as e:
                    st.error(f"Erro ao excluir pedido: {e}")

    st.markdown("---")

    # ---- Excluir em lote ----
    st.subheader("🗑️ Excluir Vários Pedidos")
    if not df.empty:
        pedidos_unicos = df.groupby(["numero_pedido", "cliente_nome", "data_pedido"]).size().reset_index()

        multi_select = st.multiselect(
            "Selecione os pedidos para excluir",
            pedidos_unicos["numero_pedido"].tolist(),
            format_func=lambda x: f"Pedido #{pedidos_unicos.loc[pedidos_unicos['numero_pedido'] == x, 'numero_pedido'].values[0]} - {pedidos_unicos.loc[pedidos_unicos['numero_pedido'] == x, 'cliente_nome'].values[0]} - {pedidos_unicos.loc[pedidos_unicos['numero_pedido'] == x, 'data_pedido'].values[0]}"
        )

        if st.button("Excluir Selecionados"):
            if multi_select:
                try:
                    conn.executemany("DELETE FROM pedidos WHERE numero_pedido=?", [(num,) for num in multi_select])
                    conn.commit()
                    st.success(f"🗑️ {len(multi_select)} pedido(s) excluído(s) com sucesso!")
                except Exception as e:
                    st.error(f"Erro ao excluir: {e}")
            else:
                st.warning("⚠️ Nenhum pedido selecionado.")

# ===================================================
# -------------------- CLIENTES ---------------------
# ===================================================
elif st.session_state["pagina"] == "Clientes":
    st.title("👤 Gestão de Clientes")

    conn = get_connection()
    df = pd.read_sql("SELECT * FROM clientes", conn)

    st.subheader("📑 Lista de Clientes")
    st.dataframe(df)

    st.subheader("➕ Adicionar Cliente")
    with st.form("novo_cliente"):
        data = st.date_input("Data de cadastro")
        nome = st.text_input("Nome *")
        cnpj = st.text_input("CNPJ")
        telefone = st.text_input("Telefone")
        email = st.text_input("Email")
        endereco = st.text_input("Endereço")

        submitted = st.form_submit_button("Salvar")
        if submitted:
            try:
                conn.execute("""
                    INSERT INTO clientes (data_cadastro, nome, cnpj, telefone, email, endereco)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (str(data), nome, cnpj, telefone, email, endereco))
                conn.commit()
                st.success("✅ Cliente adicionado com sucesso!")
            except Exception as e:
                st.error(f"Erro ao adicionar cliente: {e}")

    st.subheader("✏️ Editar ou Excluir Cliente")
    clientes_list = pd.read_sql("SELECT id, nome FROM clientes", conn)
    if not clientes_list.empty:
        cliente_id = st.selectbox("Selecione o cliente", clientes_list["id"].tolist(),
                                  format_func=lambda x: clientes_list.loc[clientes_list["id"] == x, "nome"].values[0])
        cliente_data = pd.read_sql(f"SELECT * FROM clientes WHERE id = {cliente_id}", conn).iloc[0]

        with st.form("editar_cliente"):
            nome_edit = st.text_input("Nome", cliente_data["nome"])
            cnpj_edit = st.text_input("CNPJ", cliente_data["cnpj"])
            telefone_edit = st.text_input("Telefone", cliente_data["telefone"])
            email_edit = st.text_input("Email", cliente_data["email"])
            endereco_edit = st.text_input("Endereço", cliente_data["endereco"])

            col1, col2 = st.columns(2)
            salvar = col1.form_submit_button("💾 Salvar Alterações")
            excluir = col2.form_submit_button("🗑️ Excluir Cliente")

            if salvar:
                try:
                    conn.execute("""
                        UPDATE clientes SET nome=?, cnpj=?, telefone=?, email=?, endereco=? WHERE id=?
                    """, (nome_edit, cnpj_edit, telefone_edit, email_edit, endereco_edit, cliente_id))
                    conn.commit()
                    st.success("✅ Cliente atualizado com sucesso!")
                except Exception as e:
                    st.error(f"Erro ao atualizar cliente: {e}")

            if excluir:
                try:
                    conn.execute("DELETE FROM clientes WHERE id=?", (cliente_id,))
                    conn.commit()
                    st.success("🗑️ Cliente excluído com sucesso!")
                except Exception as e:
                    st.error(f"Erro ao excluir cliente: {e}")
    else:
        st.info("Nenhum cliente cadastrado ainda.")

# ===================================================
# -------------------- PRODUTOS ---------------------
# ===================================================
elif st.session_state["pagina"] == "Produtos":
    st.title("📦 Gestão de Produtos")

    conn = get_connection()
    df = pd.read_sql("SELECT * FROM produtos", conn)

    st.subheader("📑 Lista de Produtos")
    st.dataframe(df)

    st.subheader("➕ Adicionar Produto")
    with st.form("novo_produto"):
        data = st.date_input("Data de cadastro")
        nome = st.text_input("Nome do Produto *")
        marca = st.text_input("Marca")
        fornecedor = st.text_input("Fornecedor")
        custo = st.number_input("Custo Unitário", min_value=0.0, format="%.2f")
        venda = st.number_input("Venda Unitária", min_value=0.0, format="%.2f")

        lucro = venda - custo
        margem = (lucro / venda) if venda > 0 else 0
        st.write(f"💰 Lucro Bruto: R$ {lucro:.2f} | 📊 Margem: {margem*100:.2f}%")

        submitted = st.form_submit_button("Salvar")
        if submitted:
            try:
                conn.execute("""
                    INSERT INTO produtos (data_cadastro, nome, marca, fornecedor, custo_unit, venda_unit, lucro_bruto, margem)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (str(data), nome, marca, fornecedor, custo, venda, lucro, margem))
                conn.commit()
                st.success("✅ Produto adicionado com sucesso!")
            except Exception as e:
                st.error(f"Erro ao adicionar produto: {e}")

    st.subheader("✏️ Editar ou Excluir Produto")
    produtos_list = pd.read_sql("SELECT id, nome FROM produtos", conn)
    if not produtos_list.empty:
        produto_id = st.selectbox("Selecione o produto", produtos_list["id"].tolist(),
                                  format_func=lambda x: produtos_list.loc[produtos_list["id"] == x, "nome"].values[0])
        produto_data = pd.read_sql(f"SELECT * FROM produtos WHERE id = {produto_id}", conn).iloc[0]

        with st.form("editar_produto"):
            nome_edit = st.text_input("Nome", produto_data["nome"])
            marca_edit = st.text_input("Marca", produto_data["marca"])
            fornecedor_edit = st.text_input("Fornecedor", produto_data["fornecedor"])

            custo_edit = st.number_input("Custo Unitário", min_value=0.0, format="%.2f", value=float(produto_data["custo_unit"]))
            venda_edit = st.number_input("Venda Unitária", min_value=0.0, format="%.2f", value=float(produto_data["venda_unit"]))

            lucro_edit = venda_edit - custo_edit
            margem_edit = (lucro_edit / venda_edit) if venda_edit > 0 else 0
            st.write(f"💰 Lucro Bruto: R$ {lucro_edit:.2f} | 📊 Margem: {margem_edit*100:.2f}%")

            col1, col2 = st.columns(2)
            salvar = col1.form_submit_button("💾 Salvar Alterações")
            excluir = col2.form_submit_button("🗑️ Excluir Produto")

            if salvar:
                try:
                    conn.execute("""
                        UPDATE produtos SET nome=?, marca=?, fornecedor=?, custo_unit=?, venda_unit=?, lucro_bruto=?, margem=?
                        WHERE id=?
                    """, (nome_edit, marca_edit, fornecedor_edit, custo_edit, venda_edit, lucro_edit, margem_edit, produto_id))
                    conn.commit()
                    st.success("✅ Produto atualizado com sucesso!")
                except Exception as e:
                    st.error(f"Erro ao atualizar produto: {e}")

            if excluir:
                try:
                    conn.execute("DELETE FROM produtos WHERE id=?", (produto_id,))
                    conn.commit()
                    st.success("🗑️ Produto excluído com sucesso!")
                except Exception as e:
                    st.error(f"Erro ao excluir produto: {e}")
    else:
        st.info("Nenhum produto cadastrado ainda.")
# ===================================================
# ------------------- RELATÓRIOS --------------------
# ===================================================
elif st.session_state["pagina"] == "Relatórios":
    st.title("📊 Relatórios de Pedidos")

    conn = get_connection()
    clientes = pd.read_sql("SELECT DISTINCT cliente_nome FROM pedidos", conn)

    if not clientes.empty:
        cliente = st.selectbox("Selecione o Cliente", clientes["cliente_nome"].tolist())
        data_ini = st.date_input("Data inicial")
        data_fim = st.date_input("Data final")

        if "relatorio_df" not in st.session_state:
            st.session_state["relatorio_df"] = pd.DataFrame()

        if st.button("🔍 Buscar Pedidos"):
            df = pd.read_sql("""
                SELECT numero_pedido, data_pedido, produto_nome, qtd, valor_unit, valor_total, frete, status 
                FROM pedidos 
                WHERE cliente_nome=? AND date(data_pedido) BETWEEN ? AND ?
                ORDER BY data_pedido ASC
            """, conn, params=(cliente, str(data_ini), str(data_fim)))

            if not df.empty:
                total_periodo = df["valor_total"].sum() + df["frete"].sum()
                st.session_state["relatorio_df"] = df
                st.session_state["relatorio_cliente"] = cliente
                st.session_state["relatorio_total"] = total_periodo
                st.session_state["data_ini"] = data_ini
                st.session_state["data_fim"] = data_fim
            else:
                st.warning("Nenhum pedido encontrado nesse período.")
                st.session_state["relatorio_df"] = pd.DataFrame()

        if not st.session_state["relatorio_df"].empty:
            df = st.session_state["relatorio_df"]
            cliente = st.session_state["relatorio_cliente"]
            total_periodo = st.session_state["relatorio_total"]
            data_ini = st.session_state["data_ini"]
            data_fim = st.session_state["data_fim"]

            st.subheader("📑 Pedidos encontrados")
            st.dataframe(df)
            st.success(f"💰 Total no período: R$ {total_periodo:.2f}")

            if st.button("📄 Gerar PDF"):

                if not st.session_state.get("logo_empresa"):
                    st.warning("⚠️ Nenhuma logo definida. O PDF será gerado apenas com os dados da empresa.")

                nome_arquivo = f"Relatorio_{cliente}_{data_ini}_a_{data_fim}.pdf"

                # Função rodapé
                def rodape(canvas, doc):
                    canvas.saveState()
                    text = datetime.now().strftime("Gerado em %d/%m/%Y às %H:%M")
                    page_num = f"Página {doc.page}"
                    canvas.setFont("Helvetica", 8)
                    canvas.drawString(2*cm, 1.5*cm, text)
                    canvas.drawRightString(A4[0]-2*cm, 1.5*cm, page_num)
                    canvas.restoreState()

                buffer = io.BytesIO()
                doc = BaseDocTemplate(buffer, pagesize=A4)
                frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height-2*cm, id='normal')
                template = PageTemplate(id='test', frames=frame, onPage=rodape)
                doc.addPageTemplates([template])

                elements = []
                styles = getSampleStyleSheet()

                # ------------------ CABEÇALHO ------------------
                empresa = st.session_state.get("empresa", {})
                titulo = st.session_state.get("titulo_relatorio", "RELATÓRIO DE PEDIDOS")

                elements.append(Paragraph(f"<para align='center'><b>{titulo}</b></para>", styles["Title"]))
                elements.append(Spacer(1, 20))

                if st.session_state.get("logo_empresa"):
                    logo_bytes = io.BytesIO(st.session_state["logo_empresa"])
                    logo_flowable = Image(logo_bytes, width=4*cm, height=4*cm)
                else:
                    logo_flowable = Spacer(1, 1)

                dados_empresa = [
                    [Paragraph(f"<b>{empresa.get('nome_fantasia', '')}</b>", styles["Normal"])],
                    [Paragraph(empresa.get("razao_social", ""), styles["Normal"])],
                    [Paragraph(f"CNPJ: {empresa.get('cnpj','')}", styles["Normal"])],
                    [Paragraph(f"Tel: {empresa.get('telefone','')}", styles["Normal"])],
                    [Paragraph(empresa.get("email",""), styles["Normal"])],
                    [Paragraph(empresa.get("endereco",""), styles["Normal"])]
                ]

                header_data = [[logo_flowable, dados_empresa]]
                header = Table(header_data, colWidths=[5*cm, 11*cm])
                header.setStyle(TableStyle([
                    ("VALIGN", (0,0), (-1,-1), "TOP"),
                    ("ALIGN", (1,0), (1,0), "RIGHT"),
                ]))
                elements.append(header)
                elements.append(Spacer(1, 30))

                # ------------------ CLIENTE ------------------
                elements.append(Paragraph("<b>Dados do Cliente:</b>", styles["Heading3"]))
                elements.append(Paragraph(f"Nome: {cliente}", styles["Normal"]))
                elements.append(Paragraph(f"Data do Relatório: {datetime.now().strftime('%d/%m/%Y')}", styles["Normal"]))
                elements.append(Spacer(1, 20))

                # ------------------ TABELA DE PEDIDOS ------------------
                dados = [["Data", "Produto", "Qtd", "Unitário", "Total"]]
                for _, row in df.iterrows():
                    dados.append([
                        row["data_pedido"],
                        row["produto_nome"],
                        row["qtd"],
                        f"R$ {row['valor_unit']:.2f}",
                        f"R$ {row['valor_total']:.2f}"
                    ])
                dados.append(["", "", "", "TOTAL", f"R$ {total_periodo:.2f}"])

                tabela = Table(dados, colWidths=[3*cm, 7*cm, 2*cm, 3*cm, 3*cm])
                tabela.setStyle(TableStyle([
                    ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#dbeafe")),
                    ("GRID", (0,0), (-1,-1), 0.5, colors.grey),
                    ("FONTNAME", (0,-1), (-1,-1), "Helvetica-Bold"),
                ]))
                elements.append(tabela)

                # ------------------ ASSINATURA ------------------
                elements.append(Spacer(1, 50))
                elements.append(Paragraph("_______________________________________", styles["Normal"]))
                elements.append(Paragraph("Assinatura do Cliente", styles["Normal"]))

                # Gera PDF
                doc.build(elements)
                buffer.seek(0)

                st.success(f"✅ PDF gerado: {nome_arquivo}")
                st.download_button("⬇️ Baixar PDF", buffer, file_name=nome_arquivo)

    else:
        st.info("Nenhum cliente encontrado.")

# ===================================================
# ---------------- CONFIGURAÇÕES --------------------
# ===================================================
elif st.session_state["pagina"] == "Configurações":
    st.title("⚙️ Configurações do Sistema")

    if "empresa" not in st.session_state:
        st.session_state["empresa"] = {
            "nome_fantasia": "",
            "razao_social": "",
            "cnpj": "",
            "telefone": "",
            "email": "",
            "endereco": ""
        }

    if "logo_empresa" not in st.session_state:
        st.session_state["logo_empresa"] = None

    if "titulo_relatorio" not in st.session_state:
        st.session_state["titulo_relatorio"] = "RELATÓRIO DE PEDIDOS"

    st.subheader("🏢 Dados da Empresa")
    with st.form("form_empresa"):
        nome_fantasia = st.text_input("Nome Fantasia", st.session_state["empresa"]["nome_fantasia"])
        razao_social = st.text_input("Razão Social", st.session_state["empresa"]["razao_social"])
        cnpj = st.text_input("CNPJ", st.session_state["empresa"]["cnpj"])
        telefone = st.text_input("Telefone", st.session_state["empresa"]["telefone"])
        email = st.text_input("E-mail", st.session_state["empresa"]["email"])
        endereco = st.text_area("Endereço", st.session_state["empresa"]["endereco"])
        titulo_relatorio = st.text_input("Título do Relatório", st.session_state["titulo_relatorio"])

        salvar = st.form_submit_button("💾 Salvar")
        if salvar:
            st.session_state["empresa"] = {
                "nome_fantasia": nome_fantasia,
                "razao_social": razao_social,
                "cnpj": cnpj,
                "telefone": telefone,
                "email": email,
                "endereco": endereco
            }
            st.session_state["titulo_relatorio"] = titulo_relatorio
            st.success("✅ Configurações salvas com sucesso!")

    st.subheader("🖼️ Logo da Empresa")
    logo = st.file_uploader("Envie sua logo (PNG ou JPG)", type=["png", "jpg", "jpeg"])
    if logo:
        try:
            pil_img = PILImage.open(logo)
            img_bytes = io.BytesIO()
            pil_img.save(img_bytes, format="PNG")
            st.session_state["logo_empresa"] = img_bytes.getvalue()
            st.image(st.session_state["logo_empresa"], caption="Logo atual", width=200)
        except Exception as e:
            st.error(f"❌ Arquivo inválido: {e}")
    elif st.session_state["logo_empresa"]:
        st.image(st.session_state["logo_empresa"], caption="Logo atual", width=200)