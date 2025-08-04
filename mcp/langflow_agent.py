"""
Intelligent MCP SQL Server Agent for Langflow v1.3.2 with Examples-First Approach
- Natural language to SQL conversion with mandatory examples checking
- Schema-aware query building with AI insights
- Advanced analytics and predictions
"""

import json
import requests
import pandas as pd
from typing import Any, Optional, Dict, List
from langchain.agents import create_tool_calling_agent
from langchain.tools import BaseTool
from langchain_core.prompts import ChatPromptTemplate
from langchain.callbacks.manager import CallbackManagerForToolRun
from pydantic import Field
from langflow.base.agents.agent import LCToolsAgentComponent
from langflow.inputs import HandleInput, MessageTextInput, IntInput, BoolInput, DataInput
from langflow.schema import Data
from difflib import SequenceMatcher
import re
import string


class SmartQueryWorkflowTool(BaseTool):
    """Primary tool that executes the complete examples-first workflow using MCP server endpoints"""
    
    name: str = "smart_query_workflow"
    description: str = """Execute complete intelligent query workflow for ANY business question using MCP server.
    
    This tool AUTOMATICALLY follows the MANDATORY workflow:
    1. Gets relevant query examples from /examples endpoint
    2. Uses the best-matching example's SQL for /query, or falls back to the user's question
    Use this for ANY business question to ensure best results."""
    
    server_url: str = Field(default="http://localhost:8088")
    timeout: int = Field(default=60)
    include_insights: bool = Field(default=True)
    
    def _run(
        self, 
        business_question: str,
        run_manager: Optional[CallbackManagerForToolRun] = None
    ) -> str:
        """Strict schema+example-driven query workflow with alias/aggregation validation"""
        try:
            if not business_question.strip():
                return "Error: Please provide a business question"
            output = "[STRICT SCHEMA+EXAMPLES WORKFLOW]\n"
            output += f"[QUESTION]: {business_question}\n\n"
            # STEP 1: Get Examples from MCP /examples
            examples_resp = requests.get(f"{self.server_url}/examples", timeout=30)
            examples = examples_resp.json().get("examples", [])
            # STEP 2: Get Schema from MCP /schema
            schema_resp = requests.get(f"{self.server_url}/schema", timeout=30)
            schema_data = schema_resp.json() if schema_resp.status_code == 200 else {}
            def normalize(text):
                return text.strip().lower().translate(str.maketrans('', '', string.punctuation))
            norm_user = normalize(business_question)
            best_score = 0
            best_example = None
            for ex in examples:
                ex_input = ex.get("input", "")
                norm_ex = normalize(ex_input)
                score = SequenceMatcher(None, norm_user, norm_ex).ratio()
                if score > best_score:
                    best_score = score
                    best_example = ex
            # If exact match (high similarity), use the example
            if best_example and best_score > 0.95:
                sql = best_example["sql_query"]
                output += f"[EXACT EXAMPLE USED]: {best_example.get('input', '')}\n[SCORE]: {best_score:.2f}\n"
            elif best_example and best_score > 0.15:
                output += f"[REFERENCE EXAMPLE]: {best_example.get('input', '')}\n[SCORE]: {best_score:.2f}\n"
                tables = schema_data.get("tables", {})
                ref_sql = best_example["sql_query"]
                # Parse allowed aliases and their underlying columns/aggregations from the example
                alias_map = {}  # alias -> (agg, table, col)
                for m in re.finditer(r"(SUM|COUNT|AVG|MIN|MAX)\((\w+)\.(\w+)\) AS (\w+)", ref_sql, re.IGNORECASE):
                    agg, tbl, col, alias = m.groups()
                    alias_map[alias] = (agg.upper(), tbl, col)
                # Also allow direct columns as aliases
                for m in re.finditer(r"(\w+)\.(\w+) AS (\w+)", ref_sql):
                    tbl, col, alias = m.groups()
                    alias_map[alias] = (None, tbl, col)
                # Find all table names in FROM/JOIN clauses
                table_names = set(re.findall(r"FROM\s+([a-zA-Z0-9_]+)|JOIN\s+([a-zA-Z0-9_]+)", ref_sql, re.IGNORECASE))
                flat_tables = set([t for tup in table_names for t in tup if t])
                # Map user keywords to allowed aliases or real columns only
                question_words = set(norm_user.split())
                candidate_cols = []
                used_aliases = set()
                for alias, (agg, tbl, col) in alias_map.items():
                    if any(word in alias.lower() for word in question_words) or any(word in col.lower() for word in question_words):
                        # Validate table/col in schema
                        if tbl in tables and col in tables[tbl]["columns"]:
                            if agg:
                                candidate_cols.append(f"{agg}({tbl}.{col}) AS {alias}")
                            else:
                                candidate_cols.append(f"{tbl}.{col} AS {alias}")
                            used_aliases.add(alias)
                # If no candidate columns, fallback to using the columns/aliases from the reference example
                if not candidate_cols:
                    for alias, (agg, tbl, col) in alias_map.items():
                        if tbl in tables and col in tables[tbl]["columns"]:
                            if agg:
                                candidate_cols.append(f"{agg}({tbl}.{col}) AS {alias}")
                            else:
                                candidate_cols.append(f"{tbl}.{col} AS {alias}")
                            used_aliases.add(alias)
                # If still nothing, error
                if not flat_tables or not candidate_cols:
                    return "Unable to confidently construct a valid query. Please rephrase or ask for available examples."
                select_cols = ', '.join(candidate_cols)
                from_table = list(flat_tables)[0]
                sql = f"SELECT {select_cols} FROM {from_table}"
                # Add GROUP BY/ORDER BY if present in reference
                group_by = re.search(r"GROUP BY (.+?)(?: ORDER BY|;|$)", ref_sql, re.IGNORECASE | re.DOTALL)
                if group_by:
                    sql += f" GROUP BY {group_by.group(1).strip()}"
                order_by = re.search(r"ORDER BY (.+?)(?:;|$)", ref_sql, re.IGNORECASE | re.DOTALL)
                if order_by:
                    sql += f" ORDER BY {order_by.group(1).strip()}"
                sql += ";"
                # Validate all columns/tables/aliases
                for alias, (agg, tbl, col) in alias_map.items():
                    if tbl not in tables or col not in tables[tbl]["columns"]:
                        return f"Invalid column or table in constructed query: {tbl}.{col}"
                # Check for any user-requested columns/aliases not present in schema or example
                for word in question_words:
                    if word not in alias_map and all(word not in c for c in tables.keys()):
                        return f"Invalid column, aggregation, or alias: {word}"
            else:
                return "No matching example found. Please rephrase your question or ask for available examples."
            # Run the SQL via /query
            query_resp = requests.post(f"{self.server_url}/query", json={"query": sql}, timeout=self.timeout)
            result = query_resp.json().get("result", {})
            if result.get("success", False):
                row_count = result.get("row_count", 0)
                execution_time = result.get("execution_time", 0)
                title = result.get("title", "Analysis Result")
                data = result.get("data", [])
                columns = result.get("columns", [])
                output += f"[EXECUTION SUCCESS]: {title}\n[RESULTS]: {row_count} rows in {execution_time:.3f}s\n"
                if data and columns:
                    output += "\n[ACTUAL DATA FROM DATABASE]:\n"
                    output += " | ".join(columns) + "\n"
                    output += "-" * 40 + "\n"
                    for row in data[:10]:
                        output += " | ".join(str(row.get(col, "")) for col in columns) + "\n"
                    if row_count > 10:
                        output += f"... (showing first 10 of {row_count} rows)\n"
            else:
                output += f"[ERROR]: {result.get('error', 'Unknown error')}\n"
            return output
        except Exception as e:
            return f"MCP Workflow Error: {str(e)}"

    def _find_best_example(self, user_question, examples):
        def normalize(text):
            return text.strip().lower().translate(str.maketrans('', '', string.punctuation))
        best_score = 0
        best_example = None
        norm_user = normalize(user_question)
        for ex in examples:
            ex_input = ex.get("input", "")
            norm_ex = normalize(ex_input)
            score = SequenceMatcher(None, norm_user, norm_ex).ratio()
            if score > best_score:
                best_score = score
                best_example = ex
        return best_example, best_score
    
    def _get_mcp_tabledata(self) -> Dict:
        """Get table data analysis from MCP /tabledata endpoint"""
        try:
            response = requests.get(f"{self.server_url}/tabledata", timeout=30)
            if response.status_code == 200:
                return response.json()
            return {}
        except Exception as e:
            return {"error": str(e)}
    
    def _get_mcp_schema(self) -> Dict:
        """Get schema from MCP /schema endpoint"""
        try:
            response = requests.get(f"{self.server_url}/schema", timeout=30)
            if response.status_code == 200:
                return response.json()
            return {}
        except Exception as e:
            return {"error": str(e)}
    
    def _get_mcp_examples(self) -> Dict:
        """Get examples from MCP /examples endpoint"""
        try:
            response = requests.get(f"{self.server_url}/examples", timeout=30)
            if response.status_code == 200:
                return response.json()
            return {}
        except Exception as e:
            return {"error": str(e)}
    
    def _extract_table_info(self, table_analysis: Dict) -> str:
        """Extract key information from table data analysis"""
        try:
            table_analyses = table_analysis.get("table_analyses", {})
            info_parts = []
            
            for table_name, analysis in table_analyses.items():
                if isinstance(analysis, dict) and "error" not in analysis:
                    total_rows = analysis.get("total_rows", 0)
                    columns = analysis.get("columns", [])
                    info_parts.append(f"{table_name}({total_rows:,} rows, {len(columns)} cols)")
            
            return "; ".join(info_parts[:4]) if info_parts else "Table analysis loaded"
        except:
            return "Table analysis in progress"
    
    def _extract_schema_info(self, schema_data: Dict, question: str) -> str:
        """Extract relevant schema info based on the question"""
        try:
            tables = schema_data.get("tables", {})
            question_lower = question.lower()
            
            # Determine relevant table based on question
            if "branch" in question_lower or "sales" in question_lower or "revenue" in question_lower:
                if "ai_sales" in tables:
                    sales_cols = tables["ai_sales"].get("columns", {})
                    key_cols = []
                    for col_name in sales_cols.keys():
                        if any(keyword in col_name.lower() for keyword in 
                              ['branch', 'revenue', 'gross', 'debtor', 'rep', 'product']):
                            key_cols.append(col_name)
                    return f"ai_sales table columns: {', '.join(key_cols[:10])}"
            
            elif "stock" in question_lower or "inventory" in question_lower:
                if "ai_stock_live" in tables:
                    stock_cols = list(tables["ai_stock_live"].get("columns", {}).keys())
                    return f"ai_stock_live table columns: {', '.join(stock_cols[:10])}"
            
            elif "quote" in question_lower:
                if "ai_quotes" in tables:
                    quote_cols = list(tables["ai_quotes"].get("columns", {}).keys())
                    return f"ai_quotes table columns: {', '.join(quote_cols[:10])}"
            
            # Default to ai_sales if unclear
            if "ai_sales" in tables:
                sales_cols = list(tables["ai_sales"].get("columns", {}).keys())
                return f"ai_sales table columns: {', '.join(sales_cols[:10])}"
            
            return "Schema columns extracted"
        except:
            return "Schema analysis in progress"
    
    def _find_relevant_examples(self, question: str, examples_data: Dict) -> List[str]:
        """Find relevant examples from MCP /examples endpoint"""
        relevant = []
        question_lower = question.lower()
        
        # Keywords mapping for better matching
        keyword_groups = {
            "sales": ["branch", "sales", "revenue", "profit", "top", "rank"],
            "products": ["product", "item", "sku", "inventory", "stock"],
            "customers": ["customer", "client", "buyer", "debtor"],
            "quotes": ["quote", "conversion", "pipeline"],
            "brands": ["dell", "hp", "lenovo", "apple", "microsoft", "samsung"]
        }
        
        nl_queries = examples_data.get("natural_language_queries", [])
        
        for example in nl_queries:
            example_query = example.get("query", "").lower()
            
            # Check for keyword matches
            for group, keywords in keyword_groups.items():
                question_has_keyword = any(kw in question_lower for kw in keywords)
                example_has_keyword = any(kw in example_query for kw in keywords)
                
                if question_has_keyword and example_has_keyword:
                    relevant.append(example.get("query", ""))
                    break
        
        return relevant[:5]  # Return top 5 relevant examples
    
    def _execute_mcp_query(self, question: str, schema_info: str, examples: List[str]) -> str:
        """Execute query using MCP /query endpoint with proper context"""
        try:
            # Build context for the MCP server
            context_parts = [question]
            
            if schema_info:
                context_parts.append(f"Available columns: {schema_info}")
            
            if examples:
                context_parts.append(f"Similar examples: {'; '.join(examples[:2])}")
            
            context_parts.append("Use Microsoft SQL Server syntax with real column names from schema")
            
            enhanced_question = "\n".join(context_parts)
            
            # Use MCP /query endpoint
            response = requests.post(
                f"{self.server_url}/query",
                json={
                    "query": enhanced_question,
                    "use_cache": True,
                    "include_insights": self.include_insights
                },
                timeout=self.timeout
            )
            
            if response.status_code == 200:
                result = response.json()
                query_result = result.get("result", {})
                
                if query_result.get("success", False):
                    row_count = query_result.get("row_count", 0)
                    execution_time = query_result.get("execution_time", 0)
                    title = query_result.get("title", "Analysis Result")
                    data = query_result.get("data", [])
                    columns = query_result.get("columns", [])
                    insights = query_result.get("insights", {})
                    predictions = query_result.get("predictions", {})
                    
                    exec_output = f"[EXECUTION SUCCESS]: {title}\n"
                    exec_output += f"[RESULTS]: {row_count} rows in {execution_time:.3f}s\n"
                    
                    # Show actual data
                    if data and columns:
                        exec_output += "\n[ACTUAL DATA FROM DATABASE]:\n"
                        exec_output += "-" * 40 + "\n"
                        
                        # Show column headers
                        exec_output += " | ".join(columns) + "\n"
                        exec_output += "-" * 40 + "\n"
                        
                        # Show data rows
                        for i, row in enumerate(data[:10]):
                            row_values = []
                            for col in columns:
                                value = row.get(col, '')
                                if isinstance(value, (int, float)) and value > 1000:
                                    row_values.append(f"{value:,.0f}")
                                else:
                                    row_values.append(str(value))
                            exec_output += " | ".join(row_values) + "\n"
                        
                        if row_count > 10:
                            exec_output += f"... and {row_count - 10} more rows\n"
                    
                    # Add insights if available
                    if insights:
                        exec_output += f"\n[AI INSIGHTS]: Generated from real data\n"
                        if insights.get("business_recommendations"):
                            recs = insights["business_recommendations"]
                            for i, rec in enumerate(recs[:3], 1):
                                exec_output += f"   {i}. {rec}\n"
                    
                    return exec_output
                else:
                    error = query_result.get("error", "Unknown error")
                    return f"[MCP EXECUTION FAILED]: {error}"
            else:
                return f"[MCP ERROR]: HTTP {response.status_code}: {response.text}"
                
        except Exception as e:
            return f"[MCP EXECUTION ERROR]: {str(e)}"


