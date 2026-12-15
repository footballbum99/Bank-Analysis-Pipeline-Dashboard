# Bank-Analysis-Pipeline-Dashboard
An end-to-end financial intelligence system that automates the collection, cleaning, and normalization of raw bank statements before serving them to an interactive Streamlit analytics dashboard.

[Raw bank CSVs] ──> [etl_pipeline.py] ──> [cleaned_transactions.csv] ──> [dashboard.py]

System Architecture

1. The ETL Pipeline (etl_pipeline.py)
- Ingestion: Reads all `transactions*.csv` files and concatenates them; skips files already processed
- Regex Merchant Normalization: Regex cleanup strips reference codes, (0x...), transaction hashes, and branch numbers to leave readable merchant names
- Smart Duplication Control: Drops identical records matching on specific timestamp, amount, and text signatures
- Relational Mapping: Cross-references a Vendor_Dictionary.csv registry to enforce Category boundaries and group budgets by macro-allocations (Income, Cost of Living, Lifestyle)

2. The Interactive Dashboard (dashboard.py)
- State Management: Instant filter resets powered by st.session_state
- High-Performance Caching: Stores pre-calculated summaries in memory via @st.cache_data for faster load times
- Tabbed Views: Separates detailed data tables (YoY performance, top spending metrics) from interactive charts

## 🔄 Automated Data Refreshing

You no longer need to execute the backend terminal scripts manually before opening your browser window. 

1. Drop your new statement downloads (`transactions*.csv`) directly into your source data folder.
2. Open your web dashboard workspace interface.
3. Locate the **🔎 Data Control & Filters** header inside the left sidebar panel.
4. Click **Run ETL Pipeline & Refresh**. 

The dashboard UI thread will freeze momentarily to scrub records, map category indexes, overwrite master database matrices, clear active memory cache blocks, and fluidly inject live visual metrics.

Prerequisites:
├── project/
│   ├── dashboard.py               # Streamlit app code
│   ├── etl_pipeline.py            # Data pipeline code
│   ├── Vendor_Dictionary.csv      # Vendor-to-Category reference mapping
│   └── all_trans.csv              # (Auto-generated) Master database file
|   └── requirements.txt           #  Every library needed

Installation

git clone https://github.com/footballbum99/Bank-Analysis-Pipeline-Dashboard-
cd financial-dashboard

pip install -r requirements.txt

Step 1: Run the ETL PipelinePlace your new raw statement CSVs inside your designated target download directory, then run the pipeline to update your master records:
python etl_pipeline.py

Step 2: Launch the Analytics InterfaceBoot up your Streamlit instance to review metrics across your updated dataset:
streamlit run dashboard.py

The interface will automatically deploy within your system browser at http://localhost:8501.

License Distributed under the MIT License. See standard open-source registry fields for details.

Futrue Enhancements:
- After ETL, show "Unmapped merchants" table in the dashboard with a quick "Assign category" UI that appends to Vendor_Dictionary.csv
- Remove need for Vendor_Dictionary.csv by allowing user to change/upate preasigned vendor/category
    - allocation_map too, user asjusted 
- Add tab to show clean data
- Smart map_alias 
- Export clean data or reports 
- File upload widget
- Simple forecasting






