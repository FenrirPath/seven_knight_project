import streamlit as st
import pandas as pd

# ตั้งค่าหน้าเว็บ
st.set_page_config(page_title="Gear Finder Pro", layout="wide")

st.title("🛡️ Best Fit For Who? Patch 11/28  Ref. Data form Acid Aqua")
st.write("ระบบสำหรับค้นหาตัวละครที่เหมาะกับอุปกรณ์")

# --- 1. โหลดข้อมูล ---
@st.cache_data
def load_data():
    try:
        df = pd.read_excel('data.xlsx', header=1)
        df.rename(columns={df.columns[0]: 'Name'}, inplace=True)
        df = df.fillna(0)
        df.columns = df.columns.str.strip()
        if 'Type' in df.columns:
            df['Type'] = df['Type'].astype(str).str.strip()
        return df
    except FileNotFoundError:
        return None

df = load_data()

if df is None:
    st.error("ไม่พบไฟล์ 'data.xlsx' กรุณาวางไฟล์ไว้ในโฟลเดอร์เดียวกับ app.py")
    st.stop()

# --- 2. Sidebar: ตัวเลือกหลัก ---
st.sidebar.header("🔍 เงื่อนไขหลัก")

all_types = df['Type'].unique().tolist() if 'Type' in df.columns else []
all_sets = df['เซ็ตหลัก'].unique().tolist() if 'เซ็ตหลัก' in df.columns else []

gear_type = st.sidebar.radio("เลือกประเภทอุปกรณ์", options=['Weapon', 'Armor'])
if gear_type == 'Weapon':
    char_type = st.sidebar.selectbox("เลือกสายตัวละคร (Type)", options=all_types)
item_set = st.sidebar.selectbox("เลือกเซ็ต (Set)", options=all_sets)

if gear_type == 'Armor':
    possible_main_stats = [
        'Dmg Reduce', 'Block Rate','Atk%', 'Def%', 'Hp%', 'Effect Res'
    ]
else:
    possible_main_stats = [
        'Weak Rate', 'Crit Rate', 'Crit Dmg', 'Atk%', 'Def%', 'Hp%', 
        'Effect Hit Rate'
    ]

main_stat = st.sidebar.selectbox("Main Stat", options=possible_main_stats)

st.sidebar.markdown("---")

# ... (ส่วนบนเหมือนเดิม) ...

# --- 3. Sidebar: Sub Stats แบบเลือกแล้วค่อยกำหนดน้ำหนัก (กันซ้ำ) ---
st.sidebar.header("กำหนด Sub Stats & จำนวนครั้งที่ตีลง")

# หาคอลัมน์ตัวเลข
numeric_cols = df.select_dtypes(include=['number']).columns.tolist()

# 1. ใช้ Multiselect เพื่อเลือก Stat (ระบบจะกันซ้ำให้อัตโนมัติ)
selected_stats_list = st.sidebar.multiselect(
    "เลือก Sub Stats (สูงสุด 4 ค่า)",
    options=sorted(numeric_cols),
    default=[],  # ค่าเริ่มต้น
    max_selections=4         # บังคับว่าเลือกได้ไม่เกิน 4 อัน
)

selected_sub_stats = [] # เตรียมเก็บค่าสำหรับนำไปคำนวณ

# 2. วนลูปสร้างช่องใส่น้ำหนักตามจำนวนที่เลือก
if selected_stats_list:
    st.sidebar.markdown("---")
    st.sidebar.caption("จำนวนครั้งที่ตีลง (0-5)")
    
    for stat in selected_stats_list:
        # แบ่งคอลัมน์: ซ้าย(ชื่อ Stat) ขวา(ช่องใส่เลข)
        col1, col2 = st.sidebar.columns([0.6, 0.4])
        
        with col1:
            # จัดกึ่งกลางแนวตั้งเพื่อให้ตรงกับช่องใส่เลข
            st.markdown(f"<div style='padding-top: 10px;'><b>{stat}</b></div>", unsafe_allow_html=True)
            
        with col2:
            weight = st.selectbox(
                "Weight",
                options=[0, 1, 2, 3, 4, 5], # ตัวเลือก 0 ถึง 5
                index=0, # ค่าเริ่มต้นให้เลือกที่เลข 1 (index 1)
                key=f"weight_{stat}",
                label_visibility="collapsed" # ซ่อนป้ายชื่อหัวข้อ
            )
        
        # เก็บข้อมูลลง list เพื่อส่งไปคำนวณ
        selected_sub_stats.append({'name': stat, 'weight': weight})

