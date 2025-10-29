import streamlit as st
import pandas as pd
import plotly.express as px

# Set page to wide mode
st.set_page_config(layout="wide")

# Constant for CO2 emissions (kg per liter of diesel)
# This is a standard assumption, but can be adjusted.
KG_CO2_PER_LITER_DIESEL = 2.68

@st.cache_data
def load_data():
    """
    Loads, merges, and cleans the necessary data for the sustainability dashboard.
    """
    try:
        # Load the datasets
        orders_df = pd.read_csv("Case study internship data/orders.csv")
        routes_df = pd.read_csv("Case study internship data/routes_distance.csv")

        # --- Column Rename Maps (based on previous debugging) ---
        orders_rename_map = {
            "Order_ID": "order_id",
            "Order_Date": "order_date",
            "Product_Category": "product_category",
            "Destination": "destination"
        }
        
        routes_rename_map = {
            "Order_ID": "order_id",
            "Distance_KM": "distance_km",
            "Fuel_Consumption_L": "fuel_consumption_l"
        }

        # Apply renaming
        orders_df = orders_df.rename(columns=orders_rename_map)
        routes_df = routes_df.rename(columns=routes_rename_map)

        # Select only the columns we need
        orders_cols = ['order_id', 'order_date', 'product_category', 'destination']
        routes_cols = ['order_id', 'distance_km', 'fuel_consumption_l']
        
        orders_df = orders_df[orders_cols]
        routes_df = routes_df[routes_cols]

        # Merge the dataframes
        merged_df = pd.merge(orders_df, routes_df, on="order_id", how="inner")

        # --- Feature Engineering ---
        # Convert date column
        merged_df['order_date'] = pd.to_datetime(merged_df['order_date'], errors='coerce')
        
        # Calculate CO2 emissions
        merged_df['co2_emissions_kg'] = merged_df['fuel_consumption_l'] * KG_CO2_PER_LITER_DIESEL
        
        # Calculate emissions per km
        merged_df['co2_per_km'] = merged_df['co2_emissions_kg'] / merged_df['distance_km']

        # Handle potential division by zero if distance is 0
        merged_df['co2_per_km'] = merged_df['co2_per_km'].fillna(0)
        
        # Drop any rows where calculation failed
        merged_df = merged_df.dropna(subset=['order_date', 'co2_emissions_kg', 'product_category'])
        
        return merged_df

    except FileNotFoundError:
        st.error("Error: CSV files not found. Make sure they are in the 'Case study internship data' folder.")
        return pd.DataFrame()
    except KeyError as e:
        st.error(f"Error: A required column is missing. Please check your CSV files for: {e}")
        return pd.DataFrame()

# --- Main App ---

st.title("🌳 Sustainability Tracker & CO2 Dashboard")
st.info(f"**Assumption:** CO2 emissions are calculated based on fuel consumption, assuming **{KG_CO2_PER_LITER_DIESEL} kg of CO2 per liter** of diesel fuel.")

df = load_data()

