import streamlit as st
import pandas as pd
from typing import List, Dict, Optional, Any

# --- Constants & Configuration ---
PAGE_TITLE = "Best Fit For Who?(DEMO) Patch 11/28 "
DATA_FILE = 'data.xlsx'

# Column Mappings (Centralized for easy maintenance)
COL_NAME = 'Name'
COL_TYPE = 'Type'
COL_SET = 'เซ็ตหลัก'  # Main Set
COL_WEAPON_STATS = ['Main Stat Weapon 1', 'Main Stat Weapon 2', 'Main Stat Weapon 3']
COL_ARMOR_STATS = ['Main Stat Armor 1', 'Main Stat Armor 2', 'Main Stat Armor 3']

# Scoring Constants
BASE_SCORE = 10
MAX_SUBSTATS = 4
TOP_RESULTS_COUNT = 10

# Options
GEAR_TYPE_WEAPON = 'Weapon'
GEAR_TYPE_ARMOR = 'Armor'

STATS_ARMOR_MAIN = [
    'Dmg Reduce', 'Block Rate', 'Atk%', 'Def%', 'Hp%', 'Effect Res'
]
STATS_WEAPON_MAIN = [
    'Weak Rate', 'Crit Rate', 'Crit Dmg', 'Atk%', 'Def%', 'Hp%', 
    'Effect Hit Rate'
]

# --- Data Layer ---
@st.cache_data
def load_gear_data(file_path: str) -> Optional[pd.DataFrame]:
    """
    Loads and preprocesses the gear data from Excel.
    """
    try:
        # Load header from index 1 as per original logic
        df = pd.read_excel(file_path, header=1)
        
        # Standardize column names
        df.rename(columns={df.columns[0]: COL_NAME}, inplace=True)
        df.columns = df.columns.str.strip()
        
        # Clean data
        df = df.fillna(0)
        if COL_TYPE in df.columns:
            df[COL_TYPE] = df[COL_TYPE].astype(str).str.strip()
            
        return df
    except FileNotFoundError:
        return None
    except Exception as e:
        st.error(f"Error loading data: {e}")
        return None

# --- Business Logic ---
def calculate_gear_score(df: pd.DataFrame, substat_config: List[Dict[str, Any]]) -> pd.Series:
    """
    Calculates weighted scores for the gear based on selected substats.
    Formula: Base(10) + Sum(StatValue * (Weight + 1))
    """
    scores = pd.Series(BASE_SCORE, index=df.index)
    
    for config in substat_config:
        stat_name = config['name']
        weight = config['weight']
        
        if stat_name in df.columns and pd.api.types.is_numeric_dtype(df[stat_name]):
            # Vectorized calculation for performance
            scores += (df[stat_name] * (weight + 1))
            
    return scores

def find_best_gear(
    df: pd.DataFrame, 
    criteria: Dict[str, Any], 
    substat_config: List[Dict[str, Any]]
) -> pd.DataFrame:
    """
    Filters the dataframe and returns the top scoring items.
    """
    gear_type = criteria['gear_type']
    target_set = criteria['item_set']
    target_main_stat = criteria['main_stat']
    char_type = criteria.get('char_type')

    # Determine which columns to check for Main Stat
    cols_to_check = COL_WEAPON_STATS if gear_type == GEAR_TYPE_WEAPON else COL_ARMOR_STATS
    
    # 1. Base Filter: Set and Main Stat
    try:
        # Check if main stat exists in ANY of the designated columns
        main_stat_mask = df[cols_to_check].eq(target_main_stat).any(axis=1)
        set_mask = df[COL_SET] == target_set
        
        final_mask = main_stat_mask & set_mask

        # 2. Conditional Filter: Character Type (Weapons only)
        if gear_type == GEAR_TYPE_WEAPON and char_type:
            type_mask = df[COL_TYPE] == char_type
            final_mask = final_mask & type_mask
        
        filtered_df = df[final_mask].copy()
        
    except KeyError as e:
        st.error(f"Data missing expected columns: {e}")
        return pd.DataFrame()

    if filtered_df.empty:
        return pd.DataFrame()

    # 3. Calculate Scores
    filtered_df['Total Equipment Score'] = calculate_gear_score(filtered_df, substat_config)

    # 4. formatting Output
    display_cols = [COL_NAME, COL_TYPE, 'Total Equipment Score']
    # Add selected substats to display for clarity, if they exist
    substat_names = [item['name'] for item in substat_config]
    display_cols.extend([col for col in substat_names if col in filtered_df.columns])
    
    # Remove duplicates and ensure columns exist
    final_cols = [c for c in list(dict.fromkeys(display_cols)) if c in filtered_df.columns]
    
    return filtered_df[final_cols].sort_values(by='Total Equipment Score', ascending=False).head(TOP_RESULTS_COUNT)

