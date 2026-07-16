# Spreadsheet.py

import pandas as pd
import re
import os
import numpy as np
from database import Database,Database_Selected


class SpreadsheetModule:

    def __init__(self, db_path):    
    #def __init__(self, db_manager=None, default_db_key="agentic", db_path=None):
        self.db = Database(db_path)
        """
        self.db_manager = db_manager
        self.default_db_key = default_db_key

        if db_manager is None:
            if db_path is None:
                raise ValueError("Either db_manager or db_path must be provided.")
            self.db = Database(db_path)
        else:
            self.db = db_manager.get(default_db_key)
        """

    def get_column_names(self, file_name):
        """
        Purpose:
            Extract and clean column names from an Excel or CSV file, removing formatting
            artifacts and returning a standardized list of column headers.
        
        Input:
            file_name (str):
                The path to the input file. Supported formats include:
                    - .xlsx
                    - .xls
                    - .csv
        
        Output:
            dict:
                Returns a dictionary containing:
                    {
                        "file_name": str,
                        "columns": list of str   # cleaned column names
                    }
        
        Guide/Warning:
            - Only supports .xlsx, .xls, and .csv formats; other file types will raise a ValueError.
            - Cleans column names by removing non-breaking spaces, tabs, newlines, and excess whitespace.
            - Empty or whitespace-only column names are ignored.
            - Assumes the file is properly formatted; corrupted or malformed files may raise exceptions.
            - Reads the entire file into memory via pandas; large files may impact performance.
            - Raises FileNotFoundError if the file does not exist.
            - Raises a generic Exception for other read/parse failures—consider more granular handling if needed.
        """

        try:
            # --- Detect file type ---
            _, ext = os.path.splitext(file_name)
            ext = ext.lower()

            # --- Read file based on extension ---
            if ext in [".xlsx", ".xls"]:
                df = pd.read_excel(file_name)

            elif ext == ".csv":
                df = pd.read_csv(file_name)

            else:
                raise ValueError("Unsupported file type. Use .xlsx, .xls, or .csv")

            # --- Clean column names ---
            cleaned_columns = []

            for col in df.columns:
                col = str(col)
                col = col.replace('\xa0', ' ')
                col = re.sub(r'[\t\n\r]+', ' ', col)
                col = re.sub(r'\s+', ' ', col)
                col = col.strip()

                if col:
                    cleaned_columns.append(col)

            return {
                "file_name": file_name,
                "columns": cleaned_columns
            }

        except FileNotFoundError:
            raise FileNotFoundError(f"File '{file_name}' not found in current directory")

        except Exception as e:
            raise Exception(f"Error reading file: {str(e)}")

    def get_mismatched_columns(self, file_name, table_name, schema):
        """
        Purpose:
            Identify columns present in an input file (Excel/CSV) that do not exist in the
            target database table schema.
        
        Input:
            file_name (str):
                The path to the input file containing column headers.
            table_name (str):
                The name of the target database table.
            schema (dict):
                The table schema definition containing column metadata, expected format:
                    {
                        "columns": [
                            {"name": str, ...},
                            ...
                        ]
                    }
        
        Output:
            dict:
                Returns a dictionary containing:
                    {
                        "file_name": str,
                        "table_name": str,
                        "mismatched_columns": list of str   # columns in file not found in DB schema
                    }
        
        Guide/Warning:
            - Comparison is case-insensitive; all column names are normalized to lowercase.
            - Only detects columns present in the file but missing in the database;
              does NOT detect missing required DB columns.
            - Relies on get_column_names(); any failure in file reading will propagate upward.
            - Assumes schema format is correct; missing or malformed "columns" key will raise errors.
            - Does not validate table_name against the database—schema must already correspond correctly.
            - Extra whitespace or formatting issues are handled during column cleaning, but edge cases may persist.
        """

        # Excel columns
        excel_result = self.get_column_names(file_name)
        excel_cols = set([col.lower() for col in excel_result["columns"]])

        # DB columns
        #schema = self.db.get_schema_table(table_name)
        db_cols = set([col["name"].lower() for col in schema["columns"]])

        # Difference
        mismatched = sorted(list(excel_cols - db_cols))

        return {
            "file_name": file_name,
            "table_name": table_name,
            "mismatched_columns": mismatched
        }
    def get_invalid_datatypes_detailed(self, file_name, table_name, schema):
        """
        Purpose:
            Identify row-level datatype mismatches between an input file (Excel/CSV) and a
            database table schema, providing detailed information on invalid values.
        
        Input:
            file_name (str):
                The path to the input file. Supported formats:
                    - .xlsx
                    - .xls
                    - .csv
            table_name (str):
                The name of the target database table.
            schema (dict):
                The table schema definition containing column metadata, expected format:
                    {
                        "columns": [
                            {"name": str, "type": str, ...},
                            ...
                        ]
                    }
        
        Output:
            dict:
                Returns a dictionary containing:
                    {
                        "file_name": str,
                        "table_name": str,
                        "invalid_datatypes": {
                            "column_name": [
                                {"row": int, "value": any},
                                ...
                            ],
                            ...
                        }
                    }
        
        Guide/Warning:
            - Performs case-insensitive column matching between file and schema.
            - Only validates columns that exist in both the file and schema; extra file columns are ignored.
            - Row numbers are offset by +2 to account for header row and zero-based indexing.
            - INTEGER and FLOAT/REAL types are validated using numeric coercion (invalid values become NaN).
            - TEXT validation flags non-string values (excluding nulls); mixed-type columns may produce false positives.
            - Other SQL types (e.g., DATE, BOOLEAN) are not handled and are skipped silently.
            - Loads the entire file into memory using pandas; large datasets may impact performance.
            - Assumes schema structure is valid; malformed schema input will raise runtime errors.
            - No normalization beyond basic column cleaning; hidden formatting issues may still affect validation.
        """    
        # --- Load file ---
        _, ext = os.path.splitext(file_name)
        ext = ext.lower()
    
        if ext in [".xlsx", ".xls"]:
            df = pd.read_excel(file_name)
        elif ext == ".csv":
            df = pd.read_csv(file_name)
        else:
            raise ValueError("Unsupported file type")
    
        # --- Clean column names ---
        df.columns = [
            str(col).replace('\xa0', ' ').strip()
            for col in df.columns
        ]
    
        # --- Get DB schema ---
        #schema = self.db.get_schema_table(table_name)
    
        db_types = {
            col["name"].lower(): col["type"].upper()
            for col in schema["columns"]
        }
    
        invalid_details = {}
    
        for col in df.columns:
            col_lower = col.lower()
    
            if col_lower not in db_types:
                continue
    
            expected_type = db_types[col_lower]
            series = df[col]
    
            invalid_rows = []
    
            # --- INTEGER check ---
            if "INT" in expected_type:
                converted = pd.to_numeric(series, errors='coerce')
                mask = converted.isna() & series.notna()
    
            # --- REAL/FLOAT check ---
            elif "REAL" in expected_type or "FLOAT" in expected_type:
                converted = pd.to_numeric(series, errors='coerce')
                mask = converted.isna() & series.notna()
    
            # --- TEXT check ---
            elif "TEXT" in expected_type:
                # flag values that are not string-like
                mask = series.apply(lambda x: not isinstance(x, str) and pd.notna(x))
    
            else:
                continue
    
            # --- Collect invalid rows ---
            for idx in df[mask].index:
                invalid_rows.append({
                    "row": int(idx) + 2,  # +2 accounts for header + 0-index
                    "value": series.iloc[idx]
                })
    
            if invalid_rows:
                invalid_details[col] = invalid_rows
    
        return {
            "file_name": file_name,
            "table_name": table_name,
            "invalid_datatypes": invalid_details
        }

    def get_mismatched_PKFK_values(self, file_name, table_name, schema,db_key=None):
        """
        Purpose:
            Validate Primary Key (PK) and Foreign Key (FK) values from an input file against
            the database, identifying row-level mismatches where values do not exist in the
            target or referenced tables.
        
        Input:
            file_name (str):
                The path to the input file. Supported formats:
                    - .xlsx
                    - .xls
                    - .csv
            table_name (str):
                The name of the target database table.
            schema (dict):
                The table schema definition containing:
                    {
                        "columns": [
                            {"name": str, "primary_key": bool, ...},
                            ...
                        ],
                        "foreign_keys": [
                            {"from": str, "table": str, "to": str},
                            ...
                        ]
                    }
        
        Output:
            dict:
                Returns a dictionary containing:
                    {
                        "file_name": str,
                        "table_name": str,
                        "mismatched_values": {
                            "primary_key": {
                                "column_name": [
                                    {"row": int, "value": any},
                                    ...
                                ]
                            },
                            "foreign_keys": {
                                "column_name": [
                                    {
                                        "row": int,
                                        "value": any,
                                        "expected_table": str,
                                        "expected_column": str
                                    },
                                    ...
                                ]
                            }
                        }
                    }
        
        Guide/Warning:
            - Performs case-insensitive column matching by normalizing column names to lowercase.
            - Row indices are adjusted (+2) to reflect actual spreadsheet row numbers (header + 0-based index).
            - Normalizes numeric values (e.g., 66.0 → 66) to reduce false mismatches from Excel formatting.
            - Primary Key validation checks if values exist in the target table (useful for updates, not inserts).
            - Foreign Key validation checks existence in referenced tables defined in schema["foreign_keys"].
            - Loads entire reference columns into memory; large tables may impact performance.
            - Does not validate missing required PK/FK columns—only checks those present in the file.
            - Assumes schema integrity; malformed schema (missing keys or fields) will raise runtime errors.
            - No SQL injection protection on table/column names—ensure schema is trusted before use.
        """        
        # --- Instantiate db_selected-------
        db_selected = Database_Selected()

        # --- Helper: normalize values (fix 66.0 -> 66) ---
        def normalize_value(val):
            if isinstance(val, float) and val.is_integer():
                return int(val)
            return val
    
        # --- Load file ---
        _, ext = os.path.splitext(file_name)
        ext = ext.lower()
    
        if ext in [".xlsx", ".xls"]:
            df = pd.read_excel(file_name)
        elif ext == ".csv":
            df = pd.read_csv(file_name)
        else:
            raise ValueError("Unsupported file type")
    
        # --- Clean column names ---
        df.columns = [str(col).strip().lower() for col in df.columns]
    
        # --- Get schema ---
        #schema = self.db.get_schema_table(table_name)
    
        # --- Identify PK ---
        pk_columns = [
            col["name"].lower()
            for col in schema["columns"]
            if col["primary_key"]
        ]
    
        # --- Identify FK ---
        fk_info = schema["foreign_keys"]
    
        mismatches = {
            "primary_key": {},
            "foreign_keys": {}
        }
    
        # =========================
        # 🔹 PRIMARY KEY VALIDATION
        # =========================
        for pk in pk_columns:
            if pk not in df.columns:
                continue
    
            rows = db_selected.fetch_all(
                f"SELECT {pk} FROM {table_name}"
                ,db_key=db_key
            )
            existing_values = set([r[0] for r in rows])
    
            invalid_rows = []
    
            for idx, val in df[pk].items():
                if pd.notna(val) and normalize_value(val) not in existing_values:
                    invalid_rows.append({
                        "row": int(idx) + 2,
                        "value": normalize_value(val)
                    })
    
            if invalid_rows:
                mismatches["primary_key"][pk] = invalid_rows
    
        # =========================
        # 🔹 FOREIGN KEY VALIDATION
        # =========================
        for fk in fk_info:
            col_name = fk["from"].lower()
            ref_table = fk["table"]
            ref_column = fk["to"]
    
            if col_name not in df.columns:
                continue
    
            rows = db_selected.fetch_all(
                f"SELECT {ref_column} FROM {ref_table}"
                ,db_key=db_key
            )
            valid_values = set([r[0] for r in rows])
    
            invalid_rows = []
    
            for idx, val in df[col_name].items():
                if pd.notna(val) and normalize_value(val) not in valid_values:
                    invalid_rows.append({
                        "row": int(idx) + 2,
                        "value": normalize_value(val),
                        "expected_table": ref_table,
                        "expected_column": ref_column
                    })
    
            if invalid_rows:
                mismatches["foreign_keys"][col_name] = invalid_rows
    
        return {
            "file_name": file_name,
            "table_name": table_name,
            "mismatched_values": mismatches
        }

    def get_invalid_duplicates(self, file_name, table_name, schema):
        """
        Purpose:
            Detect row-level duplicate values in an input file for columns that are required
            to be UNIQUE in the database (Primary Keys and UNIQUE indexes).
        
        Input:
            file_name (str):
                The path to the input file. Supported formats:
                    - .xlsx
                    - .xls
                    - .csv
            table_name (str):
                The name of the target database table.
            schema (dict):
                The table schema definition containing:
                    {
                        "columns": [
                            {"name": str, "primary_key": bool, ...},
                            ...
                        ],
                        "indexes": [
                            {"columns": list of str, "unique": bool},
                            ...
                        ]
                    }
        
        Output:
            dict:
                Returns a dictionary containing:
                    {
                        "file_name": str,
                        "table_name": str,
                        "invalid_duplicates": {
                            "column_name": [
                                {"row": int, "value": any},
                                ...
                            ],
                            ...
                        }
                    }
        
        Guide/Warning:
            - Performs case-insensitive column matching by normalizing column names to lowercase.
            - Row indices are offset by +2 to match spreadsheet row numbering (header + zero-based index).
            - Normalizes numeric values (e.g., 66.0 → 66) to avoid false duplicates caused by type differences.
            - Only checks columns marked as primary_key or included in UNIQUE indexes.
            - NULL/NaN values are ignored (consistent with SQLite allowing multiple NULLs in UNIQUE columns).
            - Duplicate detection uses pandas `.duplicated(keep=False)`, marking all occurrences of duplicates.
            - Does not compare against existing database values—only detects duplicates within the file itself.
            - Assumes schema integrity; malformed schema structure will raise runtime errors.
            - Loads entire file into memory; large datasets may impact performance.
        """        
    
        # --- Helper: normalize values (66.0 -> 66) ---
        def normalize_value(val):        
            # Handle numpy integers
            if isinstance(val, (np.integer,)):
                return int(val)
        
            # Handle numpy floats
            if isinstance(val, (np.floating,)):
                if val.is_integer():
                    return int(val)
                return float(val)
        
            # Handle Python float
            if isinstance(val, float) and val.is_integer():
                return int(val)
        
            return val
    
        # --- Load file ---
        _, ext = os.path.splitext(file_name)
        ext = ext.lower()
    
        if ext in [".xlsx", ".xls"]:
            df = pd.read_excel(file_name)
        elif ext == ".csv":
            df = pd.read_csv(file_name)
        else:
            raise ValueError("Unsupported file type")
    
        # --- Clean column names ---
        df.columns = [str(col).strip().lower() for col in df.columns]
    
        # --- Get schema ---
        #schema = self.db.get_schema_table(table_name)
    
        # --- Identify UNIQUE columns ---
        unique_columns = set()
    
        # PK columns
        for col in schema["columns"]:
            if col["primary_key"]:
                unique_columns.add(col["name"].lower())
    
        # UNIQUE indexes
        for idx in schema["indexes"]:
            if idx["unique"]:
                for col in idx["columns"]:
                    unique_columns.add(col.lower())
    
        # --- Detect duplicates ---
        duplicate_results = {}
    
        for col in unique_columns:
            if col not in df.columns:
                continue
    
            series = df[col].apply(normalize_value)
    
            # Skip nulls (NULL allowed multiple times in SQLite)
            series_non_null = series[series.notna()]
    
            # Find duplicates
            dup_mask = series_non_null.duplicated(keep=False)
    
            if dup_mask.any():
                duplicates = []
    
                dup_indices = series_non_null[dup_mask].index
    
                for idx in dup_indices:
                    duplicates.append({
                        "row": int(idx) + 2,
                        "value": normalize_value(series.iloc[idx])
                    })
    
                duplicate_results[col] = duplicates
    
        return {
            "file_name": file_name,
            "table_name": table_name,
            "invalid_duplicates": duplicate_results
        }

    def get_exceeded_char_length(self, file_name, table_name, schema):
        """
        Purpose:
            Validate row-level character length violations in an input file based on CHECK
            constraints defined in the table's CREATE SQL statement, specifically rules like
            LENGTH(column) <= N.
        
        Input:
            file_name (str):
                The path to the input file. Supported formats:
                    - .xlsx
                    - .xls
                    - .csv
            table_name (str):
                The name of the target database table.
            schema (dict):
                The table schema definition containing at least:
                    {
                        "create_sql": str   # full CREATE TABLE statement
                    }
        
        Output:
            dict:
                Returns a dictionary containing:
                    {
                        "file_name": str,
                        "table_name": str,
                        "exceeded_char_length": {
                            "column_name": [
                                {
                                    "row": int,
                                    "value": str,
                                    "length": int,
                                    "max_allowed": int
                                },
                                ...
                            ],
                            ...
                        }
                    }
        
        Guide/Warning:
            - Extracts CHECK constraints directly from schema["create_sql"]; does NOT rely on
              pre-parsed schema fields.
            - Only supports constraints of the form LENGTH(column) <= N; other constraint types are ignored.
            - Column matching is case-insensitive; all column names are normalized to lowercase.
            - Row indices are offset by +2 to match spreadsheet row numbering (header + zero-based index).
            - Converts all values to string before length evaluation; numeric values are measured by their string representation.
            - Skips NULL/NaN values (no validation applied).
            - Regex-based parsing may fail for complex or non-standard SQL formatting.
            - Loads entire file into memory using pandas; large files may impact performance.
            - Assumes create_sql is present and valid; missing or malformed SQL will result in no rules applied.
        """  
        # --- Helper: extract CHECK constraints safely ---
        def extract_check_constraints(create_sql):
            checks = []
            i = 0
            while i < len(create_sql):
                if create_sql[i:i+5].upper() == "CHECK":
                    i += 5
    
                    while i < len(create_sql) and create_sql[i] != '(':
                        i += 1
    
                    if i >= len(create_sql):
                        break
    
                    i += 1
                    start = i
                    depth = 1
    
                    while i < len(create_sql) and depth > 0:
                        if create_sql[i] == '(':
                            depth += 1
                        elif create_sql[i] == ')':
                            depth -= 1
                        i += 1
    
                    checks.append(create_sql[start:i-1])
                else:
                    i += 1
    
            return checks
    
        # --- Load file ---
        _, ext = os.path.splitext(file_name)
        ext = ext.lower()
    
        if ext in [".xlsx", ".xls"]:
            df = pd.read_excel(file_name)
        elif ext == ".csv":
            df = pd.read_csv(file_name)
        else:
            raise ValueError("Unsupported file type")
    
        # --- Clean column names ---
        df.columns = [str(col).strip().lower() for col in df.columns]
    
        # --- Get schema ---
        #schema = self.db.get_schema_table(table_name)
        create_sql = schema.get("create_sql", "")
    
        # --- Extract CHECK constraints safely ---
        check_constraints = extract_check_constraints(create_sql)
    
        # --- Extract length rules ---
        length_rules = {}
    
        for chk in check_constraints:
            matches = re.findall(
                r'length\(["\']?(\w+)["\']?\)\s*<=\s*(\d+)',
                chk,
                re.IGNORECASE
            )
            for col, max_len in matches:
                length_rules[col.lower()] = int(max_len)
    
        # --- Validate row-level ---
        exceeded = {}
    
        for col, max_len in length_rules.items():
            if col not in df.columns:
                continue
    
            invalid_rows = []
    
            for idx, val in df[col].items():
                if pd.isna(val):
                    continue
    
                val_str = str(val)
    
                if len(val_str) > max_len:
                    invalid_rows.append({
                        "row": int(idx) + 2,
                        "value": val_str,
                        "length": len(val_str),
                        "max_allowed": max_len
                    })
    
            if invalid_rows:
                exceeded[col] = invalid_rows
    
        return {
            "file_name": file_name,
            "table_name": table_name,
            "exceeded_char_length": exceeded
        }

    def get_not_exclusive_value(self, file_name, table_name, schema):
        """
        Purpose:
            Validate row-level values in an input file against CHECK IN(...) constraints
            defined in the table's CREATE SQL, identifying values not included in the
            allowed set.
        
        Input:
            file_name (str):
                The path to the input file. Supported formats:
                    - .xlsx
                    - .xls
                    - .csv
            table_name (str):
                The name of the target database table.
            schema (dict):
                The table schema definition containing at least:
                    {
                        "create_sql": str   # full CREATE TABLE statement
                    }
        
        Output:
            dict:
                Returns a dictionary containing:
                    {
                        "file_name": str,
                        "table_name": str,
                        "not_exclusive_value": {
                            "column_name": [
                                {
                                    "row": int,
                                    "value": str,
                                    "allowed_values": list of str
                                },
                                ...
                            ],
                            ...
                        }
                    }
        
        Guide/Warning:
            - Extracts CHECK constraints directly from schema["create_sql"]; does NOT rely on
              pre-parsed schema fields.
            - Only supports constraints of the form: column IN ('A','B',...) or equivalent quoting styles.
            - Column matching is case-insensitive; all column names are normalized to lowercase.
            - Row indices are offset by +2 to match spreadsheet row numbering (header + zero-based index).
            - Values are converted to string and stripped before comparison; type differences may affect matching.
            - NULL/NaN values are skipped and not validated.
            - Regex-based parsing may fail for complex SQL expressions or multiple conditions within a single CHECK.
            - Loads entire file into memory using pandas; large files may impact performance.
            - Assumes create_sql is present and valid; missing or malformed SQL will result in no rules applied.
        """    
    
        # --- Helper: extract CHECK constraints safely (handles nested parentheses) ---
        def extract_check_constraints(create_sql):
            checks = []
            i = 0
            while i < len(create_sql):
                if create_sql[i:i+5].upper() == "CHECK":
                    i += 5
    
                    while i < len(create_sql) and create_sql[i] != '(':
                        i += 1
                    if i >= len(create_sql):
                        break
    
                    i += 1
                    start = i
                    depth = 1
    
                    while i < len(create_sql) and depth > 0:
                        if create_sql[i] == '(':
                            depth += 1
                        elif create_sql[i] == ')':
                            depth -= 1
                        i += 1
    
                    checks.append(create_sql[start:i-1])
                else:
                    i += 1
    
            return checks
    
        # --- Helper: parse IN(...) rules ---
        def extract_in_rules(checks):
            """
            Returns: {column_name: set(allowed_values)}
            """
            rules = {}
    
            for chk in checks:
                # match: "col" IN ('A','B') OR col IN ("A","B")
                m = re.search(
                    r'["`\[]?(\w+)["`\]]?\s+IN\s*\((.*?)\)',
                    chk,
                    re.IGNORECASE
                )
                if not m:
                    continue
    
                col = m.group(1).lower()
                raw_vals = m.group(2)
    
                # extract quoted values
                vals = re.findall(r"'([^']*)'|\"([^\"]*)\"", raw_vals)
                cleaned = set(v1 or v2 for v1, v2 in vals)
    
                if cleaned:
                    rules[col] = cleaned
    
            return rules
    
        # --- Load file ---
        _, ext = os.path.splitext(file_name)
        ext = ext.lower()
    
        if ext in [".xlsx", ".xls"]:
            df = pd.read_excel(file_name)
        elif ext == ".csv":
            df = pd.read_csv(file_name)
        else:
            raise ValueError("Unsupported file type")
    
        # --- Clean column names ---
        df.columns = [str(col).strip().lower() for col in df.columns]
    
        # --- Get schema ---
        #schema = self.db.get_schema_table(table_name)
        create_sql = schema.get("create_sql", "")
    
        # --- Extract CHECK constraints safely ---
        checks = extract_check_constraints(create_sql)
    
        # --- Extract IN rules ---
        in_rules = extract_in_rules(checks)
    
        # --- Validate row-level ---
        invalid = {}
    
        for col, allowed_values in in_rules.items():
            if col not in df.columns:
                continue
    
            invalid_rows = []
    
            for idx, val in df[col].items():
                if pd.isna(val):
                    continue
    
                val_str = str(val).strip()
    
                if val_str not in allowed_values:
                    invalid_rows.append({
                        "row": int(idx) + 2,
                        "value": val_str,
                        "allowed_values": sorted(list(allowed_values))
                    })
    
            if invalid_rows:
                invalid[col] = invalid_rows
    
        return {
            "file_name": file_name,
            "table_name": table_name,
            "not_exclusive_value": invalid
        }        


    def get_fk_constraint(
        self,
        file_name,
        table_name,
        schema,
        db_key=None,
        action=None
    ):
        """
        Purpose:
            Validate foreign-key dependency violations.

        Rules:
            - UPDATE:
                No validation required because the first column
                (PK) is never allowed to be updated.

            - DELETE:
                Prevent deletion of rows that are referenced
                by foreign keys from other tables.

        Output:
            {
                "file_name": str,
                "table_name": str,
                "fk_constraint": {
                    "delete_blocked": [...]
                }
            }
        """

        # -------------------------
        # Normalize action
        # -------------------------
        action = (action or "").strip().upper()

        # -------------------------
        # UPDATE
        # -------------------------
        if action == "UPDATE":
            return {
                "file_name": file_name,
                "table_name": table_name,
                "fk_constraint": {
                    "delete_blocked": []
                }
            }

        # -------------------------
        # DELETE only beyond this point
        # -------------------------
        if action != "DELETE":
            raise ValueError(
                "action must be either 'UPDATE' or 'DELETE'"
            )

        # -------------------------
        # Load file
        # -------------------------
        _, ext = os.path.splitext(file_name)
        ext = ext.lower()

        if ext in [".xlsx", ".xls"]:
            df = pd.read_excel(file_name)

        elif ext == ".csv":
            df = pd.read_csv(file_name)

        else:
            raise ValueError("Unsupported file type")

        # -------------------------
        # Normalize columns
        # -------------------------
        df.columns = [
            str(col).strip().lower()
            for col in df.columns
        ]

        # -------------------------
        # First column = PK
        # -------------------------
        pk_column = df.columns[0]

        # -------------------------
        # Init DB
        # -------------------------
        db = Database_Selected()

        violations = {
            "delete_blocked": []
        }

        # -------------------------
        # Get all tables
        # -------------------------
        tables = db.fetch_all(
            """
            SELECT name
            FROM sqlite_master
            WHERE type='table'
            """,
            db_key=db_key
        )

        # -------------------------
        # Find child tables
        # referencing table_name
        # -------------------------
        referencing_fks = []

        for tbl in tables:

            child_table = tbl[0]

            fk_rows = db.fetch_all(
                f'PRAGMA foreign_key_list("{child_table}")',
                db_key=db_key
            )

            for fk in fk_rows:

                parent_table = fk[2]
                child_column = fk[3]
                parent_column = fk[4]

                if parent_table.lower() == table_name.lower():

                    referencing_fks.append({
                        "child_table": child_table,
                        "child_column": child_column,
                        "parent_column": parent_column
                    })

        # -------------------------
        # No FK references
        # -------------------------
        if not referencing_fks:
            return {
                "file_name": file_name,
                "table_name": table_name,
                "fk_constraint": violations
            }

        # -------------------------
        # Validate DELETE
        # -------------------------
        for fk in referencing_fks:

            child_table = fk["child_table"]
            child_column = fk["child_column"]
            parent_column = fk["parent_column"]

            # Only validate if this FK points
            # to the uploaded PK column
            if parent_column.lower() != pk_column:
                continue

            for idx, row in df.iterrows():

                pk_value = row[pk_column]

                if pd.isna(pk_value):
                    continue

                ref_count = db.fetch_all(
                    f"""
                    SELECT COUNT(*)
                    FROM "{child_table}"
                    WHERE "{child_column}" = ?
                    """,
                    db_key=db_key,
                    params=(pk_value,)
                )[0][0]

                if ref_count <= 0:
                    continue

                violations["delete_blocked"].append({
                    "row": int(idx) + 2,
                    "column": parent_column,
                    "value": str(pk_value),
                    "referenced_by_table": child_table,
                    "referenced_by_column": child_column,
                    "reference_count": ref_count
                })

        return {
            "file_name": file_name,
            "table_name": table_name,
            "fk_constraint": violations
        }



    def get_derived_col_constraint(
        self,
        file_name,
        table_name,
        schema
    ):
        """
        Purpose:
            Validate attempts to INSERT or UPDATE
            GENERATED ALWAYS columns.

        Output:
            {
                "file_name": str,
                "table_name": str,
                "derived_col_constraint": {
                    "column_name": {
                        "expression": str,
                        "rows": [
                            {
                                "row": int,
                                "value": any
                            }
                        ]
                    }
                }
            }
        """

        import os
        import re
        import pandas as pd

        # -------------------------
        # Load file
        # -------------------------
        _, ext = os.path.splitext(file_name)
        ext = ext.lower()

        if ext in [".xlsx", ".xls"]:
            df = pd.read_excel(file_name)

        elif ext == ".csv":
            df = pd.read_csv(file_name)

        else:
            raise ValueError(
                f"Unsupported file type: {ext}"
            )

        # -------------------------
        # Normalize Excel columns
        # -------------------------
        df.columns = [
            str(col)
            .strip()
            .lower()
            .replace(" ", "_")
            for col in df.columns
        ]

        # -------------------------
        # Get CREATE TABLE SQL
        # -------------------------
        create_sql = schema.get("create_sql", "")

        if not create_sql:
            return {
                "file_name": file_name,
                "table_name": table_name,
                "derived_col_constraint": {}
            }

        # -------------------------
        # Extract generated columns
        # -------------------------
        generated_cols = {}

        pattern = re.compile(
            r'(\w+)\s+GENERATED\s+ALWAYS\s+AS\s*\((.*?)\)\s+(?:VIRTUAL|STORED)',
            re.IGNORECASE | re.DOTALL
        )

        for match in pattern.finditer(create_sql):

            col_name = (
                match.group(1)
                .strip()
                .lower()
            )

            expression = (
                match.group(2)
                .strip()
                .replace("\r", " ")
                .replace("\n", " ")
            )

            generated_cols[col_name] = expression

        # -------------------------
        # Validate
        # -------------------------
        violations = {}

        for gen_col, expression in generated_cols.items():

            if gen_col not in df.columns:
                continue

            invalid_rows = []

            for idx, value in df[gen_col].items():

                if pd.isna(value):
                    continue

                invalid_rows.append({
                    "row": int(idx) + 2,
                    "value": value
                })

            if invalid_rows:

                violations[gen_col] = {
                    "expression": expression,
                    "rows": invalid_rows
                }

        # -------------------------
        # Return result
        # -------------------------
        return {
            "file_name": file_name,
            "table_name": table_name,
            "derived_col_constraint": violations
        }


    def get_row_count(self, file_name):
        """
        Purpose:
            Count the total number of non-empty data rows in an input file, excluding rows
            that are fully empty or contain only whitespace.
        
        Input:
            file_name (str):
                The path to the input file. Supported formats:
                    - .xlsx
                    - .xls
                    - .csv
        
        Output:
            dict:
                Returns a dictionary containing:
                    {
                        "file_name": str,
                        "row_count": int   # number of non-empty rows
                    }
        
        Guide/Warning:
            - Converts all values to string and strips whitespace before evaluation.
            - Rows containing only empty strings or whitespace are excluded from the count.
            - NaN values are converted to string "nan" and then normalized to empty strings.
            - Loads the entire file into memory using pandas; large files may impact performance.
            - Assumes the file has a standard tabular structure; malformed files may raise errors.
            - Raises FileNotFoundError if the file does not exist.
            - Raises a generic Exception for other file read or processing errors.
        """
        try:
            # --- Detect file type ---
            _, ext = os.path.splitext(file_name)
            ext = ext.lower()
    
            if ext in [".xlsx", ".xls"]:
                df = pd.read_excel(file_name)
            elif ext == ".csv":
                df = pd.read_csv(file_name)
            else:
                raise ValueError("Unsupported file type")
    
            # --- Convert all values to string safely ---
            df_str = df.astype(str)
    
            # --- Strip whitespace ---
            df_str = df_str.apply(lambda col: col.str.strip())
    
            # --- Replace 'nan' string (from NaN conversion) ---
            df_str = df_str.replace("nan", "")
    
            # --- Keep rows that are NOT fully empty ---
            df_clean = df_str[~(df_str == "").all(axis=1)]
    
            row_count = len(df_clean)
    
            return {
                "file_name": file_name,
                "row_count": row_count
            }
    
        except FileNotFoundError:
            raise FileNotFoundError(f"File '{file_name}' not found")
    
        except Exception as e:
            raise Exception(f"Error reading file: {str(e)}")

    def get_spreadsheet(self, file_name):
        """
        Purpose:
            Perform pure ingestion of a spreadsheet file (Excel or CSV) and return its contents
            as a JSON-safe structure with all values normalized to string format.
        
        Input:
            file_name (str):
                The path to the input file. Supported formats:
                    - .xlsx (reads left-most sheet only)
                    - .xls  (reads left-most sheet only)
                    - .csv
        
        Output:
            dict:
                Returns a dictionary containing:
                    {
                        "file_name": str,
                        "columns": list of str,
                        "rows": list of dict,   # each row as {column: value}
                        "row_count": int
                    }
        
        Guide/Warning:
            - All values are forcibly cast to string to ensure consistent ingestion behavior.
            - The string "nan" (introduced by pandas) is converted back to np.nan, then to None in output.
            - No cleaning, trimming, or validation is performed beyond minimal normalization.
            - Excel files read only the first (left-most) sheet; other sheets are ignored.
            - Output is JSON-safe: NaN values are converted to None.
            - Loads the entire file into memory; large files may impact performance.
            - Assumes standard tabular structure; malformed files may raise exceptions.
            - Raises FileNotFoundError if the file does not exist.
            - Raises a generic Exception for other read/processing errors.
        """
    
        try:
            # --- Detect file type ---
            _, ext = os.path.splitext(file_name)
            ext = ext.lower()
    
            # =========================
            # 🔹 LOAD FILE (AS-IS)
            # =========================
            if ext in [".xlsx", ".xls"]:
                df = pd.read_excel(
                    file_name,
                    sheet_name=0,   # LEFT-MOST sheet
                    dtype=str
                )
    
            elif ext == ".csv":
                df = pd.read_csv(
                    file_name,
                    dtype=str
                )
    
            else:
                raise ValueError("Unsupported file type. Use .xlsx, .xls, or .csv")
    
            # =========================
            # 🔹 FORCE STRING OUTPUT
            # =========================
            df = df.astype(str)
    
            # =========================
            # 🔹 FIX PANDAS ARTIFACT ONLY
            # =========================
            df = df.replace("nan", np.nan)
    
            # =========================
            # 🔹 MCP-SAFE OUTPUT
            # =========================
            return {
                "file_name": file_name,
                "columns": list(df.columns),
                "rows": df.where(pd.notnull(df), None).to_dict(orient="records"),
                "row_count": len(df)
            }
    
        except FileNotFoundError:
            raise FileNotFoundError(f"File '{file_name}' not found")
    
        except Exception as e:
            raise Exception(f"Error reading spreadsheet: {str(e)}")


   

    def set_preupdate_data_excel(self, sql_file, db_key=None):
        """
        Purpose:
            Execute a SQL query from a file and export the result set to an Excel file
            with column headers included.
        
        Input:
            sql_file (str):
                The path to the .sql file containing the query to be executed.
        
        Output:
            dict:
                Returns a dictionary containing:
                    {
                        "excel_file": str,     # generated .xlsx file path
                        "rows_exported": int,  # number of rows in result set
                        "columns": list of str
                    }
        
        Guide/Warning:
            - The SQL file must contain a valid, non-empty query; otherwise a ValueError is raised.
            - Output file name is derived by replacing ".sql" with ".xlsx" in the input path.
            - Executes the query directly; ensure the SQL is safe and trusted (no sanitization is applied).
            - Loads the entire query result into memory via pandas; large datasets may impact performance.
            - Overwrites existing Excel file if the same name already exists.
            - Requires a valid database connection; failures will raise exceptions.
            - Raises a generic Exception on failure—consider more granular error handling if needed.
        """
        # --- Instantiate db_selected-------
        db_selected = Database_Selected()
    
        try:
            # =========================
            # 🔹 READ SQL FILE
            # =========================
            with open(sql_file, "r") as f:
                query = f.read().strip()
    
            if not query:
                raise ValueError("SQL file is empty")
    
            # =========================
            # 🔹 EXECUTE QUERY
            # =========================
            with db_selected.connect(db_key) as conn:
                df = pd.read_sql_query(query, conn)
    
            # =========================
            # 🔹 OUTPUT FILE NAME
            # =========================
            excel_file = sql_file.replace(".sql", ".xlsx")
    
            # =========================
            # 🔹 EXPORT TO EXCEL
            # =========================
            df.to_excel(excel_file, index=False)
    
            return {
                "excel_file": excel_file,
                "rows_exported": len(df),
                "columns": list(df.columns)
            }
    
        except Exception as e:
            raise Exception(f"Error generating Excel from SQL: {str(e)}")            


    




    def set_postupdate_data_excel(self, sql_file,db_key=None):
        """
        Purpose:
            Execute a post-update SQL query from a file and export the resulting dataset
            to an Excel file with column headers included.
        
        Input:
            sql_file (str):
                The path to the .sql file containing the query to execute.
        
        Output:
            dict:
                Returns a dictionary containing:
                    {
                        "excel_file": str,     # generated .xlsx file path
                        "rows_exported": int,  # number of rows in result set
                        "columns": list of str
                    }
        
        Guide/Warning:
            - Input must be a .sql file; otherwise a ValueError is raised.
            - The SQL file must contain a valid, non-empty query.
            - Output file name is generated by replacing the .sql extension with .xlsx.
            - Executes SQL directly without sanitization—ensure the file is trusted.
            - Loads the entire result set into memory using pandas; large queries may impact performance.
            - Existing Excel files with the same name will be overwritten.
            - Requires a valid database connection; failures will raise exceptions.
            - Raises a generic Exception on failure—consider more granular error handling if needed.
        """
        # --- Instantiate db_selected-------
        db_selected = Database_Selected()
    
        try:
            # =========================
            # 🔹 VALIDATE INPUT
            # =========================
            if not sql_file.endswith(".sql"):
                raise ValueError("Input file must be a .sql file")
    
            # =========================
            # 🔹 READ SQL FILE
            # =========================
            with open(sql_file, "r") as f:
                query = f.read().strip()
    
            if not query:
                raise ValueError("SQL file is empty")
    
            # =========================
            # 🔹 EXECUTE QUERY
            # =========================
            with db_selected.connect(db_key) as conn:
                df = pd.read_sql_query(query, conn)
    
            # =========================
            # 🔹 GENERATE OUTPUT NAME
            # =========================
            excel_file = os.path.splitext(sql_file)[0] + ".xlsx"
    
            # =========================
            # 🔹 EXPORT TO EXCEL
            # =========================
            df.to_excel(excel_file, index=False)
    
            return {
                "excel_file": excel_file,
                "rows_exported": len(df),
                "columns": list(df.columns)
            }
    
        except Exception as e:
            raise Exception(f"Error generating postupdate Excel: {str(e)}")            


    def set_data_select_excel(self, sql_file,db_key=None):
        """
        Purpose:
            Execute a SQL SELECT query from a .sql file and export the result set
            into an Excel file with column headers included.

        Input:
            sql_file (str):
                The path to the .sql file containing the query to execute.

        Output:
            dict:
                Returns a dictionary containing:
                    {
                        "excel_file": str,     # generated .xlsx file path
                        "rows_exported": int,  # number of rows in result set
                        "columns": list of str
                    }

        Guide/Warning:
            - Input must be a .sql file; otherwise a ValueError is raised.
            - The SQL file must contain a valid, non-empty query.
            - Output file name is generated by replacing the .sql extension with .xlsx.
            - Executes SQL directly without sanitization, so the file must be trusted.
            - Loads the full result set into memory via pandas.
            - Existing Excel files with the same name will be overwritten.
            - Requires a valid database connection; failures will raise exceptions.
        """
        # --- Instantiate db_selected-------
        db_selected = Database_Selected()

        try:
            # =========================
            # 🔹 VALIDATE INPUT
            # =========================
            if not sql_file.endswith(".sql"):
                raise ValueError("Input file must be a .sql file")

            # =========================
            # 🔹 READ SQL FILE
            # =========================
            with open(sql_file, "r", encoding="utf-8") as f:
                query = f.read().strip()

            if not query:
                raise ValueError("SQL file is empty")

            # =========================
            # 🔹 EXECUTE QUERY
            # =========================
            with db_selected.connect(db_key) as conn:
                df = pd.read_sql_query(query, conn)

            # =========================
            # 🔹 GENERATE OUTPUT NAME
            # =========================
            excel_file = os.path.splitext(sql_file)[0] + ".xlsx"

            # =========================
            # 🔹 EXPORT TO EXCEL
            # =========================
            df.to_excel(excel_file, index=False)

            return {
                "excel_file": excel_file,
                "rows_exported": len(df),
                "columns": list(df.columns)
            }

        except Exception as e:
            raise Exception(f"Error generating select Excel: {str(e)}")            