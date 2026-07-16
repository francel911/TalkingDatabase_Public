# server.py

from mcp.server.fastmcp import FastMCP

#from Account_Module import AccountModule
from Ticket_Module import TicketModule
#from Spreadsheet_Module import SpreadsheetModule
from NLP_Module import NLPModule
from SQL_Module import SQLModule
from services import Services

mcp = FastMCP("MainServer")

DB_PATH = r"C:\xampp\htdocs\agentic_ticketing\agentic.db"

#account = AccountModule(DB_PATH)
ticket = TicketModule(DB_PATH)
sql = SQLModule(DB_PATH)
nlp = NLPModule()
#spreadsheet = SpreadsheetModule(DB_PATH)
services = Services(DB_PATH)

# =========================================================
# LOW-LEVEL FUNCTIONS
# =========================================================
@mcp.tool()
def ticket_send_comment(ticket_id: int, body: str, attachment=None):
    """
    Purpose:
        Send ticket comment.
    
    Input:
        ticket_id (int):
            Ticket ID.
    
        body (str):
            Comment text.
    
        attachment (str | list | None):
            File path(s).
    
    Output:
        dict:
            Send result data.
    """
    return ticket.send_comment(ticket_id, body, attachment)

@mcp.tool()
def ticket_get_recent_comment(ticket_id: int):
    """
    Purpose:
        Retrieve the most recent comment of a ticket.
    Inputs:
        ticket_id (int)
    Input Source:
        - User input
    Returns:
        dict or None:
            {
                "body": str,
                "sender_id": int,
                "email": str,
                "full_name": str,
                "user_type": str
            }
        Get latest comment.
    
    Input:
        ticket_id (int):
            Ticket ID.
    
    Output:
        dict | None:
            Comment data if found, else None.
    """
    return ticket.get_recent_comment(ticket_id)

@mcp.tool()
def sql_set_rollback(
    preupdate_excel: str,
    target_table: str,
    db_key: str
):
    """
    Purpose:
        Restore a database table to its previous state using a
        pre-update Excel snapshot generated before data modification.

    Input:
        preupdate_excel (str):
            Path to the Excel file containing the original values
            captured before the update operation.

        target_table (str):
            Name of the database table to restore.

        db_key (str):
            Database identifier used to select the target database
            connection (e.g., northwind, healthcare).

    Output:
        dict:
            {
                "function": "set_rollback",
                "status": "SUCCESS",
                "target_table": str,
                "source_excel": str,
                "primary_key": str,
                "rows_affected": int
            }

    Guide/Warning:
        - Assumes the first column in the Excel file is the primary key.
        - Only columns that exist in both the Excel file and target table
          will be restored.
        - The primary key column itself is not modified.
        - Rows are matched using the primary key values found in the Excel file.
        - Records not present in the Excel snapshot are not affected.
        - If the target table contains modified_by and modified_at columns,
          they will be automatically updated during rollback.
        - The rollback operation updates existing records only; it does not
          insert missing rows or delete extra rows.
        - Requires SQLite version 3.33+ because the implementation uses
          UPDATE ... FROM syntax.
        - Use with caution, as valid production data may be overwritten by
          older snapshot values.
    """
    return sql.set_rollback(
        preupdate_excel,
        target_table,
        db_key
    )




# =========================================================
# SERVICES
# =========================================================
@mcp.tool()
def service_identify_intent(ticket_id: int):
    """
    Purpose:
        Identify the intent of the latest ticket comment and determine the next workflow action.

    Input:
        ticket_id (int):
            Ticket ID.

    Output:
        tuple:
            (
                identified_intent,
                todo
            )
    """
    return services.service_identify_intent(ticket_id)

@mcp.tool()
def service_data_ingestion(ticket_id: int):
    """
    Purpose:
        Ingest spreadsheet attachment data into the database and generate pre-update artifacts.

    Input:
        ticket_id (int):
            Ticket ID.

    Output:
        tuple:
            (
                report,
                todo
            )
    """
    return services.service_data_ingestion(ticket_id)

@mcp.tool()
def service_data_validation(ticket_id: int):
    """
    Purpose:
        Validate ingested spreadsheet data against the target database schema.

    Input:
        ticket_id (int):
            Ticket ID.

    Output:
        tuple:
            (
                report,
                todo
            )
    """
    return services.service_data_validation(ticket_id)

@mcp.tool()
def service_commit_data(ticket_id: int):
    """
    Purpose:
        Commit validated data updates into the database.

    Input:
        ticket_id (int):
            Ticket ID.

    Output:
        tuple:
            (
                report,
                todo
            )
    """
    return services.service_commit_data(ticket_id)

@mcp.tool()
def service_reports_summary(ticket_id: int):
    """
    Purpose:
        Generate and send the final workflow summary report.

    Input:
        ticket_id (int):
            Ticket ID.

    Output:
        tuple:
            (
                report,
                todo
            )
    """
    return services.service_reports_summary(ticket_id)

@mcp.tool()
def service_data_extraction(ticket_id: int):
    """
    Purpose:
        Extract ticket-related data into SQL and Excel outputs,
        automatically solve the ticket, and prepare the follow-up comment instruction.

    Input:
        ticket_id (int):
            Ticket ID.

    Output:
        tuple:
            (
                report,
                todo
            )
    """
    return services.service_data_extraction(ticket_id)



# =========================================================

if __name__ == "__main__":
    import sys
    try:
        print("🚀 MCP Server starting...", file=sys.stderr)
        mcp.run()
    except Exception as e:
        print("❌ SERVER CRASHED:", e, file=sys.stderr)
        import traceback
        traceback.print_exc(file=sys.stderr)