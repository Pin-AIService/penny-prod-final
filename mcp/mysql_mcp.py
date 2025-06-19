#!/usr/bin/env python3
"""
Standalone MCP SQL Server with SSE support
NO Langflow dependencies - pure HTTP API server
"""

import asyncio
import json
import logging
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

import mysql.connector
import pymysql
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Database configuration
DB_CONFIG = {
    "host": "10.51.0.11",
    "user": "root", 
    "password": "P!nnacl3451qaz",
    "database": "pinnacle_inventory_data",
    "port": 3306
}

# Hardcoded SQL query examples
SQL_EXAMPLES = [
    {
        "id": "1",
        "title": "Procurement Lead Time by Supplier with Month Filter and Fast-Moving Stock Flag",
        "sql_query": """
SELECT 
    g.PTHSupplier AS supplier,
    g.PTHProductcode AS product_code,
    MONTH(STR_TO_DATE(g.PODate, '%Y-%m-%d')) AS month,
    COUNT(*) AS replenishment_count,
    AVG(DATEDIFF(g.PTHDate, STR_TO_DATE(g.PODate, '%Y-%m-%d'))) AS avg_lead_time_days,
    CASE 
        WHEN COUNT(*) > 50 THEN 'Fast-Moving'
        ELSE 'Slow-Moving'
    END AS stock_velocity,
    CASE 
        WHEN AVG(DATEDIFF(g.PTHDate, STR_TO_DATE(g.PODate, '%Y-%m-%d'))) > 30 THEN 'Excessive Lead Time'
        ELSE 'Acceptable'
    END AS lead_time_status
FROM grv g
WHERE g.PODate IS NOT NULL AND g.PTHDate IS NOT NULL
GROUP BY supplier, product_code, month;
        """,
        "business_context": "Analyze supplier lead times by month, identifying fast-moving stock and excessive lead times"
    },
    {
        "id": "2",
        "title": "Quotes Converted to Sales Orders",
        "sql_query": """
SELECT 
    COUNT(q.quotedate) AS total_quotes,
    COUNT(s.invdat0) AS converted_sales,
    COUNT(s.invdat0) / NULLIF(COUNT(q.quotedate), 0) * 100 AS conversion_rate_percentage
FROM 
    quotes q
LEFT JOIN 
    sales s 
    ON q.branchname = s.branchname 
    AND q.division = s.division 
    AND q.productcode = s.productcode 
    AND q.debtorname = s.debtorname;
        """,
        "business_context": "Calculate the conversion rate from quotes to sales orders"
    },
    {
        "id": "3",
        "title": "Top Selling Products",
        "sql_query": """
SELECT 
    productcode, 
    SUM(qty) AS total_qty_sold
FROM sales
GROUP BY productcode
ORDER BY total_qty_sold DESC
LIMIT 10;
        """,
        "business_context": "Identify the top 10 products by sales quantity"
    },
    {
        "id": "4",
        "title": "Average Replenishment Lead Time per Product",
        "sql_query": """
SELECT 
    g.PTHProductcode AS product_code,
    AVG(DATEDIFF(g.PTHDate, STR_TO_DATE(g.PODate, '%Y-%m-%d'))) AS avg_replenishment_days
FROM grv g
WHERE g.PODate IS NOT NULL AND g.PTHDate IS NOT NULL
GROUP BY g.PTHProductcode;
        """,
        "business_context": "Calculate the average replenishment lead time for each product"
    },
    {
        "id": "5",
        "title": "Total Value of 100%-Confirmed Opportunity Quotes",
        "sql_query": """
SELECT SUM(linetotal) AS total_confirmed_quote_value
FROM quotes
WHERE probabilityrate LIKE '%100%';
        """,
        "business_context": "Sum the total value of quotes with 100% probability"
    },
    {
        "id": "6",
        "title": "Rank Branches by Gross Sales Revenue",
        "sql_query": """
SELECT 
    branchname,
    SUM(grossrev) AS total_gross_revenue
FROM sales
GROUP BY branchname
ORDER BY total_gross_revenue DESC;
        """,
        "business_context": "Rank branches by total gross sales revenue"
    },
    {
        "id": "7",
        "title": "Suppliers with Largest Delivered Quantity (GRV)",
        "sql_query": """
SELECT 
    PTHSupplier AS supplier,
    SUM(PTHQTY) AS total_qty_delivered
FROM grv
GROUP BY supplier
ORDER BY total_qty_delivered DESC
LIMIT 10;
        """,
        "business_context": "Identify top 10 suppliers by delivered quantity"
    },
    {
        "id": "8",
        "title": "Products with Highest Sales Quantity",
        "sql_query": """
SELECT 
    productcode,
    SUM(qty) AS total_qty_sold
FROM sales
GROUP BY productcode
ORDER BY total_qty_sold DESC
LIMIT 10;
        """,
        "business_context": "List products with the highest sales quantities"
    },
    {
        "id": "9",
        "title": "Quote Conversion Rate (Quotes to Sales / Sales Orders)",
        "sql_query": """
SELECT 
    COUNT(q.quotedate) AS total_quotes,
    COUNT(s.invdat0) AS converted_sales,
    COUNT(s.invdat0) / NULLIF(COUNT(q.quotedate), 0) * 100 AS conversion_rate_percentage
FROM quotes q
LEFT JOIN sales s 
    ON q.branchname = s.branchname 
    AND q.division = s.division 
    AND q.productcode = s.productcode 
    AND q.debtorname = s.debtorname;
        """,
        "business_context": "Measure quote-to-sale conversion rate"
    },
    {
        "id": "10",
        "title": "Average Procurement Lead Time (Days)",
        "sql_query": """
SELECT 
    PTHProductcode AS product_code,
    AVG(DATEDIFF(PTHDate, STR_TO_DATE(PODate, '%Y-%m-%d'))) AS avg_procurement_lead_time_days
FROM grv
WHERE PODate IS NOT NULL AND PTHDate IS NOT NULL
GROUP BY PTHProductcode;
        """,
        "business_context": "Calculate average procurement lead time per product"
    },
    {
        "id": "11",
        "title": "Total Replenishment Lead Time (Days)",
        "sql_query": """
SELECT 
    s.productcode,
    AVG(DATEDIFF(s.invdat0, STR_TO_DATE(g.PODate, '%Y-%m-%d'))) AS avg_total_replenishment_lead_time_days
FROM sales s
JOIN grv g ON s.productcode = g.PTHProductcode
JOIN (
    SELECT 'Durban' AS branchname, 'RSAS' AS site_code
    UNION ALL
    SELECT 'Bloemfontein', 'RSAS'
    UNION ALL
    SELECT 'Port Elizabeth', 'NAMS'
) mapping ON s.branchname = mapping.branchname AND g.PTHSite = mapping.site_code
WHERE 
    g.PODate IS NOT NULL 
    AND s.invdat0 IS NOT NULL
GROUP BY s.productcode;
        """,
        "business_context": "Calculate total replenishment lead time from PO to sale"
    },
    {
        "id": "12",
        "title": "Top 5 Suppliers with Longest Average Lead Times",
        "sql_query": """
SELECT 
    PTHSupplier AS supplier,
    AVG(DATEDIFF(PTHDate, STR_TO_DATE(PODate, '%Y-%m-%d'))) AS avg_lead_time_days
FROM grv
WHERE PODate IS NOT NULL AND PTHDate IS NOT NULL
GROUP BY PTHSupplier
ORDER BY avg_lead_time_days DESC
LIMIT 5;
        """,
        "business_context": "Identify suppliers with the longest average lead times"
    },
    {
        "id": "13",
        "title": "Products at Risk of Stockout in Next 7 Days",
        "sql_query": """
SELECT 
    i.ProductCode,
    i.StockonHand,
    IFNULL(SUM(s.qty), 0) / 7 AS avg_daily_sales,
    i.StockonHand - (IFNULL(SUM(s.qty), 0) / 7) * 7 AS projected_stock_in_7_days
FROM inventory i
LEFT JOIN sales s ON i.ProductCode = s.productcode
    AND s.invdat0 BETWEEN CURDATE() - INTERVAL 30 DAY AND CURDATE()
GROUP BY i.ProductCode, i.StockonHand
HAVING projected_stock_in_7_days < 10
ORDER BY projected_stock_in_7_days ASC;
        """,
        "business_context": "Identify products at risk of stockout in the next 7 days"
    },
    {
        "id": "14",
        "title": "Monthly Sales Revenue Trend per Branch (Last 6 Months)",
        "sql_query": """
SELECT 
    branchname,
    DATE_FORMAT(invdat0, '%Y-%m') AS sales_month,
    SUM(grossrev) AS monthly_revenue
FROM sales
WHERE invdat0 >= DATE_SUB(CURDATE(), INTERVAL 6 MONTH)
GROUP BY branchname, sales_month
ORDER BY branchname, sales_month;
        """,
        "business_context": "Analyze monthly sales revenue trends by branch"
    },
    {
        "id": "15",
        "title": "Average Quote Value by Branch",
        "sql_query": """
SELECT 
    branchname,
    AVG(linetotal) AS avg_quote_value
FROM quotes
GROUP BY branchname
ORDER BY avg_quote_value DESC;
        """,
        "business_context": "Calculate average quote value per branch"
    },
    {
        "id": "16",
        "title": "Products with Highest Average Quoted Price",
        "sql_query": """
SELECT
    productcode,
    AVG(linetotal) / NULLIF(SUM(qty), 0) AS avg_quoted_price
FROM quotes
GROUP BY productcode
ORDER BY avg_quoted_price DESC
LIMIT 10;
        """,
        "business_context": "Identify products with the highest average quoted price"
    },
    {
        "id": "17",
        "title": "Average Time Between Purchase Order and Goods Receipt by Supplier",
        "sql_query": """
SELECT 
    PTHSupplier AS supplier,
    AVG(DATEDIFF(PTHDate, STR_TO_DATE(PODate, '%Y-%m-%d'))) AS avg_po_to_grv_days
FROM grv
WHERE PODate IS NOT NULL AND PTHDate IS NOT NULL
GROUP BY PTHSupplier;
        """,
        "business_context": "Measure average time from PO to goods receipt by supplier"
    },
    {
        "id": "18",
        "title": "Branches with Highest Quote Volume but Low Conversion Rates (below 20%)",
        "sql_query": """
SELECT 
    q.branchname,
    COUNT(q.quotenumber) AS total_quotes,
    COUNT(s.invoicenumber) AS converted_sales,
    (COUNT(s.invoicenumber) / NULLIF(COUNT(q.quotenumber), 0)) * 100 AS conversion_rate_percentage
FROM quotes q
LEFT JOIN sales s ON q.branchname = s.branchname 
    AND q.division = s.division 
    AND q.productcode = s.productcode 
    AND q.debtorname = s.debtorname
GROUP BY q.branchname
HAVING conversion_rate_percentage < 20
ORDER BY total_quotes DESC;
        """,
        "business_context": "Identify branches with high quote volume but low conversion rates"
    },
    {
        "id": "19",
        "title": "Products with Stock Overstock (Qty On Hand > Average Monthly Sales * 2)",
        "sql_query": """
SELECT 
    i.productcode,
    i.qty_on_hand,
    IFNULL(SUM(s.qty) / 30, 0) AS avg_daily_sales,
    i.qty_on_hand / NULLIF(SUM(s.qty) / 30, 0) AS days_of_stock
FROM inventory i
LEFT JOIN sales s ON i.productcode = s.productcode
    AND s.invdat0 BETWEEN CURDATE() - INTERVAL 30 DAY AND CURDATE()
GROUP BY i.productcode, i.qty_on_hand
HAVING days_of_stock > 60
ORDER BY days_of_stock DESC;
        """,
        "business_context": "Identify overstocked products based on sales data"
    },
    {
        "id": "20",
        "title": "Most Frequent Customers by Number of Sales Orders",
        "sql_query": """
SELECT 
    debtorname,
    COUNT(DISTINCT invoicenumber) AS total_orders,
    SUM(grossrev) AS total_revenue
FROM sales
GROUP BY debtorname
ORDER BY total_orders DESC
LIMIT 10;
        """,
        "business_context": "Identify top customers by number of sales orders"
    },
    {
        "id": "21",
        "title": "Average Sales Order Value by Division",
        "sql_query": """
SELECT 
    division,
    AVG(grossrev) AS avg_order_value
FROM sales
GROUP BY division
ORDER BY avg_order_value DESC;
        """,
        "business_context": "Calculate average sales order value by division"
    },
    {
        "id": "22",
        "title": "Products with the Longest Time Between Quote and Sale",
        "sql_query": """
SELECT 
    q.productcode,
    AVG(DATEDIFF(s.invdat0, q.quotedate)) AS avg_days_to_convert,
    MIN(DATEDIFF(s.invdat0, q.quotedate)) AS min_days_to_convert,
    MAX(DATEDIFF(s.invdat0, q.quotedate)) AS max_days_to_convert,
    COUNT(*) AS total_conversions
FROM quotes q
JOIN sales s 
    ON q.productcode = s.productcode
    AND q.debtorname = s.debtorname
    AND q.branchname = s.branchname
    AND s.invdat0 >= q.quotedate
    AND s.invdat0 <= DATE_ADD(q.quotedate, INTERVAL 60 DAY)
GROUP BY q.productcode
ORDER BY avg_days_to_convert DESC
LIMIT 10;
        """,
        "business_context": "Measure time from quote to sale for products"
    },
    {
        "id": "23",
        "title": "Average Sales Quantity per Branch by Month",
        "sql_query": """
SELECT 
    branchname,
    MONTH(invdat0) AS sale_month,
    AVG(qty) AS avg_monthly_qty_sold
FROM sales
WHERE invdat0 BETWEEN '2023-01-01' AND '2023-12-31'
GROUP BY branchname, sale_month
ORDER BY branchname, sale_month;
        """,
        "business_context": "Analyze average sales quantity by branch and month"
    },
    {
        "id": "24",
        "title": "Top 5 Most Profitable Products by Gross Revenue",
        "sql_query": """
SELECT 
    productcode,
    SUM(grossrev) AS total_gross_revenue
FROM sales
GROUP BY productcode
ORDER BY total_gross_revenue DESC
LIMIT 5;
        """,
        "business_context": "Identify top 5 products by gross revenue"
    },
    {
        "id": "25",
        "title": "Inventory Stock Aging: Days Since Last Recorded Date",
        "sql_query": """
SELECT 
    productcode,
    DATEDIFF(CURDATE(), DateRecorded) AS days_since_recorded,
    StockonHand
FROM inventory
ORDER BY days_since_recorded DESC
LIMIT 10;
        """,
        "business_context": "Identify oldest inventory stock by last recorded date"
    },
    {
        "id": "26",
        "title": "Branches with Lowest Average Sales Price per Product",
        "sql_query": """
SELECT 
    s.branchname,
    s.productcode,
    AVG(i.SellingPrice1) AS avg_branch_price,
    (SELECT AVG(SellingPrice1) FROM inventory WHERE productcode = s.productcode) AS avg_product_price
FROM sales s
JOIN inventory i ON s.productcode = i.productcode
GROUP BY s.branchname, s.productcode
HAVING avg_branch_price < avg_product_price
ORDER BY avg_branch_price ASC
LIMIT 10;
        """,
        "business_context": "Identify branches with lower-than-average sales prices"
    },
    {
        "id": "27",
        "title": "Monthly Purchase Order Counts per Supplier",
        "sql_query": """
SELECT 
    PTHSupplier,
    MONTH(STR_TO_DATE(PODate, '%Y-%m-%d')) AS po_month,
    COUNT(*) AS po_count
FROM grv
WHERE PODate IS NOT NULL
GROUP BY PTHSupplier, po_month
ORDER BY PTHSupplier, po_month;
        """,
        "business_context": "Analyze monthly purchase order counts by supplier"
    },
    {
        "id": "28",
        "title": "Sales Return Rate per Product",
        "sql_query": """
SELECT 
    productcode,
    SUM(returned_qty) AS total_returned,
    SUM(qty) AS total_sold,
    (SUM(returned_qty) / NULLIF(SUM(qty), 0)) * 100 AS return_rate_percentage
FROM sales
GROUP BY productcode
HAVING return_rate_percentage > 5
ORDER BY return_rate_percentage DESC;
        """,
        "business_context": "Calculate sales return rate per product"
    },
    {
        "id": "29",
        "title": "Total Cost Value of Inventory by Warehouse",
        "sql_query": """
SELECT 
    Warehouse,
    SUM(StockonHand * AverageCost) AS total_inventory_cost
FROM inventory
GROUP BY Warehouse
ORDER BY total_inventory_cost DESC;
        """,
        "business_context": "Calculate total inventory cost by warehouse"
    },
    {
        "id": "30",
        "title": "Average Selling Price vs. Average Cost by Product",
        "sql_query": """
SELECT 
    productcode,
    AVG(SellingPrice1) AS avg_selling_price,
    AVG(AverageCost) AS avg_cost,
    AVG(SellingPrice1) - AVG(AverageCost) AS avg_margin
FROM inventory
GROUP BY productcode
ORDER BY avg_margin DESC
LIMIT 10;
        """,
        "business_context": "Compare selling price and cost per product"
    },
    {
        "id": "31",
        "title": "Products with Negative Stock Available",
        "sql_query": """
SELECT 
    productcode,
    StockonHand,
    Available
FROM inventory
WHERE Available < 0
ORDER BY Available ASC;
        """,
        "business_context": "Identify products with negative available stock"
    },
    {
        "id": "32",
        "title": "Average Quote to Sale Conversion Rate per Branch",
        "sql_query": """
SELECT 
    q.branchname,
    COUNT(q.quotedate) AS total_quotes,
    COUNT(s.invdat0) AS converted_sales,
    COUNT(s.invdat0) / NULLIF(COUNT(q.quotedate), 0) * 100 AS conversion_rate_percentage
FROM quotes q
LEFT JOIN sales s 
    ON q.branchname = s.branchname 
    AND q.division = s.division 
    AND q.productcode = s.productcode 
    AND q.debtorname = s.debtorname
GROUP BY q.branchname
ORDER BY conversion_rate_percentage DESC;
        """,
        "business_context": "Calculate average quote-to-sale conversion rate by branch"
    }
]