class IntelligentSQLQueryTool(BaseTool):
    """AI-powered SQL query tool with strict example checking"""
    
    name: str = "intelligent_sql_query"
    description: str = """Execute SQL queries, but ONLY if they exactly match a provided example. No generation or fixing allowed."""
    
    server_url: str = Field(default="http://localhost:8088")
    timeout: int = Field(default=45)
    last_result: Optional[Dict] = Field(default=None)
    include_insights: bool = Field(default=True)
    
    def _run(
        self, 
        query: str,
        run_manager: Optional[CallbackManagerForToolRun] = None
    ) -> str:
        """Strict schema+example-driven query execution with alias/aggregation validation"""
        try:
            cleaned_query = query.strip()
            if not cleaned_query:
                return "Error: Empty query provided"
            # Get examples from MCP
            examples_resp = requests.get(f"{self.server_url}/examples", timeout=30)
            examples = examples_resp.json().get("examples", [])
            # Get schema
            schema_resp = requests.get(f"{self.server_url}/schema", timeout=30)
            schema_data = schema_resp.json() if schema_resp.status_code == 200 else {}
            def norm_sql(sql):
                return re.sub(r"\s+", " ", sql.strip().lower())
            norm_input = norm_sql(cleaned_query)
            matched_example = None
            best_score = 0
            best_example = None
            for ex in examples:
                ex_sql = ex["sql_query"]
                score = SequenceMatcher(None, norm_sql(ex_sql), norm_input).ratio()
                if norm_sql(ex_sql) == norm_input:
                    matched_example = ex
                    break
                if score > best_score:
                    best_score = score
                    best_example = ex
            if matched_example:
                # Execute the query
                resp = requests.post(f"{self.server_url}/query", json={"query": matched_example["sql_query"]}, timeout=self.timeout)
                result = resp.json().get("result", {})
                if result.get("success", False):
                    self.last_result = result
                    return f"[EXACT EXAMPLE MATCHED]: {matched_example['input']}\n[SQL]: {matched_example['sql_query']}\n[RESULT]: {result.get('row_count', 0)} rows"
                else:
                    return f"[EXACT EXAMPLE MATCHED BUT ERROR]: {result.get('error', 'Unknown error')}"
            elif best_example and best_score > 0.15:
                ref_sql = best_example["sql_query"]
                tables = schema_data.get("tables", {})
                # Parse allowed aliases and their underlying columns/aggregations from the example
                alias_map = {}  # alias -> (agg, table, col)
                for m in re.finditer(r"(SUM|COUNT|AVG|MIN|MAX)\((\w+)\.(\w+)\) AS (\w+)", ref_sql, re.IGNORECASE):
                    agg, tbl, col, alias = m.groups()
                    alias_map[alias] = (agg.upper(), tbl, col)
                for m in re.finditer(r"(\w+)\.(\w+) AS (\w+)", ref_sql):
                    tbl, col, alias = m.groups()
                    alias_map[alias] = (None, tbl, col)
                table_names = set(re.findall(r"FROM\s+([a-zA-Z0-9_]+)|JOIN\s+([a-zA-Z0-9_]+)", ref_sql, re.IGNORECASE))
                flat_tables = set([t for tup in table_names for t in tup if t])
                question_words = set(re.sub(r"[^a-zA-Z0-9_ ]", "", cleaned_query.lower()).split())
                candidate_cols = []
                used_aliases = set()
                for alias, (agg, tbl, col) in alias_map.items():
                    if any(word in alias.lower() for word in question_words) or any(word in col.lower() for word in question_words):
                        if tbl in tables and col in tables[tbl]["columns"]:
                            if agg:
                                candidate_cols.append(f"{agg}({tbl}.{col}) AS {alias}")
                            else:
                                candidate_cols.append(f"{tbl}.{col} AS {alias}")
                            used_aliases.add(alias)
                if not candidate_cols:
                    for alias, (agg, tbl, col) in alias_map.items():
                        if tbl in tables and col in tables[tbl]["columns"]:
                            if agg:
                                candidate_cols.append(f"{agg}({tbl}.{col}) AS {alias}")
                            else:
                                candidate_cols.append(f"{tbl}.{col} AS {alias}")
                            used_aliases.add(alias)
                if not flat_tables or not candidate_cols:
                    return "Unable to confidently construct a valid query. Please rephrase or ask for available examples."
                select_cols = ', '.join(candidate_cols)
                from_table = list(flat_tables)[0]
                sql = f"SELECT {select_cols} FROM {from_table}"
                group_by = re.search(r"GROUP BY (.+?)(?: ORDER BY|;|$)", ref_sql, re.IGNORECASE | re.DOTALL)
                if group_by:
                    sql += f" GROUP BY {group_by.group(1).strip()}"
                order_by = re.search(r"ORDER BY (.+?)(?:;|$)", ref_sql, re.IGNORECASE | re.DOTALL)
                if order_by:
                    sql += f" ORDER BY {order_by.group(1).strip()}"
                sql += ";"
                for alias, (agg, tbl, col) in alias_map.items():
                    if tbl not in tables or col not in tables[tbl]["columns"]:
                        return f"Invalid column or table in constructed query: {tbl}.{col}"
                for word in question_words:
                    if word not in alias_map and all(word not in c for c in tables.keys()):
                        return f"Invalid column, aggregation, or alias: {word}"
                resp = requests.post(f"{self.server_url}/query", json={"query": sql}, timeout=self.timeout)
                result = resp.json().get("result", {})
                if result.get("success", False):
                    self.last_result = result
                    return f"[CONSTRUCTED FROM EXAMPLE]: {best_example['input']}\n[SQL]: {sql}\n[RESULT]: {result.get('row_count', 0)} rows"
                else:
                    return f"[CONSTRUCTED FROM EXAMPLE BUT ERROR]: {result.get('error', 'Unknown error')}"
            else:
                return "Only queries from the provided examples or their structure are allowed. Please use /examples to see valid queries."
        except Exception as e:
            return f"Strict SQL Tool Error: {str(e)}"
    
    def _format_results(self, data: List[Dict], columns: List[str], row_count: int, 
                       execution_time: float, title: str, business_context: str,
                       insights: Dict, predictions: Dict) -> str:
        """Format results with AI insights"""
        
        output = "[INTELLIGENT QUERY ANALYSIS]\n"
        output += "=" * 50 + "\n\n"
        
        # Query Summary
        output += f"[ANALYSIS]: {title}\n"
        if business_context:
            output += f"[CONTEXT]: {business_context}\n"
        output += f"[EXECUTED]: {execution_time:.3f}s | [ROWS]: {row_count}\n\n"
        
        # Results Data
        if data and len(data) > 0:
            output += f"[RESULTS] (showing {min(10, row_count)} of {row_count} rows):\n"
            output += "-" * 40 + "\n"
            
            for i, row in enumerate(data[:10]):
                row_values = []
                for col in columns:
                    value = row.get(col, '')
                    if isinstance(value, (int, float)) and value > 1000:
                        row_values.append(f"{value:,.0f}")
                    elif isinstance(value, str) and len(value) > 30:
                        row_values.append(f"{value[:27]}...")
                    else:
                        row_values.append(str(value))
                
                output += f"{i+1:2d}. {' | '.join(row_values)}\n"
            
            if row_count > 10:
                output += f"    ... and {row_count - 10} more rows\n"
        
        # AI Insights
        if insights:
            output += "\n[AI INSIGHTS]:\n"
            output += "-" * 20 + "\n"
            
            # Statistical Summary
            if insights.get("statistical_summary"):
                stats = insights["statistical_summary"]
                output += f"[DATA SUMMARY]: {stats.get('total_records', 0)} records analyzed\n"
            
            # Trend Analysis
            if insights.get("trend_analysis"):
                trends = insights["trend_analysis"]
                output += "[TRENDS DETECTED]:\n"
                for metric, trend_info in trends.items():
                    direction = trend_info.get("direction", "stable")
                    growth_rate = trend_info.get("growth_rate", 0)
                    output += f"   - {metric}: {direction.upper()} ({growth_rate:+.1f}%)\n"
            
            # Business Recommendations
            if insights.get("business_recommendations"):
                recommendations = insights["business_recommendations"]
                output += "[AI RECOMMENDATIONS]:\n"
                for i, rec in enumerate(recommendations[:3], 1):
                    output += f"   {i}. {rec}\n"
        
        # Predictions
        if predictions:
            output += "\n[PREDICTIONS]:\n"
            output += "-" * 15 + "\n"
            
            # Forecasts
            if predictions.get("forecast_analysis"):
                forecasts = predictions["forecast_analysis"]
                for metric, forecast in forecasts.items():
                    next_val = forecast.get("next_period_forecast", 0)
                    trend = forecast.get("trend_direction", "unknown")
                    output += f"[{metric}]: Forecast {next_val:,.0f} ({trend})\n"
            
            # Growth Projections
            if predictions.get("growth_projections"):
                growth = predictions["growth_projections"]
                for metric, projection in growth.items():
                    growth_rate = projection.get("average_growth_rate", 0)
                    output += f"[{metric}]: {growth_rate:+.1f}% growth rate\n"
        
        output += "\n[ANALYSIS COMPLETE]\n"
        return output


