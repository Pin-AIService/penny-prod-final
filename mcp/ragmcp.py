"""
MCP Document Processing Server
- Processes uploaded documents (PDF, TXT, CSV, DOCX)
- Analyzes user questions through documents first
- Performs database schema analysis
- Returns optimized SQL queries as responses
- Simple, focused approach that actually works
"""

import os
import re
import json
import hashlib
import pandas as pd
import mysql.connector
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path
import asyncio
from concurrent.futures import ThreadPoolExecutor

# FastAPI and async
from fastapi import FastAPI, File, UploadFile, HTTPException, BackgroundTasks, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

# Document processing
import PyPDF2
import docx
from langchain.text_splitter import RecursiveCharacterTextSplitter

# Initialize FastAPI app
app = FastAPI(title="MCP Document Processing Server", version="1.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configuration
class Config:
    UPLOAD_DIR = Path("./documents")
    CHUNK_SIZE = 1000
    CHUNK_OVERLAP = 200
    
    # MySQL Database Configuration
    MYSQL_HOST = "10.51.0.11"
    MYSQL_PORT = 3306
    MYSQL_DATABASE = "pinnacle_inventory_data"
    MYSQL_USER = os.getenv("MYSQL_USER", "root")
    MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")

config = Config()

# Ensure directories exist
config.UPLOAD_DIR.mkdir(exist_ok=True)

# In-memory storage
document_store = {
    "documents": {},  # doc_id -> document content and metadata
    "processed_content": {},  # doc_id -> processed text chunks
    "business_rules": [],  # extracted business rules
    "sql_examples": [],  # extracted SQL examples
    "table_info": {}  # database schema information
}

# Thread pool for processing
executor = ThreadPoolExecutor(max_workers=4)

# Request/Response models
class QuestionRequest(BaseModel):
    question: str
    include_sql: bool = True
    max_context_chunks: int = 5

class QuestionResponse(BaseModel):
    question: str
    document_context: List[Dict[str, Any]]
    business_rules: List[str]
    sql_examples: List[str]
    database_schema: Dict[str, Any]
    generated_sql: Optional[str]
    analysis: str
    confidence: float

class DocumentUploadResponse(BaseModel):
    document_id: str
    filename: str
    status: str
    chunks_created: int
    business_rules_found: int
    sql_examples_found: int

# Database connection management
def get_database_connection():
    """Get MySQL database connection"""
    try:
        connection = mysql.connector.connect(
            host=config.MYSQL_HOST,
            port=config.MYSQL_PORT,
            database=config.MYSQL_DATABASE,
            user=config.MYSQL_USER,
            password=config.MYSQL_PASSWORD,
            autocommit=True
        )
        return connection
    except Exception as e:
        print(f"Database connection error: {e}")
        return None

def get_database_schema():
    """Get database schema information"""
    try:
        connection = get_database_connection()
        if not connection:
            return {}
        
        cursor = connection.cursor(dictionary=True)
        
        # Get all tables
        cursor.execute("SHOW TABLES")
        tables = cursor.fetchall()
        
        schema_info = {}
        
        for table_row in tables:
            table_name = list(table_row.values())[0]
            
            # Get table schema
            cursor.execute(f"DESCRIBE {table_name}")
            columns = cursor.fetchall()
            
            # Get sample data
            cursor.execute(f"SELECT * FROM {table_name} LIMIT 3")
            sample_data = cursor.fetchall()
            
            schema_info[table_name] = {
                "columns": columns,
                "sample_data": sample_data,
                "column_names": [col["Field"] for col in columns]
            }
        
        cursor.close()
        connection.close()
        
        return schema_info
        
    except Exception as e:
        print(f"Schema retrieval error: {e}")
        return {}

# Document processing functions
def extract_text_from_pdf(file_path: Path) -> str:
    """Extract text from PDF file"""
    text = ""
    try:
        with open(file_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            for page in pdf_reader.pages:
                text += page.extract_text() + "\n"
    except Exception as e:
        raise Exception(f"Error reading PDF: {str(e)}")
    return text

def extract_text_from_docx(file_path: Path) -> str:
    """Extract text from DOCX file"""
    try:
        doc = docx.Document(file_path)
        text = "\n".join([paragraph.text for paragraph in doc.paragraphs])
    except Exception as e:
        raise Exception(f"Error reading DOCX: {str(e)}")
    return text

def extract_text_from_csv(file_path: Path) -> str:
    """Extract text and structure from CSV file"""
    try:
        df = pd.read_csv(file_path)
        text = f"CSV File Analysis: {file_path.name}\n\n"
        text += f"Columns: {', '.join(df.columns)}\n"
        text += f"Row Count: {len(df)}\n\n"
        
        # Add column analysis
        for col in df.columns:
            unique_count = df[col].nunique()
            text += f"{col}: {unique_count} unique values\n"
            if unique_count < 20:
                sample_values = df[col].dropna().unique()[:10]
                text += f"  Sample values: {', '.join(map(str, sample_values))}\n"
        
        text += f"\nFirst 5 rows:\n{df.head().to_string()}\n"
        return text
        
    except Exception as e:
        raise Exception(f"Error reading CSV: {str(e)}")

def extract_business_rules(text: str) -> List[str]:
    """Extract business rules and policies from text"""
    rules = []
    
    # Enhanced patterns for business rules
    rule_patterns = [
        r"(?i)(must|should|shall|required|mandatory|need to|have to)\s+[^.!?]+[.!?]",
        r"(?i)(rule|policy|requirement|constraint|condition|guideline):\s*[^.!?]+[.!?]",
        r"(?i)(always|never|only|exclusively)\s+[^.!?]+[.!?]",
        r"(?i)(minimum|maximum|at least|no more than|limit)\s+[^.!?]+[.!?]",
        r"(?i)(approved|approval|authorize|permission)\s+[^.!?]+[.!?]",
        r"(?i)(target|goal|objective|kpi)\s*[:]\s*[^.!?]+[.!?]",
        r"(?i)(performance|metric|benchmark)\s+[^.!?]+[.!?]"
    ]
    
    for pattern in rule_patterns:
        matches = re.findall(pattern, text, re.MULTILINE)
        for match in matches:
            if isinstance(match, tuple):
                rule = ' '.join(match)
            else:
                rule = match
            rule = rule.strip()
            if len(rule) > 15 and rule not in rules:
                rules.append(rule)
    
    return rules[:25]  # Return top 25 rules

def extract_sql_examples(text: str) -> List[str]:
    """Extract SQL examples from text"""
    sql_examples = []
    
    # SQL pattern matching
    sql_patterns = [
        r"(?i)(SELECT\s+[^;]+;)",
        r"(?i)(INSERT\s+INTO\s+[^;]+;)",
        r"(?i)(UPDATE\s+[^;]+;)",
        r"(?i)(DELETE\s+FROM\s+[^;]+;)",
        r"(?i)(CREATE\s+TABLE\s+[^;]+;)"
    ]
    
    for pattern in sql_patterns:
        matches = re.findall(pattern, text, re.MULTILINE | re.DOTALL)
        for match in matches:
            sql = match.strip()
            if len(sql) > 20:  # Filter meaningful SQL
                sql = re.sub(r'\s+', ' ', sql)  # Normalize whitespace
                sql_examples.append(sql)
    
    return list(set(sql_examples))[:15]

def chunk_text(text: str, doc_id: str) -> List[Dict[str, Any]]:
    """Split text into searchable chunks"""
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=config.CHUNK_SIZE,
        chunk_overlap=config.CHUNK_OVERLAP,
        length_function=len,
        separators=["\n\n", "\n", ". ", " ", ""]
    )
    
    chunks = text_splitter.split_text(text)
    
    chunk_objects = []
    for i, chunk in enumerate(chunks):
        chunk_obj = {
            "id": f"{doc_id}_chunk_{i}",
            "text": chunk,
            "document_id": doc_id,
            "chunk_index": i,
            "keywords": extract_keywords(chunk)
        }
        chunk_objects.append(chunk_obj)
    
    return chunk_objects

def extract_keywords(text: str) -> List[str]:
    """Extract keywords from text chunk"""
    # Simple keyword extraction
    words = re.findall(r'\b[a-zA-Z]{3,}\b', text.lower())
    
    # Common business terms
    business_terms = [
        'branch', 'performance', 'sales', 'revenue', 'target', 'goal',
        'customer', 'order', 'inventory', 'product', 'service', 'quality',
        'manager', 'team', 'department', 'region', 'quarter', 'annual',
        'profit', 'cost', 'budget', 'forecast', 'analysis', 'report'
    ]
    
    keywords = []
    for word in words:
        if word in business_terms or len(word) > 5:
            if word not in keywords:
                keywords.append(word)
    
    return keywords[:10]

def search_documents(query: str, max_results: int = 5) -> List[Dict[str, Any]]:
    """Search through processed documents"""
    query_words = query.lower().split()
    results = []
    
    for doc_id, chunks in document_store["processed_content"].items():
        for chunk in chunks:
            score = 0
            chunk_text_lower = chunk["text"].lower()
            
            # Calculate relevance score
            for word in query_words:
                if word in chunk_text_lower:
                    score += 1
                if word in chunk["keywords"]:
                    score += 2
            
            if score > 0:
                results.append({
                    "chunk": chunk,
                    "score": score,
                    "document_id": doc_id,
                    "filename": document_store["documents"].get(doc_id, {}).get("filename", "Unknown")
                })
    
    # Sort by score and return top results
    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:max_results]

