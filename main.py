import streamlit as st
import sqlite3
import pandas as pd
import base64
from datetime import datetime

# --- 1. CONFIGURATION ---
st.set_page_config(page_title="Sweet Afters KL", page_icon="🍰", layout="wide")

# --- 2. DATABASE ENGINE ---
def init_db():
    conn = sqlite3.connect('sweet_afters_kl_default.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS products 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, 
                  name TEXT, price REAL, stock INTEGER, 
                  description TEXT, rating REAL, img_data TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS orders 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT, 
                  customer TEXT, phone TEXT, items TEXT, 
                  total REAL, status TEXT, timestamp TEXT)''')
    conn.commit()
    return conn

def get_image_base64(uploaded_file):
    if uploaded_file is not None:
        bytes_data = uploaded_file.getvalue()
        return f"data:image/png;base64,{base64.b64encode(bytes_data).decode()}"
    return None

conn = init_db()

# --- 3. SESSION STATE ---
if 'cart' not in st.session_state:
    st.session_state.cart = {}

# --- 4. SIDEBAR ---
st.sidebar.title("Sweet Afters KL")
menu = st.sidebar.radio("Navigation", ["Shop Treats", "My Basket", "Staff Admin"])

# --- PAGE: SHOP ---
if menu == "Shop Treats":
    st.title("Sweet Afters KL")
    st.write("Freshly baked treats delivered to you.")
    
    products_df = pd.read_sql_query("SELECT * FROM products", conn)
    
    if products_df.empty:
        st.info("The bakery is currently empty.")
    else:
        cols = st.columns(3)
        for idx, row in products_df.iterrows():
            with cols[idx % 3]:
                # Standard Streamlit Header for the Item Name
                st.header(row['name'])
                
                if row['img_data']:
                    st.image(row['img_data'], use_container_width=True)
                
                st.subheader(f"RM {row['price']:.2f}")
                st.write(row['description'])
                
                if row['stock'] <= 0:
                    st.error("Sold Out")
                else:
                    st.write(f"Stock: {row['stock']} available")
                    if st.button(f"Add to Basket", key=f"shop_{row['id']}"):
                        st.session_state.cart[row['name']] = st.session_state.cart.get(row['name'], 0) + 1
                        st.toast(f"Added {row['name']}")

# --- PAGE: CART ---
elif menu == "My Basket":
    st.title("Your Basket")
    if not st.session_state.cart:
        st.info("Your basket is empty.")
    else:
        total = 0
        for item, qty in list(st.session_state.cart.items()):
            p_res = pd.read_sql_query(f"SELECT price FROM products WHERE name='{item}'", conn)
            if not p_res.empty:
                price = p_res.iloc[0]['price']
                total += (price * qty)
                st.write(f"{item} (x{qty}) — RM {price*qty:.2f}")
        
        st.write(f"### Total: RM {total:.2f}")
        
        with st.form("checkout"):
            name = st.text_input("Name")
            phone = st.text_input("WhatsApp Number")
            if st.form_submit_button("Place Order"):
                if name and phone:
                    cursor = conn.cursor()
                    for item, qty in st.session_state.cart.items():
                        cursor.execute("UPDATE products SET stock = stock - ? WHERE name = ?", (qty, item))
                    cursor.execute("INSERT INTO orders (customer, phone, items, total, status, timestamp) VALUES (?,?,?,?,?,?)",
                                 (name, phone, str(st.session_state.cart), total, "Pending", datetime.now().strftime("%Y-%m-%d %H:%M")))
                    conn.commit()
                    st.session_state.cart = {}
                    st.success("Order Placed!")
                    st.balloons()
                else:
                    st.error("Please fill in your details.")

# --- PAGE: STAFF ADMIN ---
elif menu == "Staff Admin":
    st.title("Kitchen Management")
    t1, t2, t3, t4 = st.tabs(["Orders", "Catalog", "Add Item", "Vault"])

    with t1:
        st.subheader("Recent Orders")
        orders = pd.read_sql_query("SELECT * FROM orders ORDER BY id DESC", conn)
        st.dataframe(orders, use_container_width=True)

    with t2:
        st.subheader("Manage Catalog")
        df_edit = pd.read_sql_query("SELECT id, name, price, stock, description FROM products", conn)
        
        to_del = st.multiselect("Select items to delete", df_edit['name'].tolist())
        if st.button("Delete Selected"):
            for n in to_del:
                conn.cursor().execute("DELETE FROM products WHERE name=?", (n,))
            conn.commit()
            st.rerun()
            
        st.divider()
        
        edited = st.data_editor(df_edit, use_container_width=True, hide_index=True, disabled=["id"])
        if st.button("Save Changes"):
            for _, r in edited.iterrows():
                conn.cursor().execute("UPDATE products SET name=?, price=?, stock=?, description=? WHERE id=?",
                                     (r['name'], r['price'], r['stock'], r['description'], r['id']))
            conn.commit()
            st.success("Updated!")
            st.rerun()

    with t3:
        st.subheader("Add New Item")
        with st.form("add_item", clear_on_submit=True):
            n = st.text_input("Item Name")
            p = st.number_input("Price (RM)", min_value=0.0)
            s = st.number_input("Stock", min_value=1)
            d = st.text_area("Description")
            img = st.file_uploader("Upload Image", type=['jpg','png','jpeg'])
            
            if st.form_submit_button("Add to Menu"):
                if n and p > 0 and d and img:
                    img_s = get_image_base64(img)
                    conn.cursor().execute("INSERT INTO products (name, price, stock, description, rating, img_data) VALUES (?,?,?,?,?,?)",
                                         (n, p, s, d, 5.0, img_s))
                    conn.commit()
                    st.success("Added!")
                    st.rerun()
                else:
                    st.error("Please fill in all fields.")

    with t4:
        st.subheader("Factory Reset")
        st.warning("This will wipe all data.")
        lock = st.checkbox("I am sure")
        reset_key = st.text_input("Type RESET")
        if st.button("Wipe Everything"):
            if lock and reset_key == "RESET":
                conn.cursor().execute("DELETE FROM products")
                conn.cursor().execute("DELETE FROM orders")
                conn.commit()
                st.rerun()
            else:
                st.error("Follow the steps to reset.")

conn.close()