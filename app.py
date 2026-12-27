import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Zippto Night Owl", layout="wide")
st.title("Zippto Night Owl Dashboard")

c1, c2, c3, c4 = st.columns(4)
c1.metric("Night CM / Order", "-₹21.52", "Day: +₹97.17", delta_color="inverse")
c2.metric("Night Share", "16.89%", "29,343 / 173,726")
c3.metric("On-Time %", "80.31%", "Day: 66.58%")
c4.metric("Experiment Lift", "+14.85%", "0.7467 vs 0.6501")

df = pd.DataFrame({
    "City": ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"],
    "Net_GMV": [32123771.74, 29164027.49, 17017372.66, 16815852.52],
    "Night_CM": [-1.77, -9.41, -50.65, -52.14],
})

cities = st.multiselect("Filter cities", df["City"].tolist(), default=df["City"].tolist())
view = df[df["City"].isin(cities)] if cities else df

col1, col2 = st.columns(2)
with col1:
    st.plotly_chart(px.bar(view, x="City", y="Net_GMV", title="Net GMV (₹)"), use_container_width=True)
with col2:
    fig = px.bar(view, x="City", y="Night_CM", title="Night CM / Order (₹)")
    fig.add_hline(y=0, line_dash="dash")
    st.plotly_chart(fig, use_container_width=True)