def analyze_question_context(question: str) -> Dict[str, Any]:
    """Analyze question to understand what data is needed"""
    question_lower = question.lower()
    
    analysis = {
        "query_type": "unknown",
        "entities": [],
        "time_periods": [],
        "metrics": [],
        "suggested_tables": [],
        "suggested_columns": []
    }
    
    # Query type detection
    if any(word in question_lower for word in ["compare", "comparison", "versus", "vs"]):
        analysis["query_type"] = "comparison"
    elif any(word in question_lower for word in ["trend", "over time", "years", "months"]):
        analysis["query_type"] = "trend"
    elif any(word in question_lower for word in ["top", "best", "highest", "lowest"]):
        analysis["query_type"] = "ranking"
    elif any(word in question_lower for word in ["total", "sum", "count", "how many"]):
        analysis["query_type"] = "aggregation"
    
    # Entity extraction
    if "midrand" in question_lower:
        analysis["entities"].append("Midrand")
        analysis["suggested_columns"].append("branchname")
    
    # Time period extraction
    time_patterns = [
        r"(\d{4})",  # Years
        r"(previous|last|past)\s+(year|years|month|months|quarter)",
        r"(this|current)\s+(year|month|quarter)"
    ]
    
    for pattern in time_patterns:
        matches = re.findall(pattern, question_lower)
        analysis["time_periods"].extend([match if isinstance(match, str) else ' '.join(match) for match in matches])
    
    # Metric extraction
    metric_keywords = ["performance", "sales", "revenue", "profit", "growth", "target"]
    for keyword in metric_keywords:
        if keyword in question_lower:
            analysis["metrics"].append(keyword)
    
    # Table suggestions based on content
    if any(word in question_lower for word in ["sales", "revenue", "branch", "performance"]):
        analysis["suggested_tables"].append("sales")
    if any(word in question_lower for word in ["inventory", "stock", "product"]):
        analysis["suggested_tables"].append("inventory")
    if any(word in question_lower for word in ["quote", "quotation"]):
        analysis["suggested_tables"].append("quotes")
    
    return analysis

