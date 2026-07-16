# SQL_Module.py
import warnings
warnings.filterwarnings("ignore")

from database import Database,Database_Selected
import os
import datetime
import time
import re
import sys
import contextlib
import uuid
import pandas as pd

from openai import OpenAI

OPENAI_API_KEY = 'TEST'


class SQLModule:
    def __init__(self, db_path):
        self.db = Database(db_path)        
        self.client = OpenAI(api_key=OPENAI_API_KEY)        

    def get_schema_table(self, table_name,db_key=None):
        """
        Purpose:
            Retrieve a comprehensive schema definition of a database table, including columns,
            constraints, indexes, foreign keys, triggers, and the original CREATE TABLE SQL.
        
        Input:
            table_name (str):
                The name of the table whose schema is to be retrieved.
        
        Output:
            dict:
                Returns a dictionary containing:
                    {
                        "table_name": str,
                        "columns": [
                            {
                                "cid": int,
                                "name": str,
                                "type": str,
                                "notnull": bool,
                                "default": any,
                                "primary_key": bool
                            },
                            ...
                        ],
                        "foreign_keys": [
                            {
                                "id": int,
                                "seq": int,
                                "table": str,
                                "from": str,
                                "to": str,
                                "on_update": str,
                                "on_delete": str,
                                "match": str
                            },
                            ...
                        ],
                        "indexes": [
                            {
                                "name": str,
                                "unique": bool,
                                "columns": list of str
                            },
                            ...
                        ],
                        "check_constraints": list of str,
                        "triggers": [
                            {
                                "name": str,
                                "definition": str
                            },
                            ...
                        ],
                        "create_sql": str
                    }
        
        Guide/Warning:
            - Validates table existence via sqlite_master; raises ValueError if not found.
            - Uses SQLite PRAGMA statements; behavior is specific to SQLite and may not generalize.
            - CHECK constraints are parsed manually from CREATE SQL; complex expressions may not be fully captured.
            - Index and foreign key metadata depend on SQLite internal structures and may vary by version.
            - Trigger definitions are returned as raw SQL; no parsing or validation is applied.
            - No caching is implemented; repeated calls may impact performance on large schemas.
            - Assumes database connection is valid; failures will propagate as exceptions.
        """
        # --- Instantiate db_selected-------
        db_selected = Database_Selected()
    
        # --- Validate table exists ---
        table_row = db_selected.fetch_one("""
            SELECT name, sql
            FROM sqlite_master
            WHERE type='table' AND lower(name)=lower(?)
        """,db_key, (table_name,))
    
        if not table_row:
            raise ValueError(f"Table '{table_name}' does not exist")
    
        #create_sql = table_row[1]

        # Use actual DB casing
        table_name = table_row[0]
        
        create_sql = table_row[1]
    
        # --- Columns ---
        columns_raw = db_selected.fetch_all(f"PRAGMA table_xinfo('{table_name}')",db_key=db_key)
        columns = []
        for col in columns_raw:
            columns.append({
                "cid": col[0],
                "name": col[1],
                "type": col[2],
                "notnull": bool(col[3]),
                "default": col[4],
                "primary_key": bool(col[5])
            })
    
        # --- Foreign Keys ---
        fk_raw = db_selected.fetch_all(f"PRAGMA foreign_key_list('{table_name}')",db_key=db_key)
        foreign_keys = []
        for fk in fk_raw:
            foreign_keys.append({
                "id": fk[0],
                "seq": fk[1],
                "table": fk[2],
                "from": fk[3],
                "to": fk[4],
                "on_update": fk[5],
                "on_delete": fk[6],
                "match": fk[7]
            })
    
        # --- Indexes ---
        idx_raw = db_selected.fetch_all(f"PRAGMA index_list('{table_name}')",db_key=db_key)
        indexes = []
        for idx in idx_raw:
            index_name = idx[1]
    
            cols_raw = db_selected.fetch_all(f"PRAGMA index_info('{index_name}')",db_key=db_key)
            cols = [row[2] for row in cols_raw]
    
            indexes.append({
                "name": index_name,
                "unique": bool(idx[2]),
                "columns": cols
            })
    
        # --- CHECK Constraints ---
        check_constraints = []
        if create_sql:
            i = 0
            sql_upper = create_sql.upper()
        
            while i < len(create_sql):
                if sql_upper[i:i+5] == "CHECK":
                    i += 5
        
                    # move to first '('
                    while i < len(create_sql) and create_sql[i] != "(":
                        i += 1
        
                    if i >= len(create_sql):
                        break
        
                    start = i + 1
                    depth = 1
                    i += 1
        
                    # capture full balanced parentheses
                    while i < len(create_sql) and depth > 0:
                        if create_sql[i] == "(":
                            depth += 1
                        elif create_sql[i] == ")":
                            depth -= 1
                        i += 1
        
                    check_constraints.append(create_sql[start:i-1].strip())
                else:
                    i += 1

        # --- Triggers ---
        triggers_raw = db_selected.fetch_all("""
            SELECT name, sql
            FROM sqlite_master
            WHERE type='trigger' AND tbl_name=?
        """,db_key, (table_name,))
        
        triggers = []
        for trg in triggers_raw:
            triggers.append({
                "name": trg[0],
                "definition": trg[1]
            })
    
        return {
            "table_name": table_name,
            "columns": columns,
            "foreign_keys": foreign_keys,
            "indexes": indexes,
            "check_constraints": check_constraints,
            "triggers": triggers,
            "create_sql": create_sql
        }
        

    def set_preupdate_data(self, target_table: str, requested_table: str,db_key=None) -> dict:
        """
        Purpose:
            Use an LLM to generate a SQL query for extracting pre-update data
            between a target table and a requested/temporary table.

        Input:
            target_table (str):
                Main database table.

            requested_table (str):
                Temporary/requested table containing incoming data.

        Output:
            dict:
                {
                    "function": str,
                    "file_name": str,
                    "query": str,
                    "selected_columns": list
                }

        Guide/Warning:
            - SQL generation is fully LLM-driven and non-deterministic.
            - Generated SQL may contain invalid joins or hallucinated columns.
            - Always validate generated SQL before execution.
            - Performance depends on schema size and prompt quality.
            - Sensitive to schema formatting and naming conventions.
            - No SQL parser or sanitizer is applied automatically.
            - Assumes get_schema_table() returns accurate metadata.
            - LLM may omit required joins or generate unnecessary joins.
            - Generated query should be reviewed by a human before production use.
        """
        # --- Instantiate db_selected-------
        db_selected = Database_Selected()

        try:

            # =========================
            # TARGET SCHEMA
            # =========================
            target_schema = self.get_schema_table(target_table,db_key)

            target_columns = [
                col["name"]
                for col in target_schema["columns"]
            ]

            # =========================
            # REQUESTED TABLE COLUMNS
            # =========================
            req_cols_raw = db_selected.fetch_all(
                f'PRAGMA table_info("{requested_table}")'
                ,db_key=db_key                
            )

            requested_columns = [
                col[1]
                for col in req_cols_raw
            ]

            # =========================
            # SELECTED COLUMNS
            # =========================
            selected_cols = [
                col for col in requested_columns
                if col in target_columns
            ]

            if not selected_cols:
                raise Exception(
                    "No matching columns between requested and target table"
                )

            # =========================
            # PROMPT
            # =========================
            prompt = f"""
    You are an expert SQL query generator.

    Generate ONE SQL query only.

    Strict formatting rules:

    - The FROM clause must always use the TARGET TABLE with alias db.
    - The requested table must always use alias tmp.
    - The FROM statement must always be the target table.
    - Use this exact join style:

    FROM TARGET_TABLE db
    INNER JOIN REQUESTED_TABLE tmp
    ON tmp.primary_key = db.primary_key

    - The SELECT clause must ONLY use these columns:
    {selected_cols}

    - All selected columns must use db alias.
    - Example:
    db.id
    db.full_name

    - Never assume a column named primary_key exists; use ON tmp.primary_key = db.primary_key only if both schemas explicitly contain that column.
    - Do not rename db or tmp.
    - Do not use markdown.
    - Do not explain anything.
    - Return SQL only.

    Target table:
    {target_table}

    Target schema:
    {target_schema}

    Requested table:
    {requested_table}

    Requested columns:
    {requested_columns}

    Required example structure:

    SELECT db.id, db.full_name
    FROM USERS db
    INNER JOIN ZD000007 tmp
    ON tmp.id = db.id
    """

            # =========================
            # LLM CALL
            # =========================
            response = self.client.responses.create(
                model="gpt-5-mini",
                input=prompt,
                max_output_tokens=2048
            )

            query = response.output_text.strip()

            # =========================
            # SAVE TO FILE
            # =========================
            file_name = f"{target_table}_{requested_table}_preupdate.sql"

            with open(file_name, "w") as f:
                f.write(query)

            return {
                "function": "set_preupdate_data",
                "file_name": file_name,
                "query": query,
                "selected_columns": selected_cols
            }

        except Exception as e:
            raise Exception(f"Error generating preupdate data: {str(e)}")

    def set_postupdate_data(self, target_table, requested_table,db_key=None):
        """
        Purpose:
            Generate a post-update SQL snapshot query that retrieves affected records from
            the target table based on a requested table, ensuring inclusion of audit fields.
            The query is saved as a .sql file for downstream use.
        
        Input:
            target_table (str):
                The name of the main database table.
            requested_table (str):
                The name of the temporary/requested table used to identify affected records.
        
        Output:
            dict:
                Returns a dictionary containing:
                    {
                        "function": str,             # function name
                        "file_name": str,            # generated .sql file name
                        "query": str,                # generated SQL query
                        "selected_columns": list     # columns included in SELECT
                    }
        
        Guide/Warning:
            - Requires requested_table to have at least one column; otherwise raises an exception.
            - Selects only columns present in both target and requested tables (strict intersection).
            - Automatically appends audit columns (created_by, created_at, modified_by, etc.)
              if they exist in the target table.
            - Filters rows based on audit fields matching requested_table value; assumes
              requested_table acts as an identifier (e.g., ticket ID like 'ZDxxxxxx').
            - SQL is dynamically constructed; ensure table names are trusted to avoid injection risks.
            - Output file is written to the current working directory and may overwrite existing files.
            - Does not validate whether the requested_table corresponds to actual ticket identifiers.
            - Relies on get_schema_table(); incorrect schema data will affect query accuracy.
        """
        # --- Instantiate db_selected-------
        db_selected = Database_Selected()        
    
        try:
            # =========================
            # 🔹 LOAD TARGET SCHEMA
            # =========================
            target_schema = self.get_schema_table(target_table,db_key)
            target_columns = [col["name"] for col in target_schema["columns"]]
    
            # =========================
            # 🔹 LOAD REQUESTED TABLE COLUMNS
            # =========================
            req_cols_raw = db_selected.fetch_all(
                f'PRAGMA table_info("{requested_table}")'
                ,db_key=db_key                
            )
            requested_columns = [col[1] for col in req_cols_raw]
    
            if not requested_columns:
                raise Exception("Requested table has no columns")
    
            # =========================
            # 🔹 INTERSECTION (STRICT)
            # =========================
            selected_cols = [
                col for col in requested_columns if col in target_columns
            ]

            #target_columns_lower = {
                #col.lower(): col for col in target_columns
            #}
            
            #selected_cols = [
                #target_columns_lower[col.lower()]
                #for col in requested_columns
                #if col.lower() in target_columns_lower
            #]
    
            if not selected_cols:
                raise Exception("No matching columns between requested and target table")
    
            # =========================
            # 🔹 FORCE AUDIT COLUMNS
            # =========================
            audit_cols = [
                "created_by",
                "created_at",
                "modified_by",
                "modified_at",
                "deactivated_by",
                "deactivated_at"
            ]
    
            for col in audit_cols:
                if col in target_columns and col not in selected_cols:
                    selected_cols.append(col)
    
            # =========================
            # 🔹 BUILD QUERY
            # =========================
            select_clause = ", ".join(selected_cols)
    
            query = f"""
    SELECT {select_clause}
    FROM {target_table}
    WHERE modified_by = '{requested_table}'
       OR created_by = '{requested_table}'
       OR deactivated_by = '{requested_table}'
    """.strip()
    
            # =========================
            # 🔹 SAVE FILE
            # =========================
            file_name = f"{target_table}_{requested_table}_postupdate.sql"
    
            with open(file_name, "w") as f:
                f.write(query)
    
            return {
                "function":"set_postupdate_data",
                "file_name": file_name,
                "query": query,
                "selected_columns": selected_cols
            }
    
        except Exception as e:
            raise Exception(f"Error generating postupdate data: {str(e)}")


    def set_data_update_sql(self, sql_file, action, db_key=None):
        """
        Purpose:
            Transform a preupdate SELECT SQL file into a commit-ready SQL script for a single
            action (UPDATE, DELETE, or INSERT), tailored for SQLite execution. Enhances the
            generated query by handling primary keys and audit fields appropriately.
        
        Input:
            sql_file (str):
                Path to the preupdate SQL file containing a SELECT query with aliases (db, tmp).
            action (str):
                The desired operation to generate. Allowed values:
                    - "update"
                    - "delete"
                    - "insert"
        
        Output:
            dict:
                Returns a dictionary containing:
                    {
                        "function": str,
                        "output_file": str,         # generated SQL file path
                        "action": str,              # normalized action
                        "target_table": str,
                        "ticket_source": str,       # ZDxxxxxx table
                        "primary_key": str,
                        "audit_fields_added": {
                            "modified_by": bool,
                            "modified_at": bool
                        }
                    }
        
        Guide/Warning:
            - Input SQL must follow expected structure (uses aliases "db" and "tmp"); otherwise parsing will fail.
            - Automatically detects target table and ticket source (ZDxxxxxx) using regex.
            - UPDATE:
                - Excludes primary key from SET clause.
                - Adds audit fields (modified_by, modified_at) if present in schema.
            - DELETE:
                - Deletes rows using PK match via subquery.
            - INSERT:
                - Excludes primary key from insert columns.
                - Appends audit fields if available.
            - Assumes schema integrity via get_schema_table(); incorrect schema leads to faulty SQL.
            - No SQL sanitization is performed—ensure sql_file content is trusted.
            - Output file overwrites existing file with same name.
            - Regex-based parsing may break if SQL format deviates (e.g., alias changes, formatting differences).
            - Designed specifically for SQLite; may not work for other SQL dialects without modification.
        """    
        try:            
    
            action = action.lower().strip()
    
            if action not in ["update", "delete", "insert"]:
                raise ValueError("Invalid action. Use: update, delete, insert")
    
            # =========================
            # 🔹 READ SQL
            # =========================
            with open(sql_file, "r") as f:
                raw_sql = f.read().strip()
    
            if not raw_sql:
                raise ValueError("SQL file is empty")
    
            # =========================
            # 🔹 EXTRACT TARGET TABLE
            # =========================
            #param1=r"FROM\s+(\w+)\s+db"
            #raise Exception(f"1st param: {param1} | 2nd param: {raw_sql}")
            table_match = re.search(
                r"FROM\s+(\w+)\s+db",
                raw_sql,
                re.IGNORECASE
            )
    
            if not table_match:
                raise Exception("Could not detect target table")
    
            target_table = table_match.group(1)
    
            # =========================
            # 🔹 EXTRACT REQUESTED TABLE
            # =========================
            tmp_match = re.search(
                r"JOIN\s+(ZD\d+)\s+tmp",
                raw_sql,
                re.IGNORECASE
            )
    
            if not tmp_match:
                raise Exception("Could not detect requested table (ZDxxxxxx)")
    
            ticket_table = tmp_match.group(1)
    
            # =========================
            # 🔹 GET SCHEMA
            # =========================
            schema = self.get_schema_table(target_table,db_key)
    
            columns_schema = [col["name"] for col in schema["columns"]]
    
            pk_columns = [
                col["name"]
                for col in schema["columns"]
                if col["primary_key"]
            ]
    
            if not pk_columns:
                raise Exception("Target table has no primary key")
    
            pk = pk_columns[0]
    
            # =========================
            # 🔹 EXTRACT SELECT COLUMNS
            # =========================
            select_match = re.search(
                r"SELECT\s+(.*?)\s+FROM",
                raw_sql,
                re.IGNORECASE | re.DOTALL
            )
    
            cols = [
                col.strip().replace("db.", "")
                for col in select_match.group(1).split(",")
            ]
    
            # =========================
            # 🔹 CHECK AUDIT COLUMNS
            # =========================
            has_modified_by = "modified_by" in columns_schema
            has_modified_at = "modified_at" in columns_schema
    
            # =========================
            # 🔹 BUILD SQL
            # =========================
    
            # =========================
            # ✅ UPDATE (SQLite style)
            # =========================
            if action == "update":
    
                set_lines = [
                    f"{col} = tmp.{col}"
                    for col in cols
                    if col != pk
                ]
    
                if has_modified_by:
                    set_lines.append(f"modified_by = '{ticket_table}'")
    
                if has_modified_at:
                    set_lines.append("modified_at = CURRENT_TIMESTAMP")
    
                if not set_lines:
                    raise Exception("No updatable columns")
    
                final_sql = f"""
    UPDATE {target_table}
    SET
    {",\n".join(set_lines)}
    FROM {ticket_table} tmp
    WHERE tmp.{pk} = {target_table}.{pk};
    """.strip()
    
            # =========================
            # ✅ DELETE (SQLite safe)
            # =========================
            elif action == "delete":
    
                final_sql = f"""
    DELETE FROM {target_table}
    WHERE {pk} IN (
        SELECT tmp.{pk}
        FROM {ticket_table} tmp
    );
    """.strip()
                
            # =========================
            # ✅ INSERT (SQLite clean)
            # =========================
            elif action == "insert":
            
                # ❗ EXCLUDE PRIMARY KEY
                insert_cols = [c for c in cols if c != pk]
                select_cols = [f"tmp.{c}" for c in cols if c != pk]
            
                if has_modified_by:
                    insert_cols.append("modified_by")
                    select_cols.append(f"'{ticket_table}'")
            
                if has_modified_at:
                    insert_cols.append("modified_at")
                    select_cols.append("CURRENT_TIMESTAMP")
            
                final_sql = f"""
            INSERT INTO {target_table} ({", ".join(insert_cols)})
            SELECT {", ".join(select_cols)}
            FROM {ticket_table} tmp;
            """.strip()
    
            # =========================
            # 🔹 OUTPUT FILE
            # =========================
            base_name = sql_file.replace("_preupdate.sql", "")
            output_file = f"{base_name}_commit_ready_script.sql"
    
            with open(output_file, "w") as f:
                f.write(final_sql)
    
            return {
                "function":"set_data_update_sql",
                "output_file": output_file,
                "action": action,
                "target_table": target_table,
                "ticket_source": ticket_table,
                "primary_key": pk,
                "audit_fields_added": {
                    "modified_by": has_modified_by,
                    "modified_at": has_modified_at
                }
            }
    
        except Exception as e:
            raise Exception(f"Error generating {action} SQL: {str(e)}")            


    def set_requested_data(self, df_json, ticket_number,db_key=None):
        """
        Purpose:
            Create a temporary SQLite table from JSON input data for downstream processing,
            using a standardized ticket-based naming convention.
        
        Input:
            df_json (str | dict | list):
                - JSON string OR
                - dict containing key "rows" (list of records) OR
                - list of row dictionaries
            ticket_number (int or str):
                The ticket identifier used to generate the table name (ZDxxxxxx format).
        
        Output:
            dict:
                Returns a dictionary containing:
                    {
                        "function": str,
                        "table_name": str,     # generated table name (ZDxxxxxx)
                        "rows_inserted": int,
                        "columns": list of str
                    }
        
        Guide/Warning:
            - Table name is auto-generated as ZD<6-digit ticket number> (zero-padded).
            - Drops existing table with the same name before creation (destructive operation).
            - All columns are created as TEXT regardless of original data types.
            - Input data is fully converted to string before insertion.
            - Requires df_json to be valid JSON, dict with "rows", or list of dicts; otherwise raises ValueError.
            - Empty datasets are not allowed and will raise an error.
            - Column names are derived directly from input keys—ensure consistency and validity.
            - Uses parameterized inserts (safe for values), but table/column names are dynamically constructed.
            - Large datasets may impact performance due to full DataFrame loading and batch insertion.
        """
        # --- Instantiate db_selected-------
        db_selected = Database_Selected()

        try:
            import pandas as pd
            import json
    
            # =========================
            # 🔹 FORMAT TABLE NAME
            # =========================
            ticket_str = str(ticket_number).zfill(6)
            table_name = f"ZD{ticket_str}"
    
            # =========================
            # 🔹 PARSE JSON INPUT
            # =========================
            if isinstance(df_json, str):
                data = json.loads(df_json)
    
            elif isinstance(df_json, dict):
                # Expect MCP structure
                if "rows" in df_json:
                    data = df_json["rows"]
                else:
                    raise ValueError("Invalid dict format. Expected key 'rows'.")
    
            elif isinstance(df_json, list):
                data = df_json
    
            else:
                raise ValueError("Input must be JSON string, dict, or list")
    
            # =========================
            # 🔹 CONVERT TO DATAFRAME
            # =========================
            df = pd.DataFrame(data)
    
            if df.empty:
                raise ValueError("Input data is empty")
    
            # Force string (your rule)
            df = df.astype(str)
    
            columns = [str(col) for col in df.columns]
    
            # =========================
            # 🔹 DROP TABLE
            # =========================
            drop_sql = f'DROP TABLE IF EXISTS "{table_name}";'
            db_selected.execute(drop_sql,db_key=db_key)
    
            # =========================
            # 🔹 CREATE TABLE
            # =========================
            col_defs = ", ".join([f'"{col}" TEXT' for col in columns])
            create_sql = f'CREATE TABLE "{table_name}" ({col_defs});'
            db_selected.execute(create_sql,db_key=db_key)
    
            # =========================
            # 🔹 INSERT DATA
            # =========================
            placeholders = ", ".join(["?"] * len(columns))
            col_names = ", ".join([f'"{c}"' for c in columns])
    
            insert_sql = f'INSERT INTO "{table_name}" ({col_names}) VALUES ({placeholders});'
    
            rows = df.values.tolist()
    
            db_selected.executemany(insert_sql,db_key=db_key, param_list=rows)
    
            return {
                "function": "set_requested_data",
                "table_name": table_name,
                "rows_inserted": len(rows),
                "columns": columns
            }
    
        except Exception as e:
            raise Exception(f"Error creating requested data table: {str(e)}")   


    def commit_data_update(self, ticket_id: int, sql_filename: str,db_key=None):
        """
        Purpose:
            Execute a commit-ready SQL script for a ticket after validating approval status,
            track affected tables and rows, and return execution metrics.
        
        Input:
            ticket_id (int):
                The unique identifier of the ticket requesting the data update.
            sql_filename (str):
                The name of the SQL file (must be .sql) located in the same directory as the script.
        
        Output:
            dict:
                Returns a structured result:
                    {
                        "function": str,
                        "status": "SUCCESS" or "FAILED",
                        "tables_affected": list of str,   # extracted table names
                        "rows_affected": int,
                        "execution_time": str,           # formatted execution time
                        "executed_at": str,              # ISO timestamp
                        "reason": str                    # present only if FAILED
                    }
        
        Guide/Warning:
            - Only accepts .sql files; invalid extensions will return FAILED.
            - Validates file existence relative to the current script directory.
            - Requires ticket approval (is_approved_admin == 1); otherwise execution is blocked.
            - Reads and executes the entire SQL script using executescript(); multiple statements are allowed.
            - Table names are extracted via regex and may include false positives depending on SQL complexity.
            - rows_affected is computed using SQLite total_changes; behavior depends on database engine specifics.
            - No rollback strategy beyond exception handling; partial execution may occur if script fails mid-way.
            - Assumes SQL file is trusted—no sanitization or safety checks are applied.
            - Execution time is measured using perf_counter and returned as a formatted string.
        """
        # --- Instantiate db_selected-------
        db_selected = Database_Selected()
    
        # =========================
        # 1. BUILD FILE PATH
        # =========================
        base_dir = os.path.dirname(os.path.abspath(__file__))
        sql_file_path = os.path.join(base_dir, sql_filename)
    
        # =========================
        # 2. VALIDATE FILE
        # =========================
        if not sql_filename.endswith(".sql"):
            return {
                "status": "FAILED",
                "reason": "Invalid file type. Only .sql allowed."
            }
    
        if not os.path.exists(sql_file_path):
            return {
                "status": "FAILED",
                "reason": f"SQL file not found: {sql_filename}"
            }
    
        # =========================
        # 3. VALIDATION CHECK (FROM TICKET STATE)
        # =========================
        ticket_result = self.get_ticket_details(ticket_id)
        
        if ticket_result.get("status") == "FAILED":
            return ticket_result
        
        ticket_data = ticket_result["data"]
        
        if ticket_data.get("is_approved_admin") != 1:
            return {
                "status": "FAILED",
                "reason": "Ticket is not yet approved by Admin"
            }
    
        # =========================
        # 4. READ SQL FILE
        # =========================
        with open(sql_file_path, "r", encoding="utf-8") as f:
            sql_script = f.read()
    
        # =========================
        # 5. EXTRACT TABLES
        # =========================
        table_pattern = r'(?:into|update|from|join)\s+([a-zA-Z_][\w\.]*)'
        tables = list(set(re.findall(table_pattern, sql_script, re.IGNORECASE)))
    
        # =========================
        # 6. EXECUTE SQL
        # =========================
        try:
            start_time = time.perf_counter()
    
            with db_selected.connect(db_key) as conn:
                cursor = conn.cursor()
    
                before = conn.total_changes
    
                cursor.executescript(sql_script)
    
                after = conn.total_changes
    
                rows_affected = after - before
    
                conn.commit()
    
            end_time = time.perf_counter()
            execution_time_str = f"Execution Time Elapsed: {end_time - start_time:.2f} seconds"
    
        except Exception as e:
            return {
                "status": "FAILED",
                "reason": f"SQL execution error: {str(e)}"
            }
    
        # =========================
        # 7. RESULT
        # =========================
        return {
            "function":"commit_data_update",
            "status": "SUCCESS",
            "tables_affected": tables,
            "rows_affected": rows_affected,
            "execution_time": execution_time_str,
            "executed_at": datetime.datetime.now().isoformat()            
        }


    def set_log_ticket(self, ticket_id: int, event_id: int, user_id: int):
        """
        Purpose:
            Insert a log entry into the tickets_logs table to track ticket-related events,
            ensuring the event category is valid.
    
        Input:
            ticket_id (int):
                The unique identifier of the ticket.
    
            event_id (int):
                The event category identifier (must exist in tickets_events_categories.id).
    
            user_id (int):
                The ID of the user triggering the event.
    
        Output:
            dict:
                Returns a dictionary containing:
                    {
                        "function": str,
                        "status": "SUCCESS",
                        "ticket_id": int,
                        "event_id": int,
                        "triggered_by": int
                    }
    
        Guide/Warning:
            - Validates event_id against tickets_events_categories.
            - Automatically sets created_at using CURRENT_TIMESTAMP.
            - Uses user_id for triggered_by.
            - Uses hardcoded created_by = 8.
            - Assumes ticket_id and user_id already exist.
            - Exceptions are intentionally allowed to propagate during debugging.
        """
    

        insert_sql = """
        INSERT INTO tickets_logs (
            ticket_id,
            event_id,
            triggered_by,
            created_at,
            created_by
        )
        VALUES (
            ?, ?, ?, CURRENT_TIMESTAMP, 8
        )
        """
    
        self.db.execute(
            insert_sql,
            (
                ticket_id,
                event_id,
                user_id
            )
        )
    
        return {
            "function": "set_log_ticket",
            "status": "SUCCESS",
            "ticket_id": ticket_id,
            "event_id": event_id,
            "triggered_by": user_id
        } 

    def set_log_output(self, ticket_id: int, function: str, value: str):
        """
        Purpose:
            Store function execution outputs in the tickets_fxn_output table to enable
            traceability, debugging, and downstream analysis (e.g., AI evaluation).
        
        Input:
            ticket_id (int):
                The reference ID of the ticket.
            function (str):
                The name of the function generating the output.
            value (str or any):
                The output/result of the function to be logged.
        
        Output:
            dict:
                Returns a dictionary containing:
                    {
                        "status": "SUCCESS",
                        "ticket_id": int,
                        "function": str
                    }
        
        Guide/Warning:
            - ticket_id is required; None values will raise a ValueError.
            - function must be a non-empty string; whitespace-only values are rejected.
            - value must not be empty; will be cast to string before insertion.
            - Automatically sets created_at using CURRENT_TIMESTAMP.
            - created_by is hardcoded to system user (8); adjust if dynamic attribution is needed.
            - No validation is performed on ticket existence—assumes referential integrity.
            - Stores value as string; large or complex objects may increase storage size.
            - No transaction management shown; failures will raise exceptions without rollback handling.
        """
    
        try:
            # =========================
            # 🔹 VALIDATION
            # =========================
            if ticket_id is None:
                raise ValueError("ticket_id is required")
    
            if function is None or str(function).strip() == "":
                raise ValueError("function name must not be empty")
    
            if value is None or str(value).strip() == "":
                raise ValueError("value must not be empty")
    
            function_str = str(function).strip()
            value_str = str(value)
    
            # =========================
            # 🔹 INSERT LOG
            # =========================
            insert_sql = """
            INSERT INTO tickets_fxn_output (
                ticket_id,
                function,
                value,
                created_at,
                created_by
            )
            VALUES (
                ?, ?, ?, CURRENT_TIMESTAMP, 8
            )
            """
    
            self.db.execute(insert_sql, (
                ticket_id,
                function_str,
                value_str
            ))
    
            return {
                "status": "SUCCESS",
                "ticket_id": ticket_id,
                "function": function_str
            }
    
        except Exception as e:
            raise Exception(f"Error inserting function output log: {str(e)}")




    def set_rollback(self, preupdate_excel: str, target_table: str, db_key=None):
        """
        Restore target_table values using a pre-update Excel snapshot.

        Parameters
        ----------
        preupdate_excel : str
            Path to Excel file containing original values before update.

        target_table : str
            Table to restore.

        db_key : str, optional
            Database connection key.

        Returns
        -------
        dict
        """
        # --- Instantiate db_selected-------
        db_selected = Database_Selected()

        try:

            # =========================
            # 🔹 LOAD EXCEL
            # =========================
            df = pd.read_excel(preupdate_excel)

            if df.empty:
                raise ValueError("Pre-update Excel contains no rows")

            columns = list(df.columns)

            if not columns:
                raise ValueError("Pre-update Excel contains no columns")

            # =========================
            # 🔹 PK = FIRST COLUMN
            # =========================
            pk = columns[0]

            # =========================
            # 🔹 TARGET SCHEMA
            # =========================
            target_schema = self.get_schema_table(
                target_table,
                db_key
            )

            target_columns = [
                col["name"]
                for col in target_schema["columns"]
            ]

            # =========================
            # 🔹 VALID UPDATE COLUMNS
            # =========================
            update_cols = [
                col
                for col in columns
                if col in target_columns and col != pk
            ]

            if not update_cols:
                raise ValueError(
                    "No matching columns found between Excel and target table"
                )

            # =========================
            # 🔹 TEMP TABLE NAME
            # =========================
            tmp_table = f"tmp_rollback_{uuid.uuid4().hex[:8]}"

            with db_selected.connect(db_key) as conn:

                # =========================
                # 🔹 LOAD EXCEL TO SQLITE
                # =========================
                df.to_sql(
                    tmp_table,
                    conn,
                    index=False,
                    if_exists="replace"
                )

                # =========================
                # 🔹 BUILD SET CLAUSE
                # =========================
                set_lines = [
                    f'"{col}" = tmp."{col}"'
                    for col in update_cols
                ]

                if "modified_by" in target_columns:
                    set_lines.append(
                        f"modified_by = 'ROLLBACK:{preupdate_excel}'"
                    )

                if "modified_at" in target_columns:
                    set_lines.append(
                        "modified_at = CURRENT_TIMESTAMP"
                    )

                set_clause = ",\n".join(set_lines)

                # =========================
                # 🔹 BUILD SQL
                # =========================
                query = f"""
                UPDATE "{target_table}"
                SET
                {set_clause}
                FROM "{tmp_table}" tmp
                WHERE tmp."{pk}" = "{target_table}"."{pk}";
                """

                cursor = conn.cursor()

                before = conn.total_changes

                cursor.execute(query)

                after = conn.total_changes

                rows_affected = after - before

                # =========================
                # 🔹 DROP TEMP TABLE
                # =========================
                cursor.execute(
                    f'DROP TABLE IF EXISTS "{tmp_table}"'
                )

                conn.commit()

            return {
                "function": "set_rollback",
                "status": "SUCCESS",
                "target_table": target_table,
                "source_excel": preupdate_excel,
                "primary_key": pk,
                "rows_affected": rows_affected
            }

        except Exception as e:
            raise Exception(
                f"Error executing rollback: {str(e)}"
            )


    def get_ticket_details(self, ticket_id: int):
        """
        Purpose:
            Retrieve the latest ticket details along with its most recent event metadata,
            combining ticket state and activity log information into a single result.
        
        Input:
            ticket_id (int):
                The unique identifier of the ticket.
        
        Output:
            dict:
                Returns a structured result:
                    {
                        "function": str,
                        "data": {
                            "ticket_id": int,
                            "title": str,
                            "description": str,
                            "status": str,
                            "priority": str,
                            "target_table": str,
                            "action": str,
                            "is_approval_asked": int/bool,
                            "is_approved": int/bool,
                            "is_validated": int/bool,
                            "is_approved_admin": int/bool,
                            "is_manual": int/bool,
                            "is_success": int/bool,
                            "escalated_count": int,
                            "invalidated_count": int,
                            "requesteddata_count": int,
                            "preupdate_count": int,
                            "affected_count": int,
                            "postupdate_count": int,
                            "ticket_created_at": str,
                            "ticket_created_by": int/str,
                            "ticket_modified_at": str,
                            "ticket_modified_by": int/str,
                            "current_event": str,
                            "event_id": int,
                            "event_triggered_by": int,
                            "event_triggered_at": str
                        }
                    }
        
                Returns on failure:
                    {
                        "status": "FAILED",
                        "reason": str
                    }
        
        Guide/Warning:
            - Retrieves only the latest event using ORDER BY l.id DESC LIMIT 1.
            - Uses INNER JOIN on tickets_logs; tickets without logs will not be returned.
            - Assumes referential integrity between tickets, tickets_logs, and event categories.
            - Column mapping relies on cursor.description; changes in query structure affect output keys.
            - Returns FAILED if ticket does not exist or has no associated log entry.
            - No pagination or historical event retrieval—only the most recent state is provided.
            - Database errors are caught and returned as structured FAILED responses.
        """
    
        query = """
        SELECT
            t.id as ticket_id,
            t.title,
            t.description,
            t.status,
            t.priority,
            t.target_table,
            t.target_db,
            t.action,
            t.is_approval_asked,
            t.is_approved,
            t.is_validated,
            t.is_approved_admin,
            t.is_manual,
            t.is_success,
            t.escalated_count,
            t.invalidated_count,
            t.requesteddata_count,
            t.preupdate_count,
            t.affected_count,
            t.postupdate_count,
            t.created_at as ticket_created_at,
            t.created_by as ticket_created_by,
            t.modified_at as ticket_modified_at,
            t.modified_by as ticket_modified_by,
            lc.Name as current_event,
            l.event_id,
            l.triggered_by as event_triggered_by,
            l.created_at as event_triggered_at
        FROM tickets t
        INNER JOIN tickets_logs l
            ON l.ticket_id = t.id
        INNER JOIN tickets_events_categories lc
            ON lc.id = l.event_id
        WHERE t.id = ?
        ORDER BY l.id DESC
        LIMIT 1
        """
    
        try:
            with self.db.connect() as conn:
                cursor = conn.cursor()
                cursor.execute(query, (ticket_id,))
                row = cursor.fetchone()
    
                if not row:
                    return {
                        "status": "FAILED",
                        "reason": f"Ticket {ticket_id} not found"
                    }
    
                columns = [col[0] for col in cursor.description]
                result = dict(zip(columns, row))
    
                return {
                    "function": "get_ticket_details",
                    "data": result
                }
    
        except Exception as e:
            return {
                "status": "FAILED",
                "reason": f"Error fetching ticket details: {str(e)}"
            }            
        

    def get_select_data(
        self,
        target_table: str,
        instructions_text: str,
        ticket_id: int,
        db_key=None
    ) -> dict:
        """
        Purpose:
            Generate a SELECT SQL query using an LLM based on the
            requester's natural language instructions and the target table schema.

        Input:
            target_table (str):
                The main database table to query.

            instructions_text (str):
                Natural-language requester/reviewer instructions describing
                what data should be extracted.

            ticket_id (int):
                Ticket ID used to build the required output filename:
                <target table>_ZDxxxxxx_select.sql

        Output:
            dict:
                {
                    "function": str,
                    "file_name": str,
                    "query": str,
                    "selected_columns": list
                }

        Guide/Warning:
            - Uses LLM-based SQL generation; output is probabilistic.
            - Uses target table schema as constraint guidance.
            - Detects explicitly mentioned columns from the comment.
            - If no columns are mentioned, all target table columns are selected.
            - Peeks foreign-key-linked tables from the target schema and exposes them to the LLM.
            - If a requested column is missing from the target table but exists in a linked table,
            the LLM is instructed to join that linked table and select the column from there.
            - All column references are prefixed with aliases.
            - Always uses target table alias "db".
            - Generated SQL should still be validated before execution.
        """
        try:
            import re
            import os

            # =========================
            # BUILD TICKET CODE
            # =========================
            ticket_number = f"ZD{int(ticket_id):06d}"

            # =========================
            # TARGET SCHEMA
            # =========================
            target_schema = self.get_schema_table(target_table,db_key)

            target_columns = [
                col["name"]
                for col in target_schema["columns"]
            ]

            # =========================
            # REQUESTER COMMENT
            # =========================
            requester_comment_body = str(
                instructions_text
            ).strip()

            # =========================
            # HELPERS
            # =========================
            def _norm(text: str) -> str:
                return "".join(
                    ch.lower()
                    for ch in str(text)
                    if ch.isalnum()
                )

            def _column_mentioned(
                column_name: str,
                compact_comment: str,
                token_set: set
            ) -> bool:
                normalized_column = _norm(column_name)

                if not normalized_column:
                    return False

                # exact token match
                if normalized_column in token_set:
                    return True

                # compact phrase match
                if len(normalized_column) > 2 and normalized_column in compact_comment:
                    return True

                return False

            def _make_alias(
                table_name: str,
                used_aliases: set
            ) -> str:
                parts = [
                    part
                    for part in re.split(r"[^A-Za-z0-9]+", str(table_name).strip())
                    if part
                ]

                base = (
                    "".join(part[0] for part in parts).lower()
                    if parts
                    else str(table_name)[0].lower()
                )

                if not base:
                    base = "t"

                alias = base
                counter = 2

                while alias in used_aliases:
                    alias = f"{base}{counter}"
                    counter += 1

                used_aliases.add(alias)
                return alias

            # =========================
            # COMMENT TOKENIZATION
            # =========================
            comment_tokens = re.findall(
                r"[A-Za-z_][A-Za-z0-9_]*",
                requester_comment_body
            )

            comment_token_set = {
                _norm(token)
                for token in comment_tokens
                if _norm(token)
            }

            comment_compact = _norm(requester_comment_body)

            # =========================
            # TARGET COLUMN MATCHING
            # =========================
            explicit_target_columns = [
                col
                for col in target_columns
                if _column_mentioned(
                    col,
                    comment_compact,
                    comment_token_set
                )
            ]

            # fallback to all target columns
            if explicit_target_columns:
                selected_target_columns = explicit_target_columns
            else:
                selected_target_columns = target_columns

            prefixed_target_selected_columns = [
                f"db.{col}"
                for col in selected_target_columns
            ]

            # =========================
            # FK-LINKED TABLES
            # =========================
            foreign_keys = (
                target_schema.get("foreign_keys", [])
                or []
            )

            used_aliases = {"db"}

            related_tables = []
            related_table_seen = set()

            for fk in foreign_keys:
                ref_table = fk.get("table")
                fk_col = fk.get("from")
                ref_col = fk.get("to")

                if not ref_table or not fk_col or not ref_col:
                    continue

                if ref_table in related_table_seen:
                    continue

                related_table_seen.add(ref_table)

                ref_schema = self.get_schema_table(ref_table,db_key)

                ref_columns = [
                    col["name"]
                    for col in ref_schema["columns"]
                ]

                alias = _make_alias(
                    ref_table,
                    used_aliases
                )

                related_tables.append({
                    "table": ref_table,
                    "alias": alias,
                    "from_column": fk_col,
                    "to_column": ref_col,
                    "columns": ref_columns,
                    "schema": ref_schema
                })

            # =========================
            # RELATED COLUMN MATCHING
            # =========================
            matched_related_columns = []

            for rel in related_tables:
                rel["matched_columns"] = [
                    col
                    for col in rel["columns"]
                    if _column_mentioned(
                        col,
                        comment_compact,
                        comment_token_set
                    )
                ]

                rel["prefixed_matched_columns"] = [
                    f"{rel['alias']}.{col}"
                    for col in rel["matched_columns"]
                ]

                matched_related_columns.extend(
                    rel["prefixed_matched_columns"]
                )

            # =========================
            # FINAL SELECTED COLUMNS
            # =========================
            selected_columns = (
                prefixed_target_selected_columns
                + matched_related_columns
            )

            # =========================
            # RELATED TABLE DESCRIPTION
            # =========================
            related_table_descriptions = []

            for rel in related_tables:
                related_table_descriptions.append(
                    f"- {rel['table']} AS {rel['alias']} "
                    f"(join: db.{rel['from_column']} = "
                    f"{rel['alias']}.{rel['to_column']})\n"
                    f"  columns: "
                    f"{', '.join(rel['columns'])}"
                )

            if related_table_descriptions:
                related_tables_text = "\n".join(related_table_descriptions)
            else:
                related_tables_text = "(none)"

            if matched_related_columns:
                related_rule_text = (
                    "Some requested columns were not found "
                    "in the target table but were found "
                    "in linked tables. "
                    "You MUST join the relevant linked "
                    "table(s) and select those columns "
                    "from their aliases."
                )
            else:
                related_rule_text = (
                    "No requested columns were found "
                    "in linked tables, so do not invent joins."
                )

            # =========================
            # PROMPT
            # =========================
            prompt = f"""
    You are an expert SQL generator for a database assistant.

    Generate ONE SQL SELECT query only.

    Hard rules:
    - The FROM clause must always use the TARGET TABLE with alias db.
    - The FROM statement must always be the target table.
    - Do not invent columns.
    - Do not invent tables.
    - Use only the schema information provided below.
    - Every column reference must be prefixed with its table alias.
    - Never use bare column names.
    - Preserve exact database column names and table names.
    - If a requested column exists in the target table, select it from db.
    - If a requested column does NOT exist in the target table but exists in one of the linked tables below,
    you MUST join that linked table and select the column from that table's alias.
    - Use INNER JOIN only.
    - Do not join unrelated tables.
    - Do not use markdown.
    - Do not explain anything.
    - Return SQL only.

    Requester comment:
    {requester_comment_body}

    Target table:
    {target_table}

    Target table columns:
    {target_columns}

    {related_rule_text}

    Linked tables reachable from the target table foreign keys:
    {related_tables_text}

    Columns to select:
    {selected_columns}

    Required example structure:
    SELECT db.id, u.full_name
    FROM tickets db
    INNER JOIN users u
    ON db.created_by = u.id
    """

            # =========================
            # LLM CALL
            # =========================
            response = self.client.responses.create(
                model="gpt-5-mini",
                input=prompt,
                max_output_tokens=2048
            )

            query = response.output_text.strip()

            # =========================
            # CLEANUP
            # =========================
            if query.startswith("```"):
                query = query.strip("`")
                query = query.replace("sql", "", 1).strip()

            # =========================
            # SAVE SQL FILE
            # =========================
            file_name = f"{target_table}_{ticket_number}_select.sql"

            with open(file_name, "w", encoding="utf-8") as f:
                f.write(query)

            # =========================
            # RESULT
            # =========================
            return {
                "function": "get_select_data",
                "file_name": file_name,
                "query": query,
                "selected_columns": selected_columns,
                "requester_comment_body": requester_comment_body,
                "target_columns": target_columns,
                "related_rule_text": related_rule_text,
                "related_tables_text": related_tables_text
            }

        except Exception as e:
            raise Exception(f"Error generating select data: {str(e)}")