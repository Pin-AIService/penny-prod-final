#!/usr/bin/env python3
"""
Standalone MCP SQL Server with SSE support - Microsoft SQL Server Edition (pymssql version)
"""

import asyncio
import json
import logging
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

import pymssql
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Database configuration for Microsoft SQL Server
DB_CONFIG = {
    "server": "10.52.0.6",
    "database": "bi_sync_data",
    "user": "sa",
    "password": "P!nnacl3451qaz",
    "port": 1433
}

# Hardcoded SQL query examples (updated for SQL Server syntax)
SQL_EXAMPLES = [
    {
        "id": "1",
        "title": "Top 10 Products by Sales Quantity",
        "sql_query": """
SELECT TOP 10
    productcode, 
    SUM(qty) AS total_qty_sold
FROM sales
GROUP BY productcode
ORDER BY total_qty_sold DESC;
        """,
        "business_context": "Identify the top 10 products by sales quantity"
    },
    {
        "id": "2",
        "title": "Rank Branches by Gross Sales Revenue",
        "sql_query": """
SELECT 
    branch_name,
    SUM(grossrev) AS total_gross_revenue
FROM sales
GROUP BY branch_name
ORDER BY total_gross_revenue DESC;
        """,
        "business_context": "Rank branches by total gross sales revenue"
    },
    {
        "id": "3",
        "title": "Average Replenishment Lead Time per Product",
        "sql_query": """
SELECT 
    g.PTHProductcode AS product_code,
    AVG(DATEDIFF(day, CAST(g.PODate AS DATE), g.PTHDate)) AS avg_replenishment_days
FROM grv g
WHERE g.PODate IS NOT NULL AND g.PTHDate IS NOT NULL
GROUP BY g.PTHProductcode;
        """,
        "business_context": "Calculate the average replenishment lead time for each product"
    },
    {
        "id": "4",
        "title": "Quote Conversion Rate",
        "sql_query": """
SELECT 
    COUNT(q.quotedate) AS total_quotes,
    COUNT(s.invdat0) AS converted_sales,
    CASE 
        WHEN COUNT(q.quotedate) = 0 THEN 0
        ELSE COUNT(s.invdat0) * 100.0 / COUNT(q.quotedate)
    END AS conversion_rate_percentage
FROM quotes q
LEFT JOIN sales s 
    ON q.branch_name = s.branch_name 
    AND q.division = s.division 
    AND q.productcode = s.productcode 
    AND q.debtorname = s.debtorname;
        """,
        "business_context": "Calculate the conversion rate from quotes to sales orders"
    },
    {
        "id": "5",
        "title": "Top 5 Most Profitable Products by Gross Revenue",
        "sql_query": """
SELECT TOP 5
    productcode,
    SUM(grossrev) AS total_gross_revenue
FROM sales
GROUP BY productcode
ORDER BY total_gross_revenue DESC;
        """,
        "business_context": "Identify top 5 products by gross revenue"
    }
]

# FastAPI app
app = FastAPI(title="SQL Server API", description="SQL Query Execution with SSE and Example Queries - Microsoft SQL Server (pymssql)")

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
    """Get database connection to Microsoft SQL Server using pymssql"""
    try:
        return pymssql.connect(
            server=f"{DB_CONFIG['server']}:{DB_CONFIG['port']}",
            user=DB_CONFIG['user'],
            password=DB_CONFIG['password'],
            database=DB_CONFIG['database'],
            timeout=30,
            login_timeout=30
        )
    except Exception as e:
        logger.error(f"Database connection error: {e}")
        raise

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
        cursor = connection.cursor()
        
        # Execute query
        cursor.execute(cleaned_query)
        
        # Get results
        if cleaned_query.strip().upper().startswith(('SELECT', 'WITH', 'SHOW', 'DESCRIBE', 'EXPLAIN')):
            columns = [column[0] for column in cursor.description] if cursor.description else []
            rows = cursor.fetchall()
            
            # Convert rows to dictionaries
            data = []
            for row in rows:
                row_dict = {}
                for i, value in enumerate(row):
                    # Handle datetime objects
                    if hasattr(value, 'isoformat'):
                        row_dict[columns[i]] = value.isoformat()
                    else:
                        row_dict[columns[i]] = value
                data.append(row_dict)
            
            row_count = len(data)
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
        "message": "MCP SQL Server API - Microsoft SQL Server (pymssql)", 
        "status": "running",
        "database_type": "Microsoft SQL Server",
        "driver": "pymssql",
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
        cursor = connection.cursor()
        cursor.execute("SELECT 1")
        cursor.close()
        connection.close()
        return {"status": "healthy", "database": "connected", "type": "Microsoft SQL Server", "driver": "pymssql"}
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
    result = execute_sql_query("SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_TYPE = 'BASE TABLE'")
    return result.dict()

@app.get("/tables/{table_name}/schema")
async def get_table_schema(table_name: str):
    """Get table schema"""
    result = execute_sql_query(f"""
        SELECT 
            COLUMN_NAME,
            DATA_TYPE,
            IS_NULLABLE,
            COLUMN_DEFAULT,
            CHARACTER_MAXIMUM_LENGTH
        FROM INFORMATION_SCHEMA.COLUMNS 
        WHERE TABLE_NAME = '{table_name}'
        ORDER BY ORDINAL_POSITION
    """)
    return result.dict()

if __name__ == "__main__":
    import uvicorn
    
    print("""
     Starting MCP SQL Server (Microsoft SQL Server Edition with pymssql)...
    
    Install: pip install fastapi uvicorn pymssql pandas pydantic
    
    Requirements:
    - pymssql Python package (no ODBC driver needed)
    - Microsoft SQL Server connection
    
    Server endpoints:
    - API: http://localhost:8089
    - Health: http://localhost:8089/health
    - SSE: http://localhost:8089/events?session_id=YOUR_ID
    - Examples: http://localhost:8089/examples
    - Tables: http://localhost:8089/tables
    
    Database Configuration:
    - Server: 10.52.0.6:1433
    - Database: bi_sync_data
    - User: sa
    """)
    
    uvicorn.run(app, host="0.0.0.0", port=8089, log_level="info")