# --- 4. ฟังก์ชันประมวลผล (อัปเกรดให้รองรับ Weight) ---
def find_best_gear_weighted(df, char_type, item_set, gear_type, main_stat, sub_stat_config):
    # sub_stat_config คือ list ของ dict เช่น [{'name': 'Spd', 'weight': 5}, ...]
    
    # 1. เช็คคอลัมน์
    if gear_type == 'Weapon':
        check_cols = ['Main Stat Weapon 1', 'Main Stat Weapon 2', 'Main Stat Weapon 3']
    else:
        check_cols = ['Main Stat Armor 1', 'Main Stat Armor 2', 'Main Stat Armor 3']

    # 2. กรองข้อมูล
    try:
        type_mask = df['Type'] == char_type
        main_stat_mask = df[check_cols].eq(main_stat).any(axis=1)
        item_set_mask = df['เซ็ตหลัก'] == item_set  

        if gear_type == 'Weapon':
            final_mask = type_mask & main_stat_mask & item_set_mask
        else:
            final_mask = main_stat_mask & item_set_mask
        
        valid_df = df[final_mask].copy()
    except Exception as e:
        return f"Error filtering: {e}"
    
    if valid_df.empty:
        return None

    # 3. คำนวณคะแนนแบบถ่วงน้ำหนัก (Weighted Score)
    scores = pd.Series(10, index=valid_df.index)
    
    for item in sub_stat_config:
        stat = item['name']
        wt = item['weight']
        if stat in valid_df.columns:
            if pd.api.types.is_numeric_dtype(valid_df[stat]):
                # สูตร: ค่า Stat * น้ำหนักที่เลือก
                scores += (valid_df[stat] * (wt+1))

    valid_df['Total Equipment Score'] = scores
    
    # จัดเตรียมคอลัมน์แสดงผล
    sub_stat_names = [item['name'] for item in sub_stat_config]
    show_cols = ['Name', 'Type', 'Total Equipment Score']
    # กรองเฉพาะคอลัมน์ที่มีจริงป้องกัน Error
    show_cols = [c for c in show_cols if c in valid_df.columns]
    # เอาคอลัมน์ซ้ำออก (เผื่อ user เลือก stat เดียวกัน 2 แถว)
    show_cols = list(dict.fromkeys(show_cols))
    
    return valid_df[show_cols].sort_values(by='Total Equipment Score', ascending=False).head(10)

# --- 5. ปุ่มกดและแสดงผล ---
if st.sidebar.button('🚀 ค้นหาอุปกรณ์'):
    if gear_type == 'Weapon':
        st.subheader(f"ผลลัพธ์: {char_type} | {gear_type} | Set: {item_set}")
    else:
        st.subheader(f"ผลลัพธ์: {gear_type} | Set: {item_set}")
    st.caption("คะแนน Total Equipment Score คำนวณจาก (Score Stat x จำนวนครั้งที่ตีลง) รวมกัน")

    if gear_type == 'Weapon':
        result = find_best_gear_weighted(df, char_type, item_set, gear_type, main_stat, selected_sub_stats)
    else:
        result = find_best_gear_weighted(df, '', item_set, gear_type, main_stat, selected_sub_stats)
    
    if isinstance(result, str):
        st.error(result)
    elif result is None:
        st.warning("ไม่พบตัวละครที่เหมาะสม")
    else:
        st.success(f"พบ {len(result)} รายการ")
        st.dataframe(
            result,
            use_container_width=True
        )