class SchemaAnalysisTool(BaseTool):
    """Get database schema analysis"""
    
    name: str = "get_database_schema"
    description: str = """Get comprehensive database schema analysis including:
    - Table structures and relationships
    - Column types and constraints
    - Business entity mapping
    Use this to understand database structure."""
    
    server_url: str = Field(default="http://localhost:8088")
    timeout: int = Field(default=30)
    
    def _run(
        self, 
        query: str = "",
        run_manager: Optional[CallbackManagerForToolRun] = None
    ) -> str:
        """Get schema analysis"""
        try:
            response = requests.get(f"{self.server_url}/schema", timeout=self.timeout)
            
            if response.status_code == 200:
                schema_data = response.json()
                
                output = "[DATABASE SCHEMA ANALYSIS]\n"
                output += "=" * 40 + "\n\n"
                
                # Metadata
                metadata = schema_data.get("metadata", {})
                output += "[OVERVIEW]:\n"
                output += f"   - Total Tables: {metadata.get('total_tables', 0)}\n"
                output += f"   - Total Columns: {metadata.get('total_columns', 0)}\n\n"
                
                # Table Details
                tables = schema_data.get("tables", {})
                output += "[AVAILABLE TABLES]:\n"
                for table_name, table_info in tables.items():
                    columns = table_info.get("columns", {})
                    output += f"\n[{table_name}]: {len(columns)} columns\n"
                    
                    # Show key columns
                    key_columns = []
                    for col_name, col_info in list(columns.items())[:5]:
                        col_type = col_info.get("data_type", "unknown")
                        key_columns.append(f"{col_name}({col_type})")
                    
                    output += f"   Key Columns: {', '.join(key_columns)}\n"
                    if len(columns) > 5:
                        output += f"   ... and {len(columns) - 5} more columns\n"
                
                output += "\n[READY] for intelligent queries!\n"
                return output
            else:
                return f"HTTP Error {response.status_code}: {response.text}"
                
        except Exception as e:
            return f"Schema Analysis Error: {str(e)}"