def generate_sql_query(question: str, context: Dict[str, Any], schema: Dict[str, Any]) -> Tuple[str, float]:
    """Generate SQL query based on question and context"""
    
    question_analysis = analyze_question_context(question)
    
    # Start building SQL
    sql_parts = []
    confidence = 0.5
    
    # Determine main table
    main_table = None
    if question_analysis["suggested_tables"]:
        main_table = question_analysis["suggested_tables"][0]
    elif "sales" in schema:
        main_table = "sales"  # Default to sales table
    
    if not main_table or main_table not in schema:
        return "-- Unable to determine appropriate table for query", 0.1
    
    table_schema = schema[main_table]
    column_names = table_schema["column_names"]
    
    # Build SELECT clause
    if question_analysis["query_type"] == "aggregation":
        if "count" in question.lower():
            sql_parts.append(f"SELECT COUNT(*) as total_count")
        elif any(metric in question.lower() for metric in ["revenue", "sales", "total"]):
            # Look for numeric columns that might be revenue
            numeric_cols = [col for col in column_names if any(term in col.lower() for term in ["amount", "total", "revenue", "value"])]
            if numeric_cols:
                sql_parts.append(f"SELECT SUM({numeric_cols[0]}) as total_{numeric_cols[0]}")
            else:
                sql_parts.append("SELECT COUNT(*) as total_count")
        confidence += 0.2
    elif question_analysis["query_type"] == "comparison" or question_analysis["query_type"] == "trend":
        # Group by time periods
        if "fin" in column_names:
            sql_parts.append(f"SELECT fin, COUNT(*) as count")
        elif "Month" in column_names:
            sql_parts.append(f"SELECT Month, COUNT(*) as count")
        else:
            sql_parts.append("SELECT *")
        confidence += 0.3
    elif question_analysis["query_type"] == "ranking":
        sql_parts.append("SELECT *")
        confidence += 0.2
    else:
        sql_parts.append("SELECT *")
    
    # FROM clause
    sql_parts.append(f"FROM {main_table}")
    
    # WHERE clause
    where_conditions = []
    
    # Add entity filters
    for entity in question_analysis["entities"]:
        if "branchname" in column_names and entity.lower() == "midrand":
            where_conditions.append("branchname = 'Midrand'")
            confidence += 0.3
    
    if where_conditions:
        sql_parts.append("WHERE " + " AND ".join(where_conditions))
    
    # GROUP BY clause for aggregations
    if question_analysis["query_type"] in ["comparison", "trend"]:
        if "fin" in column_names:
            sql_parts.append("GROUP BY fin")
        elif "Month" in column_names:
            sql_parts.append("GROUP BY Month")
    
    # ORDER BY clause
    if question_analysis["query_type"] == "trend":
        if "fin" in column_names:
            sql_parts.append("ORDER BY fin")
        elif "invdat0" in column_names:
            sql_parts.append("ORDER BY invdat0")
    elif question_analysis["query_type"] == "ranking":
        # Order by numeric column if available
        numeric_cols = [col for col in column_names if any(term in col.lower() for term in ["amount", "total", "revenue", "value"])]
        if numeric_cols:
            sql_parts.append(f"ORDER BY {numeric_cols[0]} DESC")
    
    # Add LIMIT for ranking queries
    if question_analysis["query_type"] == "ranking":
        sql_parts.append("LIMIT 10")
    
    final_sql = "\n".join(sql_parts) + ";"
    
    return final_sql, min(confidence, 0.9)

