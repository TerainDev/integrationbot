import streamlit as st
import sqlite3
import pandas as pd

st.set_page_config(page_title="GMod Server Panel", layout="wide")
st.title("📊 GMod Community Player & Character Dashboard")

def load_data():
    conn = sqlite3.connect("gmod_data.db")
    query = """
        SELECT p.steamid, p.rp_name, p.rank, p.current_job, p.playtime_mins, l.discord_id 
        FROM players p
        LEFT JOIN links l ON p.steamid = l.steamid
    """
    df = pd.read_sql_query(query, conn)
    conn.close()
    return df

df = load_data()

if not df.empty:
    col1, col2 = st.columns(2)
    col1.metric("Total Unique Characters", len(df))
    col2.metric("Total Server Playtime", f"{int(df['playtime_mins'].sum() / 60)} Hours")

    search_query = st.text_input("🔍 Search characters by Name, Rank, or SteamID:")
    if search_query:
        df = df[df['rp_name'].str.contains(search_query, case=False, na=False) |
                df['rank'].str.contains(search_query, case=False, na=False) |
                df['steamid'].str.contains(search_query, case=False, na=False)]

    df['Playtime'] = df['playtime_mins'].apply(lambda x: f"{round(x/60, 1)} hrs")
    df['Discord Linked'] = df['discord_id'].apply(lambda x: "✅ Linked" if x else "❌ Unlinked")

    display_df = df[['rp_name', 'steamid', 'rank', 'current_job', 'Playtime', 'Discord Linked']]
    display_df.columns = ['Character Name', 'SteamID64', 'Rank', 'Active Job', 'Total Time', 'Discord Status']
    st.dataframe(display_df, use_container_width=True, hide_index=True)
else:
    st.info("No player records found. Play records will populate here once players join your server.")