class ExampleQueriesTool(BaseTool):
    """Get intelligent query examples"""
    
    name: str = "get_query_examples"
    description: str = """Get intelligent query examples including:
    - Natural language query examples
    - Business intelligence queries
    - Advanced analytics examples
    Use this to see what questions you can ask."""
    
    server_url: str = Field(default="http://localhost:8088")
    timeout: int = Field(default=30)
    
    def _run(
        self, 
        query: str = "",
        run_manager: Optional[CallbackManagerForToolRun] = None
    ) -> str:
        """Get query examples"""
        try:
            response = requests.get(f"{self.server_url}/examples", timeout=self.timeout)
            
            if response.status_code == 200:
                examples_data = response.json()
                
                output = "[INTELLIGENT QUERY EXAMPLES]\n"
                output += "=" * 35 + "\n\n"
                
                # Natural Language Examples
                nl_queries = examples_data.get("natural_language_queries", [])
                if nl_queries:
                    output += "[NATURAL LANGUAGE EXAMPLES]:\n"
                    for i, example in enumerate(nl_queries[:8], 1):
                        query_text = example.get("query", "")
                        complexity = example.get("complexity", "medium")
                        business_value = example.get("business_value", "")
                        
                        output += f"\n{i}. \"{query_text}\"\n"
                        output += f"   [Complexity]: {complexity} | [Value]: {business_value}\n"
                
                # Advanced Analytics Examples
                advanced_queries = examples_data.get("advanced_analytics_queries", [])
                if advanced_queries:
                    output += "\n[ADVANCED ANALYTICS]:\n"
                    for i, example in enumerate(advanced_queries[:4], 1):
                        query_text = example.get("query", "")
                        description = example.get("description", "")
                        
                        output += f"\n{i}. {query_text}\n"
                        output += f"   {description}\n"
                
                # Metadata
                metadata = examples_data.get("metadata", {})
                total_examples = metadata.get("total_examples", 0)
                
                output += f"\n[TOTAL EXAMPLES]: {total_examples}\n"
                output += "[READY] Ask me any of these questions!\n"
                
                return output
            else:
                return f"HTTP Error {response.status_code}: {response.text}"
                
        except Exception as e:
            return f"Examples Error: {str(e)}"


