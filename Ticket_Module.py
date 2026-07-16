# Ticket_Module.py

import warnings
warnings.filterwarnings("ignore")

from SQL_Module import SQLModule
from My_Semantic_Search import CosineSearch
from database import Database,Database_Selected
from openai import OpenAI
import math
import re
import json
import os
import shutil
import time
import datetime
import sqlite3

DB_PATH = r"C:\xampp\htdocs\agentic_ticketing\agentic.db"

OPENAI_API_KEY = 'TEST'

client = OpenAI(api_key=OPENAI_API_KEY)
sql = SQLModule(DB_PATH)


class TicketModule:
    def __init__(self, db_path):
        self.db = Database(db_path=DB_PATH)
        self.client = OpenAI(api_key=OPENAI_API_KEY)        
        

    def get_ticket_creator(self, id):
        """
        Purpose:
            Retrieve the details of the user who created a specific ticket.
        
        Input:
            id (int):
                The unique identifier of the ticket.
        
        Output:
            dict or None:
                Returns a dictionary containing the ticket creator's details if found:
                    {
                        "id": int,
                        "full_name": str,
                        "email": str
                    }
                Returns None if the ticket or creator is not found.
        
        Guide/Warning:
            - Uses INNER JOIN; if the ticket exists but the referenced user does not,
              no result will be returned.
            - Assumes referential integrity between tickets.created_by and users.id.
            - Relies on fixed column ordering (row indices); modifying the SELECT clause
              requires updating the mapping.
            - No error handling is implemented; database issues will propagate upward.
            - Returns None when no record is found—caller must handle this case safely.
        """
        row = self.db.fetch_one(
            """
            SELECT u.id, u.full_name, u.email
            FROM tickets t
            INNER JOIN users u
                ON u.id = t.created_by
            WHERE t.id = ?
            """,
            (id,)
        )
    
        if row:
            return {
                "id": row[0],
                "full_name": row[1],
                "email": row[2]
            }
    
        return None

    def get_recent_comment(self, ticket_id, recent_index=0):
        """
        Purpose:
            Retrieve a recent comment associated with a given ticket, including
            sender details such as identity, user classification, and approver status.

        Input:
            ticket_id (int):
                The unique identifier of the ticket whose comment is requested.

            recent_index (int, optional):
                Zero-based index of the comment to retrieve, ordered from newest to oldest.
                recent_index=0 means the latest comment,
                recent_index=1 means the second latest comment, and so on.

        Output:
            dict or None:
                Returns a dictionary containing the requested comment details if found:
                {
                    "body": str,
                    "sender_id": int,
                    "email": str,
                    "full_name": str,
                    "user_type": str,
                    "is_approver": bool
                }

                Returns None if no comments exist for the given ticket.

        Guide/Warning:
            - Uses ORDER BY m.id DESC with LIMIT and OFFSET to fetch comments by recency.
            - Assumes higher IDs correspond to more recent entries.
            - INNER JOIN is used across all tables; if any related record is missing,
            no result will be returned.
            - Relies on fixed column indexing (row positions); modifying the SELECT clause
            requires updating the mapping logic.
            - No validation is performed on ticket_id or recent_index—ensure both are valid before calling.
            - Returns None when no comment is found—caller must handle this case appropriately.
        """
        row = self.db.fetch_one(
            """
                SELECT 
                    m.body,
                    m.sender_id,
                    sender.email,
                    sender.full_name,
                    sender.user_type,
                    CASE
                        WHEN creator.reports_to = m.sender_id
                            THEN True
                        ELSE False
                    END AS is_approver
                FROM messages AS m
                INNER JOIN users AS sender
                    ON sender.id = m.sender_id 
                INNER JOIN tickets AS t
                    ON t.id = m.ticket_id
                INNER JOIN users AS creator
                    ON creator.id = t.created_by
                WHERE m.ticket_id = ? 
                ORDER BY m.id DESC
                LIMIT 1 OFFSET ?;
            """,
            (ticket_id, recent_index)
        )

        if row:
            return {
                "body": row[0],
                "sender_id": row[1],
                "email": row[2],
                "full_name": row[3],
                "user_type": row[4],
                "is_approver": row[5]
            }

        return None

    def get_approval_asked(self, ticket_id):
        """
        Purpose:
            Determine whether approval has been requested for a specific ticket.
        
        Input:
            ticket_id (int):
                The unique identifier of the ticket.
        
        Output:
            bool:
                Returns True if approval has been asked (is_approval_asked is truthy),
                otherwise False. Returns False if the ticket does not exist.
        
        Guide/Warning:
            - Converts the database value to bool; non-zero/non-null values evaluate to True.
            - Returns False both when approval is not asked and when the ticket is not found—
              callers cannot distinguish between these cases without additional checks.
            - Assumes the is_approval_asked column exists and stores boolean-compatible values.
            - No validation is performed on ticket_id.
        """
        row = self.db.fetch_one(
            "SELECT is_approval_asked FROM tickets WHERE id = ?",
            (ticket_id,)
        )
    
        if row:
            return bool(row[0])
        
        return False      
    
    def set_approval_asked(self, ticket_id, value):
        """
        Purpose:
            Update the approval request status (is_approval_asked) for a specific ticket.
        
        Input:
            ticket_id (int):
                The unique identifier of the ticket to be updated.
            value (bool or int):
                The value to set for is_approval_asked (typically True/False or 1/0).
        
        Output:
            None:
                This function performs an update operation and does not return a value.
        
        Guide/Warning:
            - Does not verify whether the ticket exists; no update will occur if the ID is invalid.
            - Does not confirm if the update was successful (e.g., affected rows count is not checked).
            - Ensure value is compatible with the database schema (boolean or integer representation).
            - No transaction handling is shown—ensure commit/rollback is managed appropriately.
            - Improper use may overwrite existing approval state; use cautiously in workflows.
        """
        self.db.execute(
            "UPDATE tickets SET is_approval_asked = ? WHERE id = ?",
            (value,ticket_id,)
        )
        #self.db.commit()




    def send_comment(self, ticket_id, body, attachment=None):
        """
        Purpose:
            Create a new comment for a ticket, optionally handling file attachments by copying them
            into a local uploads directory and storing their relative paths in the database.
        
        Input:
            ticket_id (int):
                The unique identifier of the ticket where the comment will be added.
            body (str):
                The textual content of the comment.
            attachment (str or list of str, optional):
                File path or list of file paths to be attached. Each file will be copied to
                the uploads directory and stored as a relative path.
        
        Output:
            dict:
                Returns a result object containing:
                    {
                        "status": str,                # "SUCCESS" if operation completes
                        "ticket_id": int,
                        "attachments_saved": list,    # list of relative file paths
                        "attachments_count": int
                    }
        
        Guide/Warning:
            - Attachments are physically copied to a fixed directory (BASE_DIR/uploads); ensure
              this path exists and has proper write permissions.
            - Filenames are prefixed with a timestamp to reduce collision risk, but rapid uploads
              within the same second may still collide.
            - Only relative paths are stored in the database (e.g., "uploads/filename"); do not
              expect absolute paths during retrieval.
            - No file type or size validation is performed—this may introduce security risks.
            - sender_id is hardcoded (8); this should be dynamic in a real system.
            - Raises an exception if any file path is invalid or if a copy operation fails.
            - No transaction handling is shown; partial failures (e.g., some files copied but DB insert fails)
              may leave orphaned files.
        """
    
        try:
            BASE_DIR = r"C:\xampp\htdocs\agentic_ticketing"
            UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
    
            os.makedirs(UPLOAD_DIR, exist_ok=True)
    
            attachment_str = None
            saved_files = []
    
            # =========================
            # 🔹 HANDLE ATTACHMENTS
            # =========================
            if attachment:
    
                if isinstance(attachment, str):
                    attachments = [attachment]
                elif isinstance(attachment, list):
                    attachments = attachment
                else:
                    raise ValueError("attachment must be string or list")
    
                for file_path in attachments:
    
                    if not os.path.exists(file_path):
                        raise Exception(f"File not found: {file_path}")
    
                    file_name = os.path.basename(file_path)
    
                    # 🔥 timestamp prefix
                    timestamp = int(time.time())
                    new_filename = f"{timestamp}_{file_name}"
    
                    dest_path = os.path.join(UPLOAD_DIR, new_filename)
    
                    # copy file
                    shutil.copy(file_path, dest_path)
    
                    # 🔥 store RELATIVE path (important)
                    relative_path = f"uploads/{new_filename}"
                    saved_files.append(relative_path)
    
                attachment_str = json.dumps(saved_files)
    
            # =========================
            # 🔹 INSERT MESSAGE
            # =========================
            self.db.execute(
                """
                INSERT INTO messages(sender_id, created_at, ticket_id, body, attachment)
                VALUES (8, datetime('now'), ?, ?, ?)
                """,
                (ticket_id, body, attachment_str)
            )
    
            return {
                "status": "SUCCESS",
                "ticket_id": ticket_id,
                "attachments_saved": saved_files,
                "attachments_count": len(saved_files)
            }
    
        except Exception as e:
            raise Exception(f"Error sending comment: {str(e)}")



    def get_invalid_approval_asked(self, ticket_id):
        """
        Purpose:
            Validate whether an approval request for a ticket is invalid based on the most recent
            comment and current ticket state. If invalid, automatically logs a system response
            explaining the reason.
        
        Input:
            ticket_id (int):
                The unique identifier of the ticket to validate.
        
        Output:
            tuple (bool, str or None):
                Returns a tuple:
                    (True, reason)  -> if the approval request is invalid
                    (False, None)   -> if the approval request is valid and has been marked as asked
        
        Guide/Warning:
            - Relies on get_recent_comment(); if no comment exists, this may raise an error
              when accessing comment fields (no null check is implemented).
            - Only users with user_type == 'Admin' are allowed to request approval.
            - Automatically sends a comment explaining the rejection reason using send_comment().
            - If approval is already marked as asked, prevents duplicate approval requests.
            - On valid request, immediately updates the ticket state via set_approval_asked().
            - Side effects include both database updates and message insertion—this is not a pure function.
            - Comment-based approval detection logic is currently disabled (commented out);
              validation depends solely on user_type and ticket state.
        """
        comment = self.get_recent_comment(ticket_id)

        # No comment or comment does not ask for approval
        #if not comment or not self.is_approval_asked(comment['body']):
            #return False, None
    
        # Unauthorized user
        if comment['user_type'] != 'Admin':
            reason = "You are not authorized to ask approval."
            self.send_comment(ticket_id, reason)
            return True, reason
    
        # Approval already pending
        if self.get_approval_asked(ticket_id):
            reason = "This ticket already has a pending approval request."
            self.send_comment(ticket_id, reason)
            return True, reason
    
        # Valid approval request
        self.set_approval_asked(ticket_id, 1)
        return False, None        

    def get_invalid_approver(self, ticket_id, creator_approver):
        """
        Purpose:
            Validate whether the user attempting to approve a ticket matches the expected
            approver (i.e., the ticket creator's assigned approver). If invalid, logs a
            comment explaining the mismatch.
        
        Input:
            ticket_id (int):
                The unique identifier of the ticket.
            creator_approver (str):
                The expected approver's full name (typically derived from the ticket creator's hierarchy).
        
        Output:
            tuple (bool, str):
                Returns a tuple:
                    (True, reason)   -> if the attempting approver is invalid
                    (False, "Valid approver") -> if the approver is valid
        
        Guide/Warning:
            - Relies on get_recent_comment(); if no comment exists, accessing fields may raise errors.
            - Comparison is case-insensitive but depends on exact name matching; inconsistencies
              (e.g., spacing, formatting) may cause false negatives.
            - Sends an automatic comment via send_comment() when validation fails (side effect).
            - Assumes recent_comment['full_name'] represents the attempting approver.
            - Does not verify ticket existence explicitly; failures may propagate from called methods.
        """
        creator = self.get_ticket_creator(ticket_id)
        recent_comment = self.get_recent_comment(ticket_id)
    
        attempting_approver = recent_comment['full_name']
    
        if creator_approver.lower() != attempting_approver.lower():
            reason = (
                f"Invalid approver. Ticket creator's approver is "
                f"{creator_approver.lower()} while the attempting approver is "
                f"{attempting_approver.lower()}."
            )
            self.send_comment(ticket_id, reason)
            return True, reason    
        return False, "Valid approver"

    def get_table_from_comment(self, text: str,db_key=None):
        """
        Purpose:
            Extract exactly one existing SQLite table name from free-form text.
    
        Output:
            - valid table name
            - error#1: No target table found
            - error#2: Multiple target table found (<tables>)
        """
        # --- Instantiate db_selected-------
        db_selected = Database_Selected()
    
        if not text or not str(text).strip():
            return "error#1: No target table found"
    
        table_rows = db_selected.fetch_all("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name NOT LIKE 'sqlite_%'
        """,db_key=db_key)
    
        existing_tables = [row[0] for row in table_rows]
    
        matched_tables = [
            table_name for table_name in existing_tables
            if re.search(rf'(?<![\w]){re.escape(table_name)}(?![\w])', text, re.IGNORECASE)
        ]
    
        matched_tables = sorted(set(matched_tables), key=str.lower)
    
        if not matched_tables:
            return "error#1: No target table found"
    
        if len(matched_tables) > 1:
            return f"error#2: Multiple target table found ({', '.join(matched_tables)})"
    
        return matched_tables[0]

    def get_action_from_comment(self, comment: str):
        """
        Purpose:
            Extract intended database actions from a natural language comment by identifying
            keywords, handling negations, and resolving clause-level intent.
        
        Input:
            comment (str):
                A natural language string that may contain instructions related to database actions.
        
        Output:
            list of str:
                Returns a sorted list of detected actions. Possible values include:
                    ["insert", "select", "update", "delete", "deactivate"]
                Returns an empty list if no valid actions are detected.
        
        Guide/Warning:
            - The function normalizes text to lowercase and expands common negation contractions
              (e.g., "don't" → "do not") before processing.
            - Uses keyword mapping; synonyms like "add" → insert, "remove" → delete, etc.
            - Negation is context-sensitive within a limited token window (last 3 words);
              complex sentence structures may lead to incorrect interpretations.
            - Supports "ONLY" logic (e.g., "update only") which overrides other detected actions
              within the same clause.
            - Splits input into clauses using punctuation and conjunctions (and, but, also, then);
              meaning across clauses is not deeply contextualized.
            - Regex/token-based approach may produce false positives or miss implicit intent.
            - Output is purely heuristic and should not be treated as guaranteed intent without validation.
        """
        text = comment.lower()
    
        # =========================
        # NORMALIZE CONTRACTIONS
        # =========================
        contractions = {
            "don't": "do not",
            "can't": "can not",
            "won't": "will not"
        }
    
        for k, v in contractions.items():
            text = text.replace(k, v)
    
        text = re.sub(r"n't", " not", text)
    
        # =========================
        # ACTION MAPPING
        # =========================
        action_map = {
            "insert": ["insert", "add", "create", "new"],
            "select": ["select", "read", "view", "get", "fetch","extract"],
            "update": ["update", "modify", "change", "edit"],
            "delete": ["delete", "remove", "drop"],
            "deactivate": ["deactivate", "disable"]  # 👈 now separate
        }
    
        keyword_to_action = {
            word: action
            for action, words in action_map.items()
            for word in words
        }
    
        negation_words = ["no", "not", "do not", "without", "exclude","prohibit"]
    
        # =========================
        # SPLIT INTO CLAUSES
        # =========================
        clauses = re.split(r'[.;]|(?:\band\b|\bbut\b|\balso\b|\bthen\b)', text)
    
        final_actions = set()
    
        for clause in clauses:
            clause = clause.strip()
            if not clause:
                continue
    
            detected = set()
            negated = set()
    
            # -------------------------
            # ONLY DETECTION (per clause)
            # -------------------------
            only_match = re.search(
                r'((?:\b(?:update|insert|delete|select|deactivate)\b[\s,]*(?:and)?[\s,]*)+)\bonly\b',
                clause
            )
    
            only_mode = None
            if only_match:
                phrase = only_match.group(1)
                only_mode = set(re.findall(r'\b(update|insert|delete|select|deactivate)\b', phrase))
    
            # -------------------------
            # TOKEN-BASED DETECTION
            # -------------------------
            tokens = re.findall(r'\b\w+\b', clause)
    
            for i, token in enumerate(tokens):
                if token in keyword_to_action:
                    action = keyword_to_action[token]
    
                    window = tokens[max(0, i-3):i]
                    window_text = " ".join(window)
    
                    if any(neg in window_text for neg in negation_words):
                        negated.add(action)
                    else:
                        detected.add(action)
    
            if only_mode:
                detected = only_mode
    
            detected = detected - negated
    
            final_actions.update(detected)
    
        return sorted(list(final_actions))

    def get_action_from_comment_simple(self, comment: str):
        """
        Returns the right-most detected action in the comment.

        Examples:
            "Please edit products"
                -> "update"

            "Delete and insert products"
                -> "insert"

            "View then modify customers"
                -> "update"

            "Hello world"
                -> None
        """

        import re

        action_map = {
            "insert": ["insert", "add", "create", "new","register"],
            "select": ["select", "read", "view", "get", "fetch", "extract"],
            "update": ["update", "modify", "change", "edit"],
            "delete": ["delete", "remove", "drop"],
            "deactivate": ["deactivate", "disable"]
        }

        keyword_to_action = {
            word: action
            for action, words in action_map.items()
            for word in words
        }

        tokens = re.findall(r"\b\w+\b", comment.lower())

        last_action = None

        for token in tokens:
            if token in keyword_to_action:
                last_action = keyword_to_action[token]

        return [last_action]

    def get_db_from_comment(self, text: str):
        """
        Purpose:
            Extract exactly one supported database name from free-form text.

        Output:
            - valid database name
            - error#1: No target database found
            - error#2: Multiple target databases found (<databases>)
        """

        if not text or not str(text).strip():
            return "error#1: No target database found"

        # =========================
        # HARDCODED DATABASES
        # =========================
        existing_databases = [
            "NorthWind",
            "Healthcare",
            "agentic"
        ]

        matched_databases = [
            database_name
            for database_name in existing_databases
            if re.search(
                rf'(?<![\w]){re.escape(database_name)}(?![\w])',
                text,
                re.IGNORECASE
            )
        ]

        matched_databases = sorted(
            set(matched_databases),
            key=str.lower
        )

        if not matched_databases:
            return "error#1: No target database found"

        if len(matched_databases) > 1:
            return (
                "error#2: Multiple target databases found "
                f"({', '.join(matched_databases)})"
            )

        return matched_databases[0]        

    def get_info_from_comment(self, text: str):
        """
        Purpose:
            Extract the action, target database, and target table from a
            free-form comment using existing heuristic helper functions.

        Input:
            text (str):
                Natural language text.

        Output:
            dict:
                {
                    "action": str | None,
                    "target_db": str | None,
                    "target_table": str | None
                }

            Missing fields are returned as None.
        """

        if not text or not str(text).strip():
            return {
                "action": None,
                "target_db": None,
                "target_table": None
            }

        action_result = self.get_action_from_comment_simple(text)
        db_result = self.get_db_from_comment(text)
        table_result = None
        #table_result = self.get_table_from_comment(text)

        # -------------------------
        # ACTION
        # -------------------------
        action = None

        if action_result and len(action_result) == 1:
            action = action_result[0]

        # -------------------------
        # DATABASE
        # -------------------------
        target_db = None

        if (
            db_result
            and not str(db_result).startswith("error#1")
            and not str(db_result).startswith("error#2")
        ):
            target_db = db_result

        # -------------------------
        # TABLE
        # -------------------------
        target_table = None #error#1: No target table found
        if "error" in str(db_result).lower():
            table_result = "error#1: No target table found due to unidentified database"
        else:
            table_result = self.get_table_from_comment(text,db_key=db_result)

        if (
            table_result
            and not str(table_result).startswith("error#1")
            and not str(table_result).startswith("error#2")
        ):
            target_table = table_result

        return {
            "action": action,
            "target_db": target_db,
            "target_table": target_table
        }        


    def get_required_from_comment(self, text: str):
        """
        Purpose:
            Use an LLM to extract the required database action, target database,
            and target table from a free-form comment.

        Input:
            text (str):
                Free-form natural language text.

        Output:
            dict:
                {"action": str, "target_db": str, "target_table": str}
                if all required fields are present.

            Or:
                "error: Following required data is missing {...}"
                if one or more required fields are missing.
        """

        import json
        import os
        import re
        import sqlite3

        if not text or not str(text).strip():
            return 'error: Following required data is missing {"action","target_db","target_table"}'

        # =========================
        # ALLOWED ACTIONS
        # =========================
        allowed_actions = [
            "insert",
            "select",
            "update",
            "delete",
            "deactivate"
        ]

        # =========================
        # DATABASE FILES
        # =========================
        base_dir = os.path.dirname(DB_PATH)

        database_files = {
            "agentic.db": os.path.join(base_dir, "agentic.db"),
            "Northwind.sqlite3": os.path.join(base_dir, "Northwind.sqlite3"),
            "Healthcare.db": os.path.join(base_dir, "Healthcare.db"),
        }

        def normalize_text(s: str) -> str:
            return re.sub(r"\s+", " ", str(s).strip().lower())

        def resolve_database_name(raw_db: str):
            """
            Normalize any mention of a database name to one of:
            agentic.db, Northwind.sqlite3, Healthcare.db
            """
            if not raw_db:
                return None

            raw_norm = normalize_text(raw_db)

            alias_map = {
                "agentic.db": ["agentic", "agentic.db", "agentic database"],
                "Northwind.sqlite3": [
                    "northwind",
                    "northwind.sqlite3",
                    "northwind db",
                    "northwind database"                    
                ],
                "Healthcare.db": [
                    "healthcare",
                    "healthcare.db",
                    "healthcare db",
                    "healthcare database"
                ],
            }

            for canonical_name, aliases in alias_map.items():
                for alias in aliases:
                    if re.search(
                        rf'(?<![\w]){re.escape(alias.lower())}(?![\w])',
                        raw_norm,
                        re.IGNORECASE
                    ):
                        return canonical_name

            return None

        def get_tables_for_db(db_name: str):
            db_file = database_files.get(db_name)
            if not db_file or not os.path.exists(db_file):
                return []

            with sqlite3.connect(db_file) as conn:
                cur = conn.cursor()
                cur.execute("""
                    SELECT name
                    FROM sqlite_master
                    WHERE type = 'table'
                    AND name NOT LIKE 'sqlite_%'
                """)
                return [row[0] for row in cur.fetchall()]

        def extract_first_json_object(raw_text: str):
            """
            Return the first balanced {...} JSON object found in the text.
            Returns None if no balanced object exists.
            """
            if not raw_text:
                return None

            start = raw_text.find("{")
            if start == -1:
                return None

            depth = 0
            in_string = False
            escape = False

            for i in range(start, len(raw_text)):
                ch = raw_text[i]

                if in_string:
                    if escape:
                        escape = False
                    elif ch == "\\":
                        escape = True
                    elif ch == '"':
                        in_string = False
                else:
                    if ch == '"':
                        in_string = True
                    elif ch == "{":
                        depth += 1
                    elif ch == "}":
                        depth -= 1
                        if depth == 0:
                            return raw_text[start:i + 1]

            return None

        prompt = f"""
    You are an information extractor.

    Extract exactly these required fields from the text:
    - action
    - target_db
    - target_table

    Rules:
    - action must be one of:
    {allowed_actions}

    - Map semantic equivalents into the canonical actions:
    - edit, modify, change -> update
    - fetch, retrieve, read, extract -> select
    - remove, erase -> delete
    - disable -> deactivate
    - add, create -> insert

    - target_db must be one of:
    - agentic.db
    - Northwind.sqlite3
    - Healthcare.db

    - target_table must be a table name mentioned in the text.

    - If a required field is not present or cannot be inferred confidently,
    set it to null.

    - Return ONLY valid JSON.
    - Do not explain anything.
    - Do not wrap in markdown.

    Text:
    {text}
    """

        response = self.client.responses.create(
            model="gpt-5-mini",
            input=prompt,
            max_output_tokens=256
        )

        raw_output = (response.output_text or "").strip()

        json_text = extract_first_json_object(raw_output)

        if not json_text:
            return 'error: Following required data is missing {"action","target_db","target_table"}'

        data = json.loads(json_text)

        action = data.get("action")
        target_db = data.get("target_db")
        target_table = data.get("target_table")

        missing = []

        if not action:
            missing.append("action")

        if not target_db:
            missing.append("target_db")

        if not target_table:
            missing.append("target_table")

        if missing:
            missing_text = "{" + ",".join(f"\"{m}\"" for m in missing) + "}"
            return f"error: Following required data is missing {missing_text}"

        action = str(action).strip().lower()
        if action not in allowed_actions:
            return 'error: Following required data is missing {"action"}'

        target_db_norm = resolve_database_name(target_db)
        if not target_db_norm:
            return 'error: Following required data is missing {"target_db"}'

        available_tables = get_tables_for_db(target_db_norm)
        table_lookup = {tbl.lower(): tbl for tbl in available_tables}

        target_table_norm = table_lookup.get(str(target_table).strip().lower())
        if not target_table_norm:
            return 'error: Following required data is missing {"target_table"}'

        return {
            "action": action,
            "target_db": target_db_norm,
            "target_table": target_table_norm
        }

    def get_difference_days(
            self,
            ticket_id: int,
            event_id_from: int,
            event_id_to: int
        ):
            """
            Purpose:
                Compute the difference in days between two ticket events based on their latest
                recorded timestamps, using DATE-only comparison (ignoring time).
            
            Input:
                ticket_id (int):
                    The unique identifier of the ticket.
                event_id_from (int):
                    The event ID representing the starting point.
                event_id_to (int):
                    The event ID representing the ending point.
            
            Output:
                dict:
                    Returns a structured result:
                        {
                            "status": "SUCCESS" or "FAILED",
                            "ticket_id": int,              # present only if SUCCESS
                            "difference_days": int,        # integer day difference (to_date - from_date)
                            "from_date": str,              # YYYY-MM-DD
                            "to_date": str,                # YYYY-MM-DD
                            "reason": str                 # present only if FAILED
                        }
            
            Guide/Warning:
                - Uses MAX(created_at) per event; assumes the latest timestamp represents the correct event instance.
                - Converts timestamps to DATE only; time components are discarded (no rounding or ceiling).
                - The result may be negative if event_id_to occurs before event_id_from.
                - Returns FAILED if either event timestamp is missing—no partial computation is performed.
                - Assumes created_at is ISO format; invalid formats will raise parsing errors.
                - Database operations are wrapped in a context manager, but no retry logic is implemented.
                - Output format is fixed; callers must handle both SUCCESS and FAILED cases explicitly.
            """       
        
                
            try:
                with self.db.connect() as conn:
                    cursor = conn.cursor()
        
                    # =========================
                    # FROM DATE (MAX created_at)
                    # =========================
                    cursor.execute(
                        """
                        SELECT MAX(created_at)
                        FROM tickets_logs
                        WHERE ticket_id = ? AND event_id = ?
                        """,
                        (ticket_id, event_id_from)
                    )
                    from_row = cursor.fetchone()
                    from_dt = from_row[0] if from_row else None
        
                    # =========================
                    # TO DATE (MAX created_at)
                    # =========================
                    cursor.execute(
                        """
                        SELECT MAX(created_at)
                        FROM tickets_logs
                        WHERE ticket_id = ? AND event_id = ?
                        """,
                        (ticket_id, event_id_to)
                    )
                    to_row = cursor.fetchone()
                    to_dt = to_row[0] if to_row else None
        
                # =========================
                # VALIDATION
                # =========================
                if not from_dt or not to_dt:
                    return {
                        "status": "FAILED",
                        "reason": "Missing required event timestamps."
                    }
        
                # Convert to DATE only
                from_date = datetime.datetime.fromisoformat(from_dt).date()
                to_date = datetime.datetime.fromisoformat(to_dt).date()
        
                # =========================
                # DIFFERENCE IN DAYS
                # =========================
                difference_days = (to_date - from_date).days
        
                return {
                    "status": "SUCCESS",
                    "ticket_id": ticket_id,
                    "difference_days": difference_days,
                    "from_date": str(from_date),
                    "to_date": str(to_date)
                }
        
            except Exception as e:
                return {
                    "status": "FAILED",
                    "reason": str(e)
                }
        
    def get_difference_hours(
        self,
        ticket_id: int,
        event_id_from: int,
        event_id_to: int
    ):
        """
        Purpose:
            Compute the difference in hours between two ticket events based on their latest
            recorded timestamps, including full datetime precision.
    
        Input:
            ticket_id (int):
                The unique identifier of the ticket.
    
            event_id_from (int):
                The event ID representing the starting point.
    
            event_id_to (int):
                The event ID representing the ending point.
    
        Output:
            dict:
                Returns a structured result:
                    {
                        "status": "SUCCESS" or "FAILED",
                        "ticket_id": int,
                        "difference_hours": float,
                        "from_datetime": str,
                        "to_datetime": str,
                        "reason": str
                    }
    
        Guide/Warning:
            - Uses MAX(created_at) per event.
            - Preserves full datetime precision (does not truncate to DATE).
            - The result may be negative if event_id_to occurs before event_id_from.
            - Returns FAILED if either event timestamp is missing.
            - Assumes created_at is ISO format.
            - difference_hours is returned as a float rounded to 2 decimals.
        """
    
        try:
            with self.db.connect() as conn:
                cursor = conn.cursor()
    
                # =========================
                # FROM DATETIME
                # =========================
                cursor.execute(
                    """
                    SELECT MAX(created_at)
                    FROM tickets_logs
                    WHERE ticket_id = ? AND event_id = ?
                    """,
                    (ticket_id, event_id_from)
                )
    
                from_row = cursor.fetchone()
                from_dt = from_row[0] if from_row else None
    
                # =========================
                # TO DATETIME
                # =========================
                cursor.execute(
                    """
                    SELECT MAX(created_at)
                    FROM tickets_logs
                    WHERE ticket_id = ? AND event_id = ?
                    """,
                    (ticket_id, event_id_to)
                )
    
                to_row = cursor.fetchone()
                to_dt = to_row[0] if to_row else None
    
            # =========================
            # VALIDATION
            # =========================
            if not from_dt or not to_dt:
                return {
                    "status": "FAILED",
                    "reason": "Missing required event timestamps."
                }
    
            # Full datetime conversion
            from_datetime = datetime.datetime.fromisoformat(from_dt)
            to_datetime = datetime.datetime.fromisoformat(to_dt)
    
            # =========================
            # DIFFERENCE IN HOURS
            # =========================
            difference_seconds = (
                to_datetime - from_datetime
            ).total_seconds()
    
            difference_hours = round(
                difference_seconds / 3600,
                2
            )
    
            return {
                "status": "SUCCESS",
                "ticket_id": ticket_id,
                "difference_hours": difference_hours,
                "from_datetime": str(from_datetime),
                "to_datetime": str(to_datetime)
            }
    
        except Exception as e:
            return {
                "status": "FAILED",
                "reason": str(e)
            }
    
    def set_ticket_update(self, ticket_id: int, updates: dict):
        """
        Purpose:
            Dynamically update one or more fields of a ticket record in the database using
            a dictionary of column-value pairs.
        
        Input:
            ticket_id (int):
                The unique identifier of the ticket to be updated.
            updates (dict):
                A dictionary containing column-value mappings:
                    {"column_name": value, ...}
        
        Output:
            dict:
                Returns a structured result:
                    {
                        "status": "SUCCESS" or "FAILED",
                        "ticket_id": int,              # present only if SUCCESS
                        "updated_fields": list,        # list of updated column names
                        "rows_affected": int,          # number of rows modified
                        "updated_at": str,             # ISO timestamp
                        "reason": str                  # present only if FAILED
                    }
        
        Guide/Warning:
            - Requires updates to be a non-empty dictionary; otherwise returns FAILED.
            - Column names are directly interpolated into the SQL query—ensure they are validated
              to prevent SQL injection via column keys.
            - Values are parameterized (safe), but column names are not.
            - rows_affected may be 0 if the ticket does not exist or values are unchanged.
            - Assumes all provided columns exist in the tickets table; invalid columns will raise errors.
            - Uses manual change tracking (total_changes); behavior depends on database engine specifics.
            - Commits the transaction immediately; no rollback strategy beyond exception handling.
        """
            
            
        # =========================
        # VALIDATION
        # =========================
        if not updates or not isinstance(updates, dict):
            return {
                "status": "FAILED",
                "reason": "Updates must be a non-empty dictionary."
            }
    
        try:
            with self.db.connect() as conn:
                cursor = conn.cursor()
    
                # =========================
                # BUILD SET CLAUSE
                # =========================
                columns = []
                values = []
    
                for col, val in updates.items():
                    columns.append(f"{col} = ?")
                    values.append(val)
    
                set_clause = ", ".join(columns)
    
                # Add ticket_id to values
                values.append(ticket_id)
    
                query = f"""
                UPDATE tickets
                SET {set_clause}
                WHERE id = ?
                """
    
                # =========================
                # EXECUTE
                # =========================
                before = conn.total_changes
    
                cursor.execute(query, values)
    
                after = conn.total_changes
                rows_affected = after - before
    
                conn.commit()
    
            return {
                "status": "SUCCESS",
                "ticket_id": ticket_id,
                "updated_fields": list(updates.keys()),
                "rows_affected": rows_affected,
                "updated_at": datetime.datetime.now().isoformat()
            }
    
        except Exception as e:
            return {
                "status": "FAILED",
                "reason": str(e)
            }            


    def set_ticket_solve(self, ticket_id: int, sender_id: int):
        """
        Purpose:
            Mark a ticket as solved, log the corresponding event, compute execution and timeline
            metrics, generate a deterministic summary report, and post the report as a comment
            with relevant attachments.
    
        Input:
            ticket_id (int):
                The unique identifier of the ticket to be marked as solved.
    
            sender_id (int):
                The user ID responsible for triggering the solve action.
    
        Output:
            dict:
                Returns the result of send_comment().
        """
    
        # =========================
        # STEP 1: UPDATE TICKET
        # =========================
        self.set_ticket_update(
            ticket_id,
            {
                "status": "Solved",
                "is_success": 1,
                "modified_at": datetime.datetime.now().isoformat(),
                "modified_by": sender_id
            }
        )
        
    
        # =========================
        # STEP 2: LOG EVENT
        # =========================
        sql.set_log_ticket(
            ticket_id=ticket_id,
            event_id=11,
            user_id=sender_id
        )
    
        # =========================
        # STEP 3: FETCH TICKET DATA
        # =========================
        ticket_row = self.db.fetch_one(
            """
            SELECT
                target_table,
                action,
                requesteddata_count,
                preupdate_count,
                affected_count,
                postupdate_count,
                invalidated_count,
                escalated_count
            FROM tickets
            WHERE id = ?
            """,
            (ticket_id,)
        )
    
        if not ticket_row:
            raise Exception(f"Ticket {ticket_id} not found")
    
        ticket = {
            "target_table": ticket_row[0],
            "action": ticket_row[1],
            "requesteddata_count": ticket_row[2],
            "preupdate_count": ticket_row[3],
            "affected_count": ticket_row[4],
            "postupdate_count": ticket_row[5],
            "invalidated_count": ticket_row[6],
            "escalated_count": ticket_row[7]
        }
    
        # =========================
        # STEP 4: FETCH FXN OUTPUT
        # =========================
        fxn_row = self.db.fetch_one(
            """
            SELECT value
            FROM tickets_fxn_output
            WHERE ticket_id = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (ticket_id,)
        )
    
        fxn_output = {}
        if fxn_row and fxn_row[0]:
            try:
                fxn_output = json.loads(fxn_row[0])
            except json.JSONDecodeError:
                import ast
                fxn_output = ast.literal_eval(fxn_row[0])
    
        # =========================
        # STEP 5: COMPUTE METRICS
        # =========================
        res = self.get_difference_days(ticket_id, 1, 11)
    
        float_days = self.get_difference_days(ticket_id, 1, 5)
    
        #lag = self.get_difference_days(ticket_id, 5, 11)
        lag_hours = self.get_difference_hours(ticket_id, 5, 11)    
  
        exec_time = fxn_output.get("execution_time", "N/A")
    
        # =========================
        # STEP 6: BUILD REPORT
        # =========================
        report = f"""
    Ticket Processing Summary Report
    
    The ticket was successfully processed with no issues encountered during execution.
    
    ────────────────────────────────────────
    
    Details
    
    • Target Table: {ticket.get("target_table", "N/A")}
    • Action: {ticket.get("action", "N/A")}
    • Request Data Row Count: {ticket.get("requesteddata_count", "N/A")}
    • Pre-update Row Count: {ticket.get("preupdate_count", "N/A")}
    • Affected Row Count: {ticket.get("affected_count", "N/A")}
    • Post-update Row Count: {ticket.get("postupdate_count", "N/A")}
    
    ────────────────────────────────────────
    
    Performance Metrics
    
    • Execution Time Elapsed: {exec_time} seconds
    • Resolution Days: {res["difference_days"]} days ({res["from_date"]} → {res["to_date"]})
    • Total Floating Days: {float_days["difference_days"]} days ({float_days["from_date"]} → {float_days["to_date"]} approval by admin)
    • Agent Execution Lag (Hours): {lag_hours["difference_hours"]} ({lag_hours["from_datetime"]} → {lag_hours["to_datetime"]})
    • Invalidation Count: {ticket.get("invalidated_count", "N/A")}
    • Escalation Count: {ticket.get("escalated_count", "N/A")}
    
    ────────────────────────────────────────
    
    Artifacts
    
    • Supporting files and SQL execution scripts are attached for reference and audit purposes.
    
    ────────────────────────────────────────
    """
    
        # =========================
        # STEP 7: ATTACHMENTS
        # =========================
        target_table = ticket.get("target_table")
    
        formatted_ticket_id = f"ZD{ticket_id:06d}"

        attachments = [
            f"{target_table}_{formatted_ticket_id}_preupdate.xlsx",
            f"{target_table}_{formatted_ticket_id}_postupdate.xlsx",
            f"{target_table}_{formatted_ticket_id}_postupdate.sql",
            f"{target_table}_{formatted_ticket_id}_commit_ready_script.sql"
        ]

            
        valid_files = [
            f for f in attachments
            if os.path.exists(f)
        ]

        
    
        # =========================
        # STEP 8: SEND COMMENT
        # =========================
        return self.send_comment(
            ticket_id=ticket_id,
            body=report.strip(),
            attachment=valid_files
        )