# FastAPI app
app = FastAPI(title="SQL Server API", description="SQL Query Execution with SSE and Example Queries")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Store query results for SSE
query_results: Dict[str, Any] = {}

class QueryRequest(BaseModel):
    query: Optional[str] = None
    session_id: Optional[str] = None
    example_id: Optional[str] = None

class QueryResult(BaseModel):
    success: bool
    data: Optional[List[Dict]] = None
    columns: Optional[List[str]] = None
    row_count: Optional[int] = None
    error: Optional[str] = None
    execution_time: Optional[float] = None
    timestamp: str
    title: Optional[str] = None
    business_context: Optional[str] = None

def get_database_connection():
    """Get database connection with fallback drivers"""
    try:
        # Try mysql.connector first
        import mysql.connector
        return mysql.connector.connect(**DB_CONFIG)
    except ImportError:
        try:
            # Fallback to pymysql
            import pymysql
            return pymysql.connect(**DB_CONFIG)
        except ImportError:
            raise ImportError("No MySQL driver available. Install mysql-connector-python or pymysql")

def execute_sql_query(query: str, title: Optional[str] = None, business_context: Optional[str] = None) -> QueryResult:
    """Execute SQL query and return results"""
    start_time = datetime.now()
    
    try:
        # Clean the query - remove markdown code blocks and formatting
        cleaned_query = query.strip()
        
        # Remove markdown code blocks
        if cleaned_query.startswith('```sql'):
            cleaned_query = cleaned_query[6:]
        elif cleaned_query.startswith('```'):
            cleaned_query = cleaned_query[3:]
        
        if cleaned_query.endswith('```'):
            cleaned_query = cleaned_query[:-3]
        
        # Remove backticks and clean whitespace
        cleaned_query = cleaned_query.replace('`', '').strip()
        
        # Validate query
        if not cleaned_query:
            raise ValueError("Empty query after cleaning")
        
        connection = get_database_connection()
        cursor = connection.cursor(dictionary=True) if hasattr(connection, 'cursor') else connection.cursor()
        
        # Execute query
        cursor.execute(cleaned_query)
        
        # Get results
        if cleaned_query.strip().upper().startswith(('SELECT', 'SHOW', 'DESCRIBE', 'EXPLAIN')):
            if hasattr(cursor, 'fetchall'):
                rows = cursor.fetchall()
            else:
                # Handle pymysql cursor
                rows = []
                columns = [desc[0] for desc in cursor.description] if cursor.description else []
                for row in cursor.fetchall():
                    if isinstance(row, tuple):
                        rows.append(dict(zip(columns, row)))
                    else:
                        rows.append(row)
            
            columns = list(rows[0].keys()) if rows else []
            data = rows
            row_count = len(rows)
        else:
            # For INSERT, UPDATE, DELETE, etc.
            connection.commit()
            data = []
            columns = []
            row_count = cursor.rowcount
        
        cursor.close()
        connection.close()
        
        execution_time = (datetime.now() - start_time).total_seconds()
        
        return QueryResult(
            success=True,
            data=data,
            columns=columns,
            row_count=row_count,
            execution_time=execution_time,
            timestamp=datetime.now().isoformat(),
            title=title,
            business_context=business_context
        )
        
    except Exception as e:
        execution_time = (datetime.now() - start_time).total_seconds()
        return QueryResult(
            success=False,
            error=str(e),
            execution_time=execution_time,
            timestamp=datetime.now().isoformat(),
            title=title,
            business_context=business_context
        )