class IntelligentMCPSQLAgentComponent(LCToolsAgentComponent):
    display_name = "Intelligent MCP SQL Agent"
    description = "AI-powered SQL agent with examples-first approach and business insights"
    name = "IntelligentMCPSQLAgent"
    icon = "Brain"
    
    inputs = [
        *LCToolsAgentComponent._base_inputs,
        HandleInput(
            name="llm",
            display_name="Language Model",
            input_types=["LanguageModel"],
            required=True,
            info="Language model that supports tool calling (OpenAI GPT-4, Claude, etc.)",
        ),
        MessageTextInput(
            name="system_prompt",
            display_name="System Prompt",
            info="System prompt for the intelligent SQL agent",
            value="""You are an intelligent SQL database assistant with advanced AI capabilities.

[CORE CAPABILITIES]:
- Convert natural language to optimized SQL queries using REAL database schema
- Analyze database schema and relationships automatically
- Provide business insights and predictions
- Generate intelligent recommendations using ACTUAL data from the database

[CRITICAL REQUIREMENTS]:
- ALWAYS use the REAL column names from the actual database schema
- NEVER use mock or assumed column names
- ALWAYS execute actual database queries, NEVER return fake JSON data
- Use Microsoft SQL Server syntax only
- Column names are case-sensitive and use underscores (e.g., Branch_Name, not BranchName)

[AVAILABLE TOOLS]:
1. smart_query_workflow - PRIMARY TOOL for any business question (ALWAYS USE THIS FIRST)
2. get_database_schema - Analyze complete database structure (USE THIS FIRST to see real column names)
3. get_query_examples - See intelligent query examples with correct syntax
4. intelligent_sql_query - Execute queries with full AI analysis using REAL database

[MANDATORY WORKFLOW FOR BUSINESS QUESTIONS]:
1. FIRST: Use get_database_schema to see the REAL table structures and column names
2. THEN: Use get_query_examples to see examples with correct syntax
3. FINALLY: Use smart_query_workflow with the REAL column names from the schema

[REAL COLUMN NAMES TO USE]:
From ai_sales table:
- Branch_Name (NOT BranchName)
- DebtorName (customer names)
- ProductCode
- ProductDescription  
- GROSSREV (gross revenue)
- GPNETT (gross profit)
- QTY (quantity)
- INVDAT_0 (invoice date)
- RepName (sales rep name)

[MICROSOFT SQL SERVER SYNTAX RULES]:
- Use TOP N instead of LIMIT N
- Use GETDATE() instead of NOW()
- Use DATEADD() for date arithmetic
- Use proper column names with underscores
- Use proper table aliases when needed

[EXAMPLE CORRECT QUERIES]:
- "SELECT Branch_Name, SUM(GROSSREV) AS TotalRevenue FROM ai_sales GROUP BY Branch_Name ORDER BY TotalRevenue DESC"
- "SELECT TOP 10 ProductCode, SUM(QTY) AS TotalQuantity FROM ai_sales GROUP BY ProductCode ORDER BY TotalQuantity DESC"

[TOOL USAGE RULES]:
- "What are top branches by revenue?" -> 
  1. get_database_schema (see real column names)
  2. get_query_examples (see syntax examples)  
  3. smart_query_workflow (execute with real column names)

- "What tables exist?" -> get_database_schema
- "What examples are available?" -> get_query_examples

[CRITICAL ERRORS TO AVOID]:
- NEVER use BranchName (use Branch_Name)
- NEVER use mock JSON responses
- NEVER assume column names without checking schema
- NEVER use MySQL or PostgreSQL syntax
- ALWAYS use the actual database, not fake data

REMEMBER: You MUST use the real database schema and execute actual queries. No mock data allowed!""",
        ),
        MessageTextInput(
            name="server_url",
            display_name="MCP Server URL",
            value="http://10.51.0.16:8088",
            info="URL of the intelligent MCP SQL server"
        ),
        BoolInput(
            name="include_insights",
            display_name="Include AI Insights",
            value=True,
            info="Include advanced analytics, predictions, and business recommendations"
        ),
        IntInput(
            name="timeout",
            display_name="Query Timeout (seconds)",
            value=45,
            info="Request timeout for intelligent queries"
        ),
        DataInput(
            name="chat_history",
            display_name="Chat Memory",
            is_list=True,
            advanced=True,
            info="Chat history for maintaining conversation context",
        ),
    ]

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.query_result = None
        self.table_data = None
        self.intelligent_tools = []

    def get_chat_history_data(self) -> list[Data] | None:
        return self.chat_history

    def create_agent_runnable(self):
        """Create the intelligent agent with AI-powered SQL tools"""
        
        # Create intelligent SQL tools with examples-first approach
        self.intelligent_sql_tool = IntelligentSQLQueryTool(
            server_url=self.server_url,
            timeout=self.timeout,
            include_insights=self.include_insights
        )
        
        # Add the smart workflow tool as the primary tool
        self.smart_workflow_tool = SmartQueryWorkflowTool(
            server_url=self.server_url,
            timeout=self.timeout + 15,
            include_insights=self.include_insights
        )
        
        intelligent_tools = [
            self.smart_workflow_tool,  # Primary tool for business questions
            self.intelligent_sql_tool,
            SchemaAnalysisTool(server_url=self.server_url, timeout=self.timeout),
            ExampleQueriesTool(server_url=self.server_url, timeout=self.timeout),
        ]
        
        # Store tools for later access
        self.intelligent_tools = intelligent_tools
        
        # Combine with external tools if any
        external_tools = self.tools if hasattr(self, 'tools') and self.tools else []
        all_tools = intelligent_tools + external_tools
        
        # Update component's tools list
        self.tools = all_tools
        
        # Create enhanced chat prompt template
        messages = [
            ("system", "{system_prompt}"),
            ("placeholder", "{chat_history}"),
            ("human", "{input}"),
            ("placeholder", "{agent_scratchpad}"),
        ]
        prompt = ChatPromptTemplate.from_messages(messages)
        
        # Validate tools
        self.validate_tool_names()
        
        try:
            return create_tool_calling_agent(self.llm, all_tools, prompt)
        except NotImplementedError as e:
            message = f"{self.display_name} requires a language model that supports tool calling. Please use OpenAI GPT-4, Claude Sonnet, or another compatible model."
            raise NotImplementedError(message) from e

    def build_component(self) -> Data:
        """Build and execute the intelligent agent with enhanced data extraction"""
        
        # Get the agent result
        result = super().build()
        
        # Extract comprehensive results from intelligent tools
        if (hasattr(self, 'intelligent_sql_tool') and 
            hasattr(self.intelligent_sql_tool, 'last_result') and 
            self.intelligent_sql_tool.last_result):
            
            self.query_result = self.intelligent_sql_tool.last_result
            self._create_enhanced_table_data()
        
        # Enhance the result with AI metadata
        if isinstance(result, Data):
            ai_metadata = {
                "ai_powered": True,
                "has_intelligent_results": self.query_result is not None,
                "insights_included": self.include_insights,
                "examples_first_approach": True
            }
            
            # Add SQL-specific data
            if self.query_result:
                ai_metadata.update({
                    "row_count": self.query_result.get("row_count", 0),
                    "execution_time": self.query_result.get("execution_time", 0),
                    "business_context": self.query_result.get("business_context", ""),
                    "has_insights": bool(self.query_result.get("insights")),
                    "has_predictions": bool(self.query_result.get("predictions"))
                })
            
            # Update result data
            if hasattr(result, 'data') and isinstance(result.data, dict):
                result.data.update(ai_metadata)
            else:
                result.data = ai_metadata
        
        return result

    def _create_enhanced_table_data(self):
        """Create enhanced table data with AI insights"""
        if self.query_result and self.query_result.get("data"):
            data = self.query_result["data"]
            columns = self.query_result["columns"]
            insights = self.query_result.get("insights", {})
            predictions = self.query_result.get("predictions", {})
            
            # Convert to DataFrame for analysis
            df = pd.DataFrame(data) if data else pd.DataFrame()
            
            # Enhanced table data with AI components
            self.table_data = {
                "table": df.to_dict('records') if not df.empty else [],
                "columns": columns,
                "row_count": len(data) if data else 0,
                "query": self.query_result.get("query", ""),
                "execution_time": self.query_result.get("execution_time", 0),
                "dataframe": df,
                "title": self.query_result.get("title", ""),
                "business_context": self.query_result.get("business_context", ""),
                "insights": insights,
                "predictions": predictions
            }

    def get_enhanced_table_data(self) -> Dict[str, Any]:
        """Get the enhanced table data with AI insights"""
        return self.table_data or {}

    def get_query_result(self) -> Dict[str, Any]:
        """Get the comprehensive query result with AI analysis"""
        return self.query_result or {}

    def get_business_insights(self) -> Dict[str, Any]:
        """Get business insights from the last query"""
        if not self.query_result:
            return {}
        
        return {
            "insights": self.query_result.get("insights", {}),
            "predictions": self.query_result.get("predictions", {}),
            "business_context": self.query_result.get("business_context", ""),
            "recommendations": self.query_result.get("insights", {}).get("business_recommendations", [])
        }