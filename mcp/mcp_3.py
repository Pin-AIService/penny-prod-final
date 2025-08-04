import json
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SQLExamplesHandler(BaseHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        # Database schema from the actual SQL Server tables
        self.database_schema = self._parse_schema()
        
        # SQL Server converted queries
        self.sql_examples = [
            {
                "input": "Which products are quoted the most?",
                "query": """SELECT ai_quotes.StockCode, 
                       pim_product.Marketing_Name AS ProductName, 
                       COUNT(ai_quotes.QuoteNumber) AS QuoteCount 
                FROM ai_quotes 
                INNER JOIN pim_product ON ai_quotes.StockCode = pim_product.Sku 
                GROUP BY ai_quotes.StockCode, pim_product.Marketing_Name 
                ORDER BY QuoteCount DESC;"""
            },
            {
                "input": "Total Value of All '100%-Confirmed Opportunity' Quotes",
                "query": """SELECT SUM(ai_quotes.NettPrice) AS TotalRevenueFromQuotes 
                FROM ai_quotes 
                WHERE ai_quotes.Probability_Rate = '100%-Confirmed Opportunity';"""
            },
            {
                "input": "Rank Branches by Total Gross Sales Revenue",
                "query": """SELECT ai_sales.Branch_Name AS Region, 
                       SUM(ai_sales.GROSSREV) AS TotalSalesRevenue 
                FROM ai_sales 
                GROUP BY ai_sales.Branch_Name 
                ORDER BY TotalSalesRevenue DESC;"""
            },
            {
                "input": "Rank Branches by Total Gross Sales Revenue in 2023",
                "query": """SELECT Branch_Name AS Region, 
                       SUM(GROSSREV) AS TotalSalesRevenue 
                FROM ai_sales 
                WHERE Fin LIKE 'FY2023%' 
                GROUP BY Branch_Name 
                ORDER BY TotalSalesRevenue DESC;"""
            },
            {
                "input": "Count the number of unique products, categories, sites, and warehouses in the inventory/stock-on-hand data",
                "query": """SELECT COUNT(DISTINCT ProductCode) AS unique_product_codes,
                       COUNT(DISTINCT PRODCAT_0) AS unique_item_categories,
                       COUNT(DISTINCT STOFCY_0) AS unique_sites,
                       COUNT(DISTINCT WRH_0) AS unique_warehouses 
                FROM ai_stockpricehist;"""
            },
            {
                "input": "Suppliers with Largest Total Quantity Delivered (GRV)",
                "query": """SELECT ai_grv.PTH_Supplier AS Supplier, 
                       SUM(ai_grv.[PO_QTY]) AS TotalSupplied 
                FROM ai_grv 
                GROUP BY ai_grv.PTH_Supplier 
                ORDER BY TotalSupplied DESC;"""
            },
            {
                "input": "Products with the highest Stock on Hand",
                "query": """SELECT TOP 200 
                       ai_stock_live.Item_Code,
                       pim_product.Marketing_Name,
                       pim_product.Marketing_Description,
                       pim_product.Image1_Download,
                       ai_stock_live.SOH_0 AS StockOnHand 
                FROM ai_stock_live 
                INNER JOIN pim_product ON ai_stock_live.Item_Code = pim_product.Sku 
                ORDER BY ai_stock_live.SOH_0 DESC;"""
            },
            {
                "input": "Current quantity of each product in stock",
                "query": """SELECT pim_product.Sku AS ProductSKU,
                       pim_product.Marketing_Name AS ProductName,
                       pim_product.Marketing_Description,
                       pim_product.Image1_Download,
                       ai_stock_live.SOH_0 AS CurrentStock 
                FROM ai_stock_live 
                INNER JOIN pim_product ON ai_stock_live.Item_Code = pim_product.Sku 
                ORDER BY ai_stock_live.SOH_0 DESC;"""
            },
            {
                "input": "Top selling products for October 2024?",
                "query": """SELECT ai_sales.ProductCode,
                       pim_product.Marketing_Name AS ProductName,
                       SUM(ai_sales.QTY) AS UnitsSold,
                       ai_sales.Fin AS FinancialYear,
                       ai_sales.[Month] AS [Month] 
                FROM ai_sales 
                INNER JOIN pim_product ON ai_sales.ProductCode = pim_product.Sku 
                WHERE ai_sales.Fin LIKE 'FY2024%' 
                  AND ai_sales.[Month] LIKE 'October%' 
                GROUP BY ai_sales.ProductCode, pim_product.Marketing_Name, ai_sales.Fin, ai_sales.[Month] 
                ORDER BY UnitsSold DESC;"""
            },
            {
                "input": "Percentage of Quotes Converted to Sales?",
                "query": """SELECT (CAST(COUNT(CASE WHEN SalesOrderNumber IS NOT NULL THEN QuoteNumber END) AS FLOAT) * 100.0 / COUNT(QuoteNumber)) AS ConversionRate 
                FROM ai_quotes;"""
            },
            {
                "input": "Products in stock but never sold?",
                "query": """SELECT sl.Item_Code,
                       p.Marketing_Name AS ProductName,
                       p.Marketing_Description,
                       p.Image1_Download,
                       sl.SOH_0 AS StockOnHand 
                FROM ai_stock_live AS sl 
                INNER JOIN pim_product AS p ON sl.Item_Code = p.Sku 
                WHERE NOT EXISTS (
                    SELECT 1 FROM ai_sales AS s WHERE s.ProductCode = sl.Item_Code
                ) 
                ORDER BY sl.SOH_0 DESC;"""
            },
            {
                "input": "Which suppliers have provided the highest quantity of products",
                "query": """SELECT ai_grv.PTH_Supplier AS Supplier, 
                       SUM(ai_grv.[PO_QTY]) AS TotalSupplied 
                FROM ai_grv 
                GROUP BY ai_grv.PTH_Supplier 
                ORDER BY TotalSupplied DESC;"""
            },
            {
                "input": "Which suppliers have provided the highest quantity of products in 2024",
                "query": """SELECT ai_grv.PTH_Supplier AS Supplier,
                       SUM(ai_grv.[PO_QTY]) AS TotalSupplied 
                FROM ai_grv 
                WHERE ai_grv.PTH_Date >= '2024-01-01' 
                GROUP BY ai_grv.PTH_Supplier 
                ORDER BY TotalSupplied DESC;"""
            },
            {
                "input": "Which products grossed the highest revenue in 2024",
                "query": """SELECT ai_sales.ProductCode,
                       pim_product.Marketing_Name AS ProductName,
                       SUM(ai_sales.GROSSREV) AS TotalRevenue,
                       ai_sales.Fin AS FinancialYear 
                FROM ai_sales 
                INNER JOIN pim_product ON ai_sales.ProductCode = pim_product.Sku 
                WHERE ai_sales.Fin LIKE 'FY2024%' 
                GROUP BY ai_sales.ProductCode, pim_product.Marketing_Name, ai_sales.Fin 
                ORDER BY TotalRevenue DESC;"""
            },
            {
                "input": "Which products netted the highest profit in 2024",
                "query": """SELECT ai_sales.ProductCode,
                       pim_product.Marketing_Name AS ProductName,
                       SUM(ai_sales.GPNETT) AS TotalProfit,
                       ai_sales.Fin AS FinancialYear 
                FROM ai_sales 
                INNER JOIN pim_product ON ai_sales.ProductCode = pim_product.Sku 
                WHERE ai_sales.Fin LIKE 'FY2024%' 
                GROUP BY ai_sales.ProductCode, pim_product.Marketing_Name, ai_sales.Fin 
                ORDER BY TotalProfit DESC;"""
            },
            {
                "input": "How many Dell laptops were sold in june 2025",
                "query": """SELECT s.ProductCode, p.Sku, p.Marketing_Name, p.Brand, SUM(s.QTY) AS TotalQuantity FROM ai_sales s INNER JOIN pim_product p ON s.ProductCode = p.Sku WHERE p.Brand LIKE '%Dell%' AND (p.Marketing_Name LIKE '%laptop%' OR p.Marketing_Description LIKE '%laptop%' OR p.Marketing_Name LIKE '%notebook%' OR p.Marketing_Description LIKE '%notebook%') AND s.[Month] = 'June' AND YEAR(s.INVDAT_0) = 2025 GROUP BY s.ProductCode, p.Sku, p.Marketing_Name, p.Brand ORDER BY SUM(s.QTY) DESC;"""
            },
            {
                "input": "How many Dell laptops were sold in 2024",
                "query": """SELECT ai_sales.ProductCode,
                       pim_product.Marketing_Name AS ProductName,
                       SUM(ai_sales.QTY) AS UnitsSold,
                       ai_sales.Fin AS FinancialYear 
                FROM ai_sales 
                INNER JOIN pim_product ON ai_sales.ProductCode = pim_product.Sku 
                WHERE ai_sales.Fin LIKE 'FY2024%' 
                  AND ai_sales.Brand LIKE 'Dell%' 
                  AND pim_product.Marketing_Description LIKE '%Notebook%' 
                GROUP BY ai_sales.ProductCode, pim_product.Marketing_Name, ai_sales.Fin 
                ORDER BY UnitsSold DESC;"""
            }
        ]

        self.business_rules = {
            "data_structure": {
                "description": "The database is composed of tables corresponding to distinct business processes",
                "tables": {
                    "ai_sales": "Contains transactional sales data, including revenue, quantity, and customer information.",
                    "ai_quotes": "Stores data on sales quotes provided to customers.",
                    "pim_product": "The master table for Product Information Management (PIM), containing detailed descriptions, specifications, and marketing information.",
                    "ai_grv": "(Goods Received Voucher) Tracks incoming inventory, including purchase order details and associated costs.",
                    "ai_stock_live": "Provides a real-time snapshot of current stock levels for each product.",
                    "ai_stockpricehist": "A historical log of stock levels and price changes over time."
                }
            },
            "general_principles": {
                "dates": "Stored in ISO 8601 format (YYYY-MM-DD) and may include fiscal year data (e.g., in ai_sales.Fin) for time-based analysis.",
                "financials": "Negative values in financial columns represent returns, refunds, or other adjustments. Revenue is broken down into metrics like GROSSREV for detailed analysis. Multi-currency transactions are supported, with exchange rates logged.",
                "product_information": "The pim_product table centrally manages product metadata like Storage_Capacity, Warranty, and device compatibility. Product performance can be analyzed by Brand, Market_Segment, etc."
            },
            "joining_tables": {
                "ai_sales_to_pim": "ai_sales.ProductCode = pim_product.Sku",
                "ai_quotes_to_pim": "ai_quotes.StockCode = pim_product.Sku",
                "ai_stock_live_to_pim": "ai_stock_live.Item_Code = pim_product.Sku",
                "brand_information": "Primary source for brand information is the pim_product.Brand column. Convenience columns like ai_sales.Brand_Name or ai_grv.BrandGrouped may also be used.",
                "product_descriptions": "Product descriptions are primarily found in the pim_product table in the Marketing_Name, Marketing_Description, and DES1AXX0 columns. Note that values in these columns are typically in uppercase.",
                "product_categories": "Product categories (e.g., notebook, server hardware, monitor) can be identified using the pim_product.ZATT1 column.",
                "product_images": "Product images are available via the URL in the pim_product.Image1_Download column."
            },
            "stock_inventory": {
                "current_stock": "To get the current stock quantity of a product, query the ai_stock_live table. Use the SOH_0 column for 'Stock on Hand'. This table provides a live view and does not require filtering by date.",
                "historical_stock": "For historical stock analysis, use the ai_stockpricehist table. To find the most recent historical record for a product, select the entry with the latest LAST_D for the given ProductCode.",
                "location_information": "Location information for historical stock is found in the ai_stockpricehist table in columns STOFCY_0 (site) and WHS_D (warehouse)."
            },
            "sql_server_notes": {
                "backticks": "Many column names in ai_grv contain special characters and must be enclosed in square brackets [PO_QTY] for SQL Server.",
                "limit": "Use TOP N instead of LIMIT N for SQL Server.",
                "cast_to_float": "Use CAST(...AS FLOAT) instead of CAST(...AS REAL) for percentage calculations.",
                "reserved_words": "Column names like 'Month' should be enclosed in square brackets [Month]."
            }
        }
        super().__init__(*args, **kwargs)

    def _parse_schema(self):
        """Parse the database schema from the provided table structure"""
        schema_data = """ai_grv	PO_Number	varchar	-1	0	0	1	0
ai_grv	PO_Line_Number	varchar	-1	0	0	1	0
ai_grv	PO_Date	varchar	-1	0	0	1	0
ai_grv	PO_FEC_Request_Number	varchar	-1	0	0	1	0
ai_grv	GCT_Number	varchar	-1	0	0	1	0
ai_grv	GCT_Line_Number	varchar	-1	0	0	1	0
ai_grv	GRV_Overlay_Number	varchar	-1	0	0	1	0
ai_grv	GRV_Overlay_Line_Number	varchar	-1	0	0	1	0
ai_grv	PTH_Number	varchar	-1	0	0	1	0
ai_grv	PTH_Line_Number	bigint	8	19	0	1	0
ai_grv	PTH_Date	varchar	-1	0	0	1	0
ai_grv	PIH_Number	varchar	-1	0	0	1	0
ai_grv	PIH_Date	varchar	-1	0	0	1	0
ai_grv	PIH_Line_Number	varchar	-1	0	0	1	0
ai_grv	PTH_Site	varchar	-1	0	0	1	0
ai_grv	PTH_Supplier	varchar	-1	0	0	1	0
ai_grv	PTH_Productcode	varchar	-1	0	0	1	0
ai_grv	PTH_LOT	varchar	-1	0	0	1	0
ai_grv	PTH_Cat	varchar	-1	0	0	1	0
ai_grv	PO_QTY	float	8	53	0	1	0
ai_grv	GCT_QTY	float	8	53	0	1	0
ai_grv	GRV_Overlay_QTY	float	8	53	0	1	0
ai_grv	PTH_QTY	float	8	53	0	1	0
ai_grv	PIH_QTY	float	8	53	0	1	0
ai_grv	PTH_Supplier_Currency	varchar	-1	0	0	1	0
ai_grv	PO_ROE	float	8	53	0	1	0
ai_grv	GCT_ROE	float	8	53	0	1	0
ai_grv	PTH_ROE	float	8	53	0	1	0
ai_grv	PIH_ROE	float	8	53	0	1	0
ai_grv	PO_Supplier_PPU	float	8	53	0	1	0
ai_grv	GCT_Supplier_PPU	float	8	53	0	1	0
ai_grv	PTH_Supplier_PPU	float	8	53	0	1	0
ai_grv	PIH_Supplier_PPU	float	8	53	0	1	0
ai_grv	GCT_PPU	float	8	53	0	1	0
ai_grv	GCT_Duty_per_unit	float	8	53	0	1	0
ai_grv	GCT_Forwarder_Uplift_per_unit	float	8	53	0	1	0
ai_grv	GCT_Other_Cost_per_unit	float	8	53	0	1	0
ai_grv	GCT_Regulatory_Uplifts_per_unit	float	8	53	0	1	0
ai_grv	GCT_PPU_Excl_Internal_Uplifts	float	8	53	0	1	0
ai_grv	GCT_TRX_Cost	float	8	53	0	1	0
ai_grv	GCT_Cost_Diff	float	8	53	0	1	0
ai_grv	GCT_Uplift_Total_per_unit	float	8	53	0	1	0
ai_grv	GCT_Total_PPU	float	8	53	0	1	0
ai_grv	GRV_Overlay_PPU_Excl_Internal_Uplifts	float	8	53	0	1	0
ai_grv	GRV_Overlay_Uplift_Total_per_unit	float	8	53	0	1	0
ai_grv	GRV_Overlay_Total_PPU	float	8	53	0	1	0
ai_grv	GRV_Overlay_-_GCT_PPU_Diff	float	8	53	0	1	0
ai_grv	GRV_Overlay_-_GCT_Diff	float	8	53	0	1	0
ai_grv	PTH_PPU_Excl_Internal_Uplifts	float	8	53	0	1	0
ai_grv	PTH_Uplift_Total_per_unit	float	8	53	0	1	0
ai_grv	PTH_Total_PPU	float	8	53	0	1	0
ai_grv	PTH_-_GRV_Overlay_PPU_Diff	float	8	53	0	1	0
ai_grv	PTH_-_GRV_Overlay_Diff	float	8	53	0	1	0
ai_grv	STJ_Total_Cost	float	8	53	0	1	0
ai_grv	PTH_-_STJ_PPU_Diff	float	8	53	0	1	0
ai_grv	PTH_-_STJ_Diff	float	8	53	0	1	0
ai_grv	Brand_Grouped	varchar	-1	0	0	1	0
ai_grv	Common_Name	varchar	-1	0	0	1	0
ai_inbound	Item_Code	varchar	-1	0	0	1	0
ai_inbound	Item_Description	varchar	-1	0	0	1	0
ai_inbound	Supplier	varchar	-1	0	0	1	0
ai_inbound	Supplier_Name	varchar	-1	0	0	1	0
ai_inbound	Order_Number	varchar	-1	0	0	1	0
ai_inbound	Line_number	bigint	8	19	0	1	0
ai_inbound	Order_date	varchar	-1	0	0	1	0
ai_inbound	Ordered_Quantity	float	8	53	0	1	0
ai_inbound	EAD	varchar	-1	0	0	1	0
ai_inbound	Outstanding_Quantity	float	8	53	0	1	0
ai_inbound	Price	float	8	53	0	1	0
ai_inbound	WeekNum	bigint	8	19	0	1	0
ai_inbound	LINAMT_0	float	8	53	0	1	0
ai_inbound	Brand_Grouped	varchar	-1	0	0	1	0
ai_inbound	Brand	varchar	-1	0	0	1	0
ai_inbound	Category	varchar	-1	0	0	1	0
ai_inbound	Brand_2	varchar	-1	0	0	1	0
ai_inbound	PURTYP_0	bigint	8	19	0	1	0
ai_inbound	CUR_0	varchar	-1	0	0	1	0
ai_inbound	Order_Originator	varchar	-1	0	0	1	0
ai_inbound	ZPORATE	float	8	53	0	1	0
ai_inbound	Comment	varchar	-1	0	0	1	0
ai_inbound	Forward_Cover_Ref	varchar	-1	0	0	1	0
ai_inbound	Req_forward_Cover	varchar	-1	0	0	1	0
ai_inbound	FEC_Request	varchar	-1	0	0	1	0
ai_inbound	Lot	varchar	-1	0	0	1	0
ai_inbound	ZPOREASON_0	varchar	-1	0	0	1	0
ai_inbound	ZPOREF_0	varchar	-1	0	0	1	0
ai_inbound	ZTYPPO_0	bigint	8	19	0	1	0
ai_inbound	LANMES_0	varchar	-1	0	0	1	0
ai_inbound	RandValue	float	8	53	0	1	0
ai_inbound	Order_Status	varchar	-1	0	0	1	0
ai_quotes	QuoteDate	datetime	8	23	3	1	0
ai_quotes	BranchName	varchar	-1	0	0	1	0
ai_quotes	Division	varchar	-1	0	0	1	0
ai_quotes	QuoteNumber	varchar	-1	0	0	1	0
ai_quotes	SalesOrderNumber	varchar	-1	0	0	1	0
ai_quotes	InvoiceNumber	varchar	-1	0	0	1	0
ai_quotes	DebtorAcc	varchar	-1	0	0	1	0
ai_quotes	DebtorName	varchar	-1	0	0	1	0
ai_quotes	RepCode	varchar	-1	0	0	1	0
ai_quotes	RepName	varchar	-1	0	0	1	0
ai_quotes	Transaction_No	varchar	-1	0	0	1	0
ai_quotes	StockCode	varchar	-1	0	0	1	0
ai_quotes	ItemDesc	varchar	-1	0	0	1	0
ai_quotes	Category	varchar	-1	0	0	1	0
ai_quotes	LotNumber	varchar	-1	0	0	1	0
ai_quotes	BrandGrouped	varchar	-1	0	0	1	0
ai_quotes	Brand	varchar	-1	0	0	1	0
ai_quotes	MarketSegment	varchar	-1	0	0	1	0
ai_quotes	QTY	float	8	53	0	1	0
ai_quotes	NettPrice	float	8	53	0	1	0
ai_quotes	LineTotal	float	8	53	0	1	0
ai_quotes	GP	float	8	53	0	1	0
ai_quotes	GPPct	float	8	53	0	1	0
ai_quotes	Probability_Rate	varchar	-1	0	0	1	0
ai_quotes	Version	bigint	8	19	0	1	0
ai_quotes	ProcessedBy	varchar	-1	0	0	1	0
ai_quotes	ProcessedByName	varchar	-1	0	0	1	0
ai_sales	INVDAT_0	datetime	8	23	3	1	0
ai_sales	Month	varchar	-1	0	0	1	0
ai_sales	FIN_QTR	varchar	-1	0	0	1	0
ai_sales	Fin	varchar	-1	0	0	1	0
ai_sales	BPCINV_0	varchar	-1	0	0	1	0
ai_sales	DebtorName	varchar	-1	0	0	1	0
ai_sales	Brand_Grouped	varchar	-1	0	0	1	0
ai_sales	Brand	varchar	-1	0	0	1	0
ai_sales	Market_Segment	varchar	-1	0	0	1	0
ai_sales	Common_Name	varchar	-1	0	0	1	0
ai_sales	Category	varchar	-1	0	0	1	0
ai_sales	RepName	varchar	-1	0	0	1	0
ai_sales	Branch_Name	varchar	-1	0	0	1	0
ai_sales	Division	varchar	-1	0	0	1	0
ai_sales	Business_Division	varchar	-1	0	0	1	0
ai_sales	SO_Type	varchar	-1	0	0	1	0
ai_sales	ProductCode	varchar	-1	0	0	1	0
ai_sales	ProductDescription	varchar	-1	0	0	1	0
ai_sales	InvoiceNumber	varchar	-1	0	0	1	0
ai_sales	GPNETT	float	8	53	0	1	0
ai_sales	GROSSREV	float	8	53	0	1	0
ai_sales	REVNETT	float	8	53	0	1	0
ai_sales	QTY	float	8	53	0	1	0
ai_sales	EnterpriseFlag	varchar	-1	0	0	1	0
ai_sales	NetworkingFlag	varchar	-1	0	0	1	0
ai_sales	SoftwareFlag	varchar	-1	0	0	1	0
ai_stock_age	Datcreated	varchar	-1	0	0	1	0
ai_stock_age	TimeStamp	datetime	8	23	3	1	0
ai_stock_age	Warehouse	varchar	-1	0	0	1	0
ai_stock_age	SITE	varchar	-1	0	0	1	0
ai_stock_age	ProductCategory	varchar	-1	0	0	1	0
ai_stock_age	ProductCode	varchar	-1	0	0	1	0
ai_stock_age	Description	varchar	-1	0	0	1	0
ai_stock_age	BrandGrouped	varchar	-1	0	0	1	0
ai_stock_age	CommonName	varchar	-1	0	0	1	0
ai_stock_age	Lot	varchar	-1	0	0	1	0
ai_stock_age	UNIT_COST_AVG	float	8	53	0	1	0
ai_stock_age	QTY_0-30	bigint	8	19	0	1	0
ai_stock_age	QTY_31-60	bigint	8	19	0	1	0
ai_stock_age	QTY_61-90	bigint	8	19	0	1	0
ai_stock_age	QTY_91-120	bigint	8	19	0	1	0
ai_stock_age	QTY_121-150	bigint	8	19	0	1	0
ai_stock_age	QTY_151-180	bigint	8	19	0	1	0
ai_stock_age	QTY_181-210	bigint	8	19	0	1	0
ai_stock_age	QTY_210+	bigint	8	19	0	1	0
ai_stock_age	VAL_0-30	float	8	53	0	1	0
ai_stock_age	VAL_31-60	float	8	53	0	1	0
ai_stock_age	VAL_60-90	float	8	53	0	1	0
ai_stock_age	VAL_91-120	float	8	53	0	1	0
ai_stock_age	VAL_121-150	float	8	53	0	1	0
ai_stock_age	VAL_151-180	float	8	53	0	1	0
ai_stock_age	VAL_181-210	float	8	53	0	1	0
ai_stock_age	VAL_210+	float	8	53	0	1	0
ai_stock_age	60PlusVal	float	8	53	0	1	0
ai_stock_age	90PlusVal	float	8	53	0	1	0
ai_stock_age	TotalQuantity	bigint	8	19	0	1	0
ai_stock_age	TotalValue	float	8	53	0	1	0
ai_stock_live	Item_Code	varchar	-1	0	0	1	0
ai_stock_live	ITMDES_0	varchar	-1	0	0	1	0
ai_stock_live	PRODCAT_0	varchar	-1	0	0	1	0
ai_stock_live	ZBRND_0	varchar	-1	0	0	1	0
ai_stock_live	ZBUSU_0	varchar	-1	0	0	1	0
ai_stock_live	ZSP1_0	float	8	53	0	1	0
ai_stock_live	ZSP2_0	float	8	53	0	1	0
ai_stock_live	ZSP3_0	float	8	53	0	1	0
ai_stock_live	ZSP4_0	float	8	53	0	1	0
ai_stock_live	ZSP5_0	float	8	53	0	1	0
ai_stock_live	STOFCY_0	varchar	-1	0	0	1	0
ai_stock_live	WRH_0	varchar	-1	0	0	1	0
ai_stock_live	LOT_0	varchar	-1	0	0	1	0
ai_stock_live	SOH_0	float	8	53	0	1	0
ai_stock_live	AST_0	float	8	53	0	1	0
ai_stock_live	RESQTY_0	float	8	53	0	1	0
ai_stock_live	AVC_0	float	8	53	0	1	0
ai_stock_live	LASCST_0	float	8	53	0	1	0
ai_stockpricehist	ProductCode	varchar	-1	0	0	1	0
ai_stockpricehist	ITMDES_0	varchar	-1	0	0	1	0
ai_stockpricehist	PRODCAT_0	varchar	-1	0	0	1	0
ai_stockpricehist	SP1	float	8	53	0	1	0
ai_stockpricehist	SP2	float	8	53	0	1	0
ai_stockpricehist	SP3	float	8	53	0	1	0
ai_stockpricehist	SP4	float	8	53	0	1	0
ai_stockpricehist	SP5	float	8	53	0	1	0
ai_stockpricehist	STOFCY_0	varchar	-1	0	0	1	0
ai_stockpricehist	WRH_0	varchar	-1	0	0	1	0
ai_stockpricehist	LOT_0	varchar	-1	0	0	1	0
ai_stockpricehist	SOH_0	float	8	53	0	1	0
ai_stockpricehist	AST_0	float	8	53	0	1	0
ai_stockpricehist	RESQTY_0	float	8	53	0	1	0
ai_stockpricehist	GLOSHT_0	float	8	53	0	1	0
ai_stockpricehist	AVC_0	float	8	53	0	1	0
ai_stockpricehist	LASCST_0	float	8	53	0	1	0
ai_stockpricehist	DateCreated	varchar	-1	0	0	1	0
pim_product	Id	bigint	8	19	0	1	0
pim_product	Sku	varchar	-1	0	0	1	0
pim_product	Brand	varchar	-1	0	0	1	0
pim_product	Storage_Capacity	varchar	-1	0	0	1	0
pim_product	ZAKNPRO_Amount	varchar	-1	0	0	1	0
pim_product	ZAKNPRO_Currency	varchar	-1	0	0	1	0
pim_product	ZAKNPINPRI_Amount	varchar	-1	0	0	1	0
pim_product	ZAKNPINPRI_Currency	varchar	-1	0	0	1	0
pim_product	ZAKNASUSPRI_Amount	varchar	-1	0	0	1	0
pim_product	ZAKNASUSPRI_Currency	varchar	-1	0	0	1	0
pim_product	CEE1	varchar	-1	0	0	1	0
pim_product	BUYER	varchar	-1	0	0	1	0
pim_product	ZATT1	varchar	-1	0	0	1	0
pim_product	TSICOD4	varchar	-1	0	0	1	0
pim_product	DES1AXX0	varchar	-1	0	0	1	0
pim_product	Marketing_Name	varchar	-1	0	0	1	0
pim_product	Marketing_Description	varchar	-1	0	0	1	0
pim_product	Drive_Interface	varchar	-1	0	0	1	0
pim_product	Drive_Form_Factor	varchar	-1	0	0	1	0
pim_product	Image1	varchar	-1	0	0	1	0
pim_product	Image1_Download	varchar	-1	0	0	1	0
pim_product	BarcodeEAN	varchar	-1	0	0	1	0
pim_product	Barcode_UPC	varchar	-1	0	0	1	0
pim_product	Warranty	varchar	-1	0	0	1	0
pim_product	Marketing_Long_Description	varchar	-1	0	0	1	0
pim_product	Colour	varchar	-1	0	0	1	0
pim_product	Device_Size	varchar	-1	0	0	1	0
pim_product	Bag_Form_Factor	varchar	-1	0	0	1	0
pim_product	Incoming_Bandwidth	varchar	-1	0	0	1	0
pim_product	highlight_feature_1	varchar	-1	0	0	1	0
pim_product	highlight_feature_2	varchar	-1	0	0	1	0
pim_product	highlight_feature_3	varchar	-1	0	0	1	0
pim_product	highlight_feature_4	varchar	-1	0	0	1	0
pim_product	highlight_feature_5	varchar	-1	0	0	1	0
pim_product	highlight_feature_6	varchar	-1	0	0	1	0
pim_product	VGA	bigint	8	19	0	1	0
pim_product	HDMI	bigint	8	19	0	1	0
pim_product	channels	varchar	-1	0	0	1	0
pim_product	SATA_Bays	varchar	-1	0	0	1	0
pim_product	POE	varchar	-1	0	0	1	0
pim_product	Uplink_Port	varchar	-1	0	0	1	0
pim_product	Downlink_Ports	varchar	-1	0	0	1	0
pim_product	Management_Layer	varchar	-1	0	0	1	0
pim_product	Uplink_Ports_Type	varchar	-1	0	0	1	0
pim_product	Switch_Form_Factor	varchar	-1	0	0	1	0
pim_product	Uplink_Ports_Speed	varchar	-1	0	0	1	0
pim_product	Downlink_Ports_Type	varchar	-1	0	0	1	0
pim_product	Downlink_Ports_Speed	varchar	-1	0	0	1	0
pim_product	nextUrl	varchar	-1	0	0	1	0
pim_product	Last_Updated_On_PIM	datetime	8	23	3	1	0
pim_product	Last_Updated_On_PIN	datetime	8	23	3	1	0
pim_product	HS_Code	bigint	8	19	0	1	0
pim_product	Product_Weight	varchar	-1	0	0	1	0"""

        schema = {}
        for line in schema_data.strip().split('\n'):
            parts = line.split('\t')
            if len(parts) >= 3:
                table_name = parts[0]
                column_name = parts[1]
                data_type = parts[2]
                
                if table_name not in schema:
                    schema[table_name] = {
                        "columns": [],
                        "column_count": 0
                    }
                
                schema[table_name]["columns"].append({
                    "name": column_name,
                    "type": data_type,
                    "sql_server_reference": f"[{column_name}]" if any(char in column_name for char in [' ', '-', '_']) else column_name
                })
                schema[table_name]["column_count"] += 1
        
        return schema

    def do_GET(self):
        parsed_path = urlparse(self.path)
        path = parsed_path.path
        query_params = parse_qs(parsed_path.query)

        # Check for pretty formatting
        pretty_format = 'format' in query_params and query_params['format'][0] == 'pretty'
        
        # Set common headers
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

        if path == '/schema':
            response_data = {
                "database_schema": self.database_schema,
                "summary": {
                    "total_tables": len(self.database_schema),
                    "total_columns": sum(table["column_count"] for table in self.database_schema.values()),
                    "database_type": "Microsoft SQL Server"
                },
                "table_details": [
                    {
                        "table_name": table_name,
                        "column_count": table_data["column_count"],
                        "columns": [col["name"] for col in table_data["columns"]]
                    }
                    for table_name, table_data in self.database_schema.items()
                ]
            }

        elif path == '/examples':
            response_data = {
                "sql_examples": self.sql_examples,
                "summary": {
                    "total_examples": len(self.sql_examples),
                    "database_type": "Microsoft SQL Server",
                    "description": "SQL examples converted from SQLite/MySQL to SQL Server syntax"
                },
                "example_categories": {
                    "sales_analysis": [ex for ex in self.sql_examples if "sales" in ex["input"].lower()],
                    "stock_analysis": [ex for ex in self.sql_examples if "stock" in ex["input"].lower() or "inventory" in ex["input"].lower()],
                    "quote_analysis": [ex for ex in self.sql_examples if "quote" in ex["input"].lower()],
                    "supplier_analysis": [ex for ex in self.sql_examples if "supplier" in ex["input"].lower()]
                }
            }

        elif path == '/rules':
            response_data = {
                "business_rules": self.business_rules,
                "summary": {
                    "description": "Business rules and guidelines for querying the database",
                    "database_type": "Microsoft SQL Server",
                    "key_areas": list(self.business_rules.keys())
                },
                "quick_reference": {
                    "main_tables": list(self.business_rules["data_structure"]["tables"].keys()),
                    "key_joins": list(self.business_rules["joining_tables"].keys()),
                    "sql_server_tips": list(self.business_rules["sql_server_notes"].keys())
                }
            }

        elif path == '/':
            # Root endpoint with navigation info
            response_data = {
                "message": "MCP SQL Server - Split Endpoints",
                "version": "2.0",
                "endpoints": {
                    "/schema": "Database schema information (tables, columns, data types)",
                    "/examples": "SQL query examples with input/output pairs",
                    "/rules": "Business rules and guidelines for database queries",
                    "/schema?format=pretty": "Pretty formatted schema output",
                    "/examples?format=pretty": "Pretty formatted examples output",
                    "/rules?format=pretty": "Pretty formatted rules output"
                },
                "database_info": {
                    "type": "Microsoft SQL Server",
                    "port": 8087,
                    "total_tables": len(self.database_schema),
                    "total_examples": len(self.sql_examples),
                    "total_columns": sum(table["column_count"] for table in self.database_schema.values())
                },
                "usage_examples": {
                    "get_schema": "curl http://localhost:8087/schema",
                    "get_examples": "curl http://localhost:8087/examples",
                    "get_rules": "curl http://localhost:8087/rules",
                    "get_pretty": "curl http://localhost:8087/schema?format=pretty"
                }
            }

        else:
            self.send_response(404)
            response_data = {
                "error": "Endpoint not found",
                "available_endpoints": ["/", "/schema", "/examples", "/rules"],
                "tip": "Add ?format=pretty to any endpoint for formatted output"
            }

        # Format and send response
        if pretty_format:
            response_json = json.dumps(response_data, indent=2, ensure_ascii=False)
        else:
            response_json = json.dumps(response_data, ensure_ascii=False)

        self.wfile.write(response_json.encode('utf-8'))

    def do_OPTIONS(self):
        # Handle CORS preflight requests
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def log_message(self, format, *args):
        logger.info(f"{self.address_string()} - {format % args}")


def run_server(host='localhost', port=8087):
    """Run the MCP HTTP server with split endpoints"""
    server_address = (host, port)
    httpd = HTTPServer(server_address, SQLExamplesHandler)
    
    logger.info(f"Starting MCP SQL Server (Split Endpoints) on http://{host}:{port}")
    logger.info(f"Available endpoints:")
    logger.info(f"  - http://{host}:{port}/schema - Database schema information")
    logger.info(f"  - http://{host}:{port}/examples - SQL query examples") 
    logger.info(f"  - http://{host}:{port}/rules - Business rules and guidelines")
    logger.info(f"  - Add ?format=pretty to any endpoint for formatted output")
    
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        logger.info("Server stopped by user")
        httpd.shutdown()


if __name__ == '__main__':
    import sys
    
    # Parse command line arguments
    host = 'localhost'
    port = 8087
    
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except ValueError:
            print(f"Invalid port number: {sys.argv[1]}")
            sys.exit(1)
    
    if len(sys.argv) > 2:
        host = sys.argv[2]
    
    run_server(host, port)