# API Routes
@app.get("/")
async def root():
    return {
        "message": "MCP SQL Server API", 
        "status": "running",
        "endpoints": {
            "query": "POST /query",
            "events": "GET /events?session_id=xxx",
            "health": "GET /health",
            "tables": "GET /tables",
            "examples": "GET /examples"
        }
    }

@app.get("/health")
async def health_check():
    try:
        connection = get_database_connection()
        connection.close()
        return {"status": "healthy", "database": "connected"}
    except Exception as e:
        return {"status": "unhealthy", "database": "disconnected", "error": str(e)}

@app.get("/examples")
async def get_examples():
    """Return list of example SQL queries"""
    return {
        "examples": [
            {
                "id": example["id"],
                "title": example["title"],
                "sql_query": example["sql_query"].strip(),
                "business_context": example["business_context"]
            }
            for example in SQL_EXAMPLES
        ]
    }

@app.post("/query")
async def execute_query(request: QueryRequest):
    """Execute SQL query endpoint"""
    session_id = request.session_id or str(uuid.uuid4())
    
    # Check if example_id is provided
    if request.example_id:
        # Find the example query
        example = next((ex for ex in SQL_EXAMPLES if ex["id"] == request.example_id), None)
        if not example:
            raise HTTPException(status_code=404, detail=f"Example ID {request.example_id} not found")
        query = example["sql_query"]
        title = example["title"]
        business_context = example["business_context"]
    else:
        if not request.query:
            raise HTTPException(status_code=400, detail="Query or example_id must be provided")
        query = request.query
        title = None
        business_context = None
    
    result = execute_sql_query(query, title, business_context)
    
    # Store result for SSE streaming
    query_results[session_id] = {
        "query": query,
        "result": result.dict(),
        "timestamp": datetime.now().isoformat()
    }
    
    return {
        "session_id": session_id,
        "result": result.dict(),
        "sse_url": f"/events?session_id={session_id}"
    }