if not df.empty:
    # --- Sidebar Filters ---
    st.sidebar.header("Dashboard Filters")
    
    # Filter by Product Category
    all_categories = df['product_category'].unique()
    selected_categories = st.sidebar.multiselect(
        "Filter by Product Category:",
        options=all_categories,
        default=all_categories
    )
    
    # Filter by Date
    min_date = df['order_date'].min().date()
    max_date = df['order_date'].max().date()
    
    selected_date_range = st.sidebar.date_input(
        "Filter by Order Date:",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date
    )
    
    # Apply filters
    if len(selected_date_range) == 2:
        start_date, end_date = selected_date_range
        filtered_df = df[
            (df['product_category'].isin(selected_categories)) &
            (df['order_date'].dt.date >= start_date) &
            (df['order_date'].dt.date <= end_date)
        ]
    else:
        filtered_df = df[df['product_category'].isin(selected_categories)]


    # --- Key Performance Indicators (KPIs) ---
    st.header("Overall Carbon Footprint")
    
    total_co2 = filtered_df['co2_emissions_kg'].sum()
    avg_co2_order = filtered_df['co2_emissions_kg'].mean()
    avg_co2_km = (filtered_df['co2_emissions_kg'].sum() / filtered_df['distance_km'].sum())
    
    col1, col2, col3 = st.columns(3)
    col1.metric("Total CO2 Emissions", f"{total_co2:,.0f} kg")
    col2.metric("Avg. CO2 per Order", f"{avg_co2_order:.2f} kg")
    col3.metric("Avg. CO2 per km", f"{avg_co2_km:.3f} kg")

    st.divider()

    # --- Charts (2x2 Layout) ---
    st.header("Emissions Analysis")
    
    chart_col1, chart_col2 = st.columns(2)
    
    # 1. CO2 by Product Category
    with chart_col1:
        cat_df = filtered_df.groupby('product_category')['co2_emissions_kg'].sum().reset_index().sort_values(by='co2_emissions_kg', ascending=False)
        fig1 = px.bar(
            cat_df,
            x='product_category',
            y='co2_emissions_kg',
            title="Total CO2 Emissions by Product Category",
            labels={'product_category': 'Product Category', 'co2_emissions_kg': 'Total CO2 (kg)'}
        )
        st.plotly_chart(fig1, use_container_width=True)

    # 2. CO2 by Destination (Top 15)
    with chart_col2:
        dest_df = filtered_df.groupby('destination')['co2_emissions_kg'].sum().reset_index().nlargest(15, 'co2_emissions_kg')
        fig2 = px.bar(
            dest_df,
            x='destination',
            y='co2_emissions_kg',
            title="Top 15 Destinations by CO2 Emissions",
            labels={'destination': 'Destination', 'co2_emissions_kg': 'Total CO2 (kg)'}
        )
        st.plotly_chart(fig2, use_container_width=True)
    
    chart_col3, chart_col4 = st.columns(2)
    
    # 3. CO2 Emissions Over Time
    with chart_col3:
        time_df = filtered_df.set_index('order_date').resample('D')['co2_emissions_kg'].sum().reset_index()
        fig3 = px.line(
            time_df,
            x='order_date',
            y='co2_emissions_kg',
            title="Total CO2 Emissions Over Time",
            labels={'order_date': 'Date', 'co2_emissions_kg': 'Total CO2 (kg)'}
        )
        st.plotly_chart(fig3, use_container_width=True)

    # 4. Distance vs. Fuel Efficiency
    with chart_col4:
        fig4 = px.scatter(
            filtered_df,
            x='distance_km',
            y='co2_per_km',
            title="CO2 Efficiency vs. Distance",
            labels={'distance_km': 'Distance (km)', 'co2_per_km': 'CO2 Emissions (kg) per km'},
            trendline='ols',
            opacity=0.5
        )
        st.plotly_chart(fig4, use_container_width=True)

    st.divider()

    # --- Recommendations ---
    st.header("Recommendations for Greener Operations")
    
    st.write("Based on the data, here are opportunities to reduce your carbon footprint:")
    
    st.markdown("- **Analyze High-Emission Products:** The **'Total CO2 by Product Category'** chart shows which product lines are the most carbon-intensive. Consider optimizing their supply chain or exploring lighter/smaller packaging.")
    
    st.markdown("- **Optimize High-Traffic Routes:** The **'Top 15 Destinations'** chart highlights the routes with the highest total emissions. Focus on these routes for consolidation, using more fuel-efficient vehicles, or multi-order batching.")
    
    st.markdown("- **Investigate Inefficiencies:** The **'CO2 Efficiency vs. Distance'** chart shows how CO2 per km changes with distance. Any dots high up on the chart represent *inefficient* trips (high emissions for a short distance). Investigate these to see if they were caused by a poor vehicle choice, bad routing, or traffic.")

else:
    st.warning("Data could not be loaded. Please check the file paths and column names.")