# API Endpoints
@app.on_event("startup")
async def startup_event():
    """Initialize server"""
    # Load database schema
    document_store["table_info"] = get_database_schema()
    print("Document Processing Server initialized")
    print(f"Database tables loaded: {list(document_store['table_info'].keys())}")

@app.get("/")
async def root():
    """Health check"""
    return {
        "status": "running",
        "service": "MCP Document Processing Server",
        "version": "1.0.0",
        "documents_loaded": len(document_store["documents"]),
        "business_rules": len(document_store["business_rules"]),
        "sql_examples": len(document_store["sql_examples"]),
        "database_tables": list(document_store["table_info"].keys())
    }

@app.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    description: str = Form("")
):
    """Upload and process a document"""
    
    # Validate file type
    file_extension = file.filename.split('.')[-1].lower()
    supported_types = ["pdf", "txt", "csv", "docx"]
    
    if file_extension not in supported_types:
        raise HTTPException(400, f"Unsupported file type. Supported: {supported_types}")
    
    # Save file
    file_path = config.UPLOAD_DIR / file.filename
    content = await file.read()
    
    with open(file_path, "wb") as f:
        f.write(content)
    
    # Generate document ID
    doc_id = hashlib.md5(content).hexdigest()
    
    # Process document in background
    background_tasks.add_task(process_document_async, file_path, file_extension, doc_id, description)
    
    return DocumentUploadResponse(
        document_id=doc_id,
        filename=file.filename,
        status="processing",
        chunks_created=0,
        business_rules_found=0,
        sql_examples_found=0
    )