@app.get("/events")
async def sse_endpoint(request: Request):
    """Server-Sent Events endpoint"""
    query_params = dict(request.query_params)
    session_id = query_params.get("session_id")
    
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id is required")
    
    async def event_generator():
        try:
            # Send connection event
            yield f"data: {json.dumps({'type': 'connected', 'session_id': session_id, 'timestamp': datetime.now().isoformat()})}\n\n"
            
            # Check for existing results
            if session_id in query_results:
                result_data = query_results[session_id]
                yield f"data: {json.dumps({'type': 'query_result', 'data': result_data})}\n\n"
            
            # Keep connection alive
            for i in range(120):  # 2 minutes
                await asyncio.sleep(1)
                
                # Check for new results
                if session_id in query_results:
                    result_data = query_results[session_id]
                    yield f"data: {json.dumps({'type': 'query_result', 'data': result_data})}\n\n"
                    del query_results[session_id]
                
                # Heartbeat every 10 seconds
                if i % 10 == 0:
                    yield f"data: {json.dumps({'type': 'heartbeat', 'timestamp': datetime.now().isoformat()})}\n\n"
                
        except Exception as e:
            logger.error(f"SSE error: {e}")
            yield f"data: {json.dumps({'type': 'error', 'error': str(e)})}\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
        }
    )

@app.get("/tables")
async def list_tables():
    """List all tables"""
    result = execute_sql_query("SHOW TABLES")
    return result.dict()

@app.get("/tables/{table_name}/schema")
async def get_table_schema(table_name: str):
    """Get table schema"""
    result = execute_sql_query(f"DESCRIBE {table_name}")
    return result.dict()

if __name__ == "__main__":
    import uvicorn
    
    print("""
    🚀 Starting MCP SQL Server...
    
    Install: pip install fastapi uvicorn mysql-connector-python pymysql
    
    Server endpoints:
    - API: http://localhost:8088
    - Health: http://localhost:8088/health
    - SSE: http://localhost:8088/events?session_id=YOUR_ID
    - Examples: http://localhost:8088/examples
    """)
    
    uvicorn.run(app, host="0.0.0.0", port=8088, log_level="info")