# --- UI Components ---
def render_sidebar(df: pd.DataFrame) -> tuple:
    """
    Renders the sidebar and returns all user inputs as a tuple of (criteria, substat_config).
    """
    st.sidebar.header("🔍 Search Criteria")

    # Extract dynamic options
    all_types = df[COL_TYPE].unique().tolist() if COL_TYPE in df.columns else []
    all_sets = df[COL_SET].unique().tolist() if COL_SET in df.columns else []

    # 1. Primary Selection
    gear_type = st.sidebar.radio("Gear Type", options=[GEAR_TYPE_WEAPON, GEAR_TYPE_ARMOR])
    
    char_type = None
    if gear_type == GEAR_TYPE_WEAPON:
        char_type = st.sidebar.selectbox("Character Type", options=all_types)
    
    item_set = st.sidebar.selectbox("Set", options=all_sets)

    # 2. Main Stat Selection
    stat_options = STATS_WEAPON_MAIN if gear_type == GEAR_TYPE_WEAPON else STATS_ARMOR_MAIN
    main_stat = st.sidebar.selectbox("Main Stat", options=stat_options)

    st.sidebar.markdown("---")
    st.sidebar.header("Sub Stats & Weights")

    # 3. Sub Stat Selection
    numeric_cols = sorted(df.select_dtypes(include=['number']).columns.tolist())
    selected_stats_list = st.sidebar.multiselect(
        f"Select Sub Stats (Max {MAX_SUBSTATS})",
        options=numeric_cols,
        default=[],
        max_selections=MAX_SUBSTATS
    )

    # 4. Weight Configuration
    substat_config = []
    if selected_stats_list:
        st.sidebar.markdown("---")
        st.sidebar.caption("Upgrade Frequency (0-5)")
        
        for stat in selected_stats_list:
            col_label, col_input = st.sidebar.columns([0.6, 0.4])
            with col_label:
                st.markdown(f"<div style='padding-top: 10px;'><b>{stat}</b></div>", unsafe_allow_html=True)
            with col_input:
                weight = st.selectbox(
                    "Weight", 
                    options=[0, 1, 2, 3, 4, 5], 
                    key=f"weight_{stat}", 
                    label_visibility="collapsed"
                )
            substat_config.append({'name': stat, 'weight': weight})

    criteria = {
        'gear_type': gear_type,
        'char_type': char_type,
        'item_set': item_set,
        'main_stat': main_stat
    }

    return criteria, substat_config

def display_results(result_df: pd.DataFrame, criteria: Dict[str, Any]):
    """
    Renders the results area.
    """
    gear_type = criteria['gear_type']
    item_set = criteria['item_set']
    char_type = criteria.get('char_type')

    # Dynamic Header
    if gear_type == GEAR_TYPE_WEAPON:
        header_text = f"Results: {char_type} | {gear_type} | Set: {item_set}"
    else:
        header_text = f"Results: {gear_type} | Set: {item_set}"
    
    st.subheader(header_text)
    st.caption("Score Calculation: Base(10) + Σ (Stat Value × (Upgrade Count + 1))")

    if result_df.empty:
        st.warning("No matching characters or gear found.")
    else:
        st.success(f"Found {len(result_df)} matches")
        st.dataframe(result_df, use_container_width=True)

# --- Main Application ---
def main():
    st.set_page_config(page_title=PAGE_TITLE, layout="wide")
    st.title(f"🛡️ {PAGE_TITLE}")
    st.write("System for finding the best fit character for your gear. Reference data from Acid Aqua google sheet")

    df = load_gear_data(DATA_FILE)

    if df is None:
        st.error(f"File '{DATA_FILE}' not found. Please ensure it is in the same directory.")
        st.stop()

    # Setup Sidebar and get user input
    criteria, substat_config = render_sidebar(df)

    # Process Action
    if st.sidebar.button('Calculate'):
        results = find_best_gear(df, criteria, substat_config)
        display_results(results, criteria)

if __name__ == "__main__":
    main()