async def process_document_async(file_path: Path, file_type: str, doc_id: str, description: str):
    """Process document asynchronously"""
    try:
        # Extract text based on file type
        if file_type == "pdf":
            text = extract_text_from_pdf(file_path)
        elif file_type == "docx":
            text = extract_text_from_docx(file_path)
        elif file_type == "csv":
            text = extract_text_from_csv(file_path)
        elif file_type == "txt":
            text = file_path.read_text(encoding='utf-8')
        else:
            raise ValueError(f"Unsupported file type: {file_type}")
        
        # Store document
        document_store["documents"][doc_id] = {
            "id": doc_id,
            "filename": file_path.name,
            "type": file_type,
            "description": description,
            "text": text,
            "processed_date": datetime.now().isoformat()
        }
        
        # Extract business rules and SQL examples
        business_rules = extract_business_rules(text)
        sql_examples = extract_sql_examples(text)
        
        # Add to global collections
        document_store["business_rules"].extend(business_rules)
        document_store["sql_examples"].extend(sql_examples)
        
        # Create text chunks
        chunks = chunk_text(text, doc_id)
        document_store["processed_content"][doc_id] = chunks
        
        print(f"Processed document: {file_path.name}")
        print(f"  - Chunks: {len(chunks)}")
        print(f"  - Business rules: {len(business_rules)}")
        print(f"  - SQL examples: {len(sql_examples)}")
        
    except Exception as e:
        print(f"Error processing document {file_path.name}: {str(e)}")

@app.post("/ask", response_model=QuestionResponse)
async def ask_question(request: QuestionRequest):
    """Process question through documents and generate SQL response"""
    try:
        # Step 1: Search documents for context
        document_context = search_documents(request.question, request.max_context_chunks)
        
        # Step 2: Analyze question
        question_analysis = analyze_question_context(request.question)
        
        # Step 3: Get relevant business rules
        relevant_rules = []
        question_words = request.question.lower().split()
        for rule in document_store["business_rules"]:
            rule_lower = rule.lower()
            if any(word in rule_lower for word in question_words):
                relevant_rules.append(rule)
        
        # Step 4: Get relevant SQL examples
        relevant_sql = []
        for sql in document_store["sql_examples"]:
            sql_lower = sql.lower()
            if any(word in sql_lower for word in question_words):
                relevant_sql.append(sql)
        
        # Step 5: Generate SQL query if requested
        generated_sql = None
        confidence = 0.0
        
        if request.include_sql:
            generated_sql, confidence = generate_sql_query(
                request.question,
                {
                    "document_context": document_context,
                    "business_rules": relevant_rules,
                    "sql_examples": relevant_sql,
                    "question_analysis": question_analysis
                },
                document_store["table_info"]
            )
        
        # Step 6: Create analysis summary
        analysis = f"Question Analysis: {request.question}\n\n"
        analysis += f"Query Type: {question_analysis['query_type']}\n"
        analysis += f"Entities Found: {', '.join(question_analysis['entities'])}\n"
        analysis += f"Metrics: {', '.join(question_analysis['metrics'])}\n"
        analysis += f"Document Context: {len(document_context)} relevant chunks found\n"
        analysis += f"Business Rules: {len(relevant_rules)} applicable rules\n"
        analysis += f"SQL Examples: {len(relevant_sql)} relevant examples\n"
        
        if generated_sql:
            analysis += f"\nGenerated SQL Query (Confidence: {confidence:.1%}):\n{generated_sql}"
        
        return QuestionResponse(
            question=request.question,
            document_context=[
                {
                    "text": item["chunk"]["text"],
                    "filename": item["filename"],
                    "score": item["score"]
                }
                for item in document_context
            ],
            business_rules=relevant_rules[:5],
            sql_examples=relevant_sql[:3],
            database_schema={
                "tables": list(document_store["table_info"].keys()),
                "suggested_table": question_analysis["suggested_tables"][0] if question_analysis["suggested_tables"] else None
            },
            generated_sql=generated_sql,
            analysis=analysis,
            confidence=confidence
        )
        
    except Exception as e:
        raise HTTPException(500, f"Error processing question: {str(e)}")

@app.get("/documents")
async def list_documents():
    """List all uploaded documents"""
    return {
        "documents": list(document_store["documents"].values()),
        "total_count": len(document_store["documents"])
    }

@app.get("/stats")
async def get_stats():
    """Get server statistics"""
    return {
        "documents": len(document_store["documents"]),
        "total_chunks": sum(len(chunks) for chunks in document_store["processed_content"].values()),
        "business_rules": len(document_store["business_rules"]),
        "sql_examples": len(document_store["sql_examples"]),
        "database_tables": len(document_store["table_info"])
    }

if __name__ == "__main__":
    print("Starting MCP Document Processing Server on http://localhost:8090")
    print("Features:")
    print("- Document upload and processing")
    print("- Question analysis through documents")
    print("- Database schema analysis")
    print("- SQL query generation")
    
    uvicorn.run(app, host="0.0.0.0", port=8090)