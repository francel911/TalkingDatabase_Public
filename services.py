#services.py

import warnings
warnings.filterwarnings("ignore")

from database import Database
from Account_Module import AccountModule
from Ticket_Module import TicketModule
from Spreadsheet_Module import SpreadsheetModule
from NLP_Module import NLPModule
from SQL_Module import SQLModule

DB_PATH = r"C:\xampp\htdocs\agentic_ticketing\agentic.db"


account = AccountModule(DB_PATH)
ticket = TicketModule(DB_PATH)
sql = SQLModule(DB_PATH)
nlp = NLPModule()
spreadsheet = SpreadsheetModule(DB_PATH)


class Services:
    def __init__(self, db_path=DB_PATH):
        self.db = Database(db_path)        

        # Core variables
        self.identified_intent = None
        self.todo = None
        self.ticket_number = None        
        self.requested_table_name = None        
        self.score = None
        self.debug = 1
        # self.intent_routed = None
        self.threshold = 0.5

        # Variables for get_recent_comment()
        self.body = None
        self.email = None
        self.full_name = None
        self.sender_id = None
        self.user_type = None        
        self.is_approver = None

        # Variables for get_ticket_details()        
        self.current_event = None
        self.description = None
        self.event_id = None
        self.event_triggered_by = None        
        self.is_approval_asked = None
        self.is_approved = None
        self.is_approved_admin = None
        self.is_manual = None
        self.is_success = None
        self.is_validated = None
        self.status = None
        self.target_table = None
        self.target_db = None
        self.action = None
        self.ticket_created_by = None
        self.title = None
        self.escalated_count = None
        self.invalidated_count = None
        self.requesteddata_count = None
        self.preupdate_count = None
        self.affected_count = None
        self.postupdate_count = None
        
        

        # Variables for get_ticket_creator()        
        # self.creator_full_name = None

        # Variables for is_approval_asked()
        self.intent_is_approval_asked = None

        # Variables for is_approved()
        self.intent_is_approved = None

        # Variables for get_spreadsheet()
        self.filename = None
        self.filepath = None
        self.filecontents = None

        # Variables for set_preupdate_data()
        self.preupdate_sql = None

        # Variables for set_preupdate_data_excel()
        self.preupdate_excel = None
        self.preupdate_excel_file = None
        self.preupdate_excel_count = None

        # Variable for get_schema()
        self.schema = None

        # Variable for get_mismatched_columns()
        self.mismatched_columns = None

        # Variable for get_invalid_datatypes_detailed()
        self.invalid_datatypes = None

        # Variable for get_mismatched_PKFK_values()
        self.missing_PKFK = None

        # Variable for get_invalid_duplicates()
        self.duplicates = None

        # Variable for get_exceeded_char_length()
        self.exd_charlen = None

        # Variable for get_not_exclusive_value()
        self.not_exval = None

        # Variable for set_data_update_sql()
        self.commit_sql = None
        self.commit_sql_output_file = None

        # Variable for commit_data_update()
        self.commit_results = None
        self.commit_results_status = None
        self.commit_results_tables_affected = None
        self.commit_results_rows_affected = None
        self.commit_results_execution_time = None
        self.commit_results_executed_at = None
        self.commit_results_reason = None

        # Variable for set_ticket_solve()
        self.ticket_report = None
        self.ticket_report_status = None

        # Variable for set_postupdate_data()
        self.set_postupdate_data_results = None
        self.set_postupdate_data_results_file_name = None

        # Variable for get_table_from_comment()
        self.table_from_comment = None

        # Variable for get_action_from_comment()
        self.action_from_comment = None

        # Variable for get_db_from_comment()
        self.db_from_comment = None

        # Variable for get_info_from_comment()
        self.info_from_comment = None        

        # Variable for get_fk_constraint()
        self.fk_val = None

        # Variable for get_derived_col_constraint
        self.der_col = None
               

    def service_identify_intent(self, ticket_id):
        """
        Purpose:
            Analyze the latest ticket comment and current ticket state to identify user intent,
            determine the next workflow action, and optionally trigger ticket state updates
            and logging operations.
        
        Input:
            ticket_id (int):
                The unique identifier of the ticket to evaluate.
        
        Output:
            tuple (str, str):
                (
                    identified_intent: str,   # interpreted user intent
                    todo: str                 # recommended or triggered next action
                )
        
        Guide/Warning:
            - This function is highly stateful and mutates multiple instance attributes (self.*).
            - Relies on several external dependencies and helper methods:
                - get_recent_comment()
                - get_ticket_details()
                - is_approval_asked()
                - is_approved()
                - get_table_from_comment()
                - get_action_from_comment()
                - set_ticket_update()
                - set_log_ticket()
            - Performs workflow transitions automatically (approval, rejection, validation, escalation, etc.).
            - Includes side effects:
                - updates ticket fields
                - inserts ticket logs
                - extracts and stores target tables/actions
            - Workflow behavior depends heavily on ticket flags:
                - is_success
                - is_manual
                - is_approved_admin
                - is_validated
                - is_approved
                - is_approval_asked
            - Intent classification is heuristic/LLM-assisted and may produce false positives or ambiguity.
            - Some variables use inconsistent scoping (e.g., identified_intent vs self.identified_intent),
              which may lead to unintended behavior.
            - Assumes get_recent_comment() always returns valid data; missing comments may cause runtime errors.
            - Action extraction for Admin users may store invalid or unexpected values if parsing fails.
            - This function acts as an orchestration/service-layer controller rather than a pure classifier.
        """

    
        # Get variables from get_recent_comment()
        comment=ticket.get_recent_comment(ticket_id)
        self.body = comment['body']
        self.email = comment['email']
        self.full_name = comment['full_name']
        self.sender_id = comment['sender_id']
        self.user_type = comment['user_type']
        self.is_approver = comment['is_approver']

        # Get variables from get_ticket_details()
        ticket_details=sql.get_ticket_details(ticket_id)
        self.current_event = ticket_details['data']['current_event']
        self.description = ticket_details['data']['description']
        self.event_id = ticket_details['data']['event_id']
        self.event_triggered_by = ticket_details['data']['event_triggered_by']
        self.invalidated_count = ticket_details['data']['invalidated_count']
        self.is_approval_asked = ticket_details['data']['is_approval_asked']
        self.is_approved = ticket_details['data']['is_approved']
        self.is_approved_admin = ticket_details['data']['is_approved_admin']
        self.is_manual = ticket_details['data']['is_manual']
        self.is_success = ticket_details['data']['is_success']
        self.is_validated = ticket_details['data']['is_validated']
        self.status = ticket_details['data']['status']
        self.target_table = ticket_details['data']['target_table']
        self.target_db = ticket_details['data']['target_db']
        self.action = ticket_details['data']['action']        
        self.ticket_created_by = ticket_details['data']['ticket_created_by']
        self.title = ticket_details['data']['title']
        
                

        # Get variables from get_ticket_creator()
        # self.creator_full_name = 

        # Get variables from is_approval_asked()
        self.intent_is_approval_asked = nlp.is_approval_asked(self.body)

        # Get variables from is_approved()
        result_is_approved = nlp.is_approved(self.body)
        clause,final,score = result_is_approved
        # self.intent_is_approved = result_is_approved['final_decision'] #Defaults to NEED_CLARIFICATION
        self.intent_is_approved = final
        self.score = score

        if True:    # self.sender_id != 8     
               
    
            # =========================================================
            # IDENTIFY INTENT
            # =========================================================
                  
            if self.is_success == 1:
                if "rollback" in self.body.lower() and self.user_type=="Admin":
                    # rollback
                    self.identified_intent = "Admin wants to rollback"

                    # Get preupdate excel
                    self.filepath = self.db.fetch_one(
                        """
                        SELECT
                            'C:/xampp/htdocs/agentic_ticketing/' ||
                            json_extract(attachment, '$[0]') AS preupdate_file
                        FROM messages m
                        WHERE m.id IN (
                            SELECT MAX(m.id)
                            FROM messages m
                            INNER JOIN users u
                                ON u.id = m.sender_id
                            WHERE attachment IS NOT NULL
                            AND u.user_type = 'Agent'
                            GROUP BY m.ticket_id
                        )
                        AND m.ticket_id = ?
                        """,
                        (ticket_id,)
                    )[0]

                    
                    # Create Dataframe                    
                    self.filecontents = spreadsheet.get_spreadsheet(self.filepath)                    

                    # Create table in the Database
                    self.requested_table_name = sql.set_requested_data(self.filecontents, ticket_id,self.target_db)['table_name']        
                        
                    # Create .sql        
                    self.preupdate_sql = sql.set_preupdate_data(self.target_table,self.requested_table_name,self.target_db)['file_name']
                        
                    # Create excel file
                    #self.preupdate_excel = spreadsheet.set_preupdate_data_excel(self.preupdate_sql,self.target_db)
                    #self.preupdate_excel_file = self.preupdate_excel['excel_file']
                    if self.filepath and self.target_table and self.target_db:
                        self.todo = f"Send a comment that rollback will begin. Then invoke sql_set_rollback({self.filepath,self.target_table,self.target_db}). Afterwards, if rollback is success. Send comment again that the rollback was succesfull"
                    else:
                        self.todo = f"Send a comment that cannot do rollback since some has missing value: preupdate_excel_file={self.filepath}, target_table={self.target_table}, and target_db={self.target_db}"
                    
                elif self.intent_is_approved in ['APPROVED','REJECTED'] or self.intent_is_approval_asked:
                    self.identified_intent = f"User attempts actions on solved ticket. [SCORE:{self.score}]"
                    self.todo = 'No actions needed since ticket is solved. Remind user actions are no longer allowed.'
                    
                elif self.intent_is_approved == 'NEED_CLARIFICATION':
                    self.identified_intent = f'User may be doing small talk. [SCORE:{self.score}]'
                    self.todo = 'Further identify intent. Might relate to approval/rejection missed by classifier. Ask clarification if approval-related; otherwise ignore.'                

                else: # self.intent_is_approval_asked is still None
                    self.identified_intent = 'Intent unidentified.'
                    self.todo = 'Notify user intent detection failed.'
            elif self.is_manual == 1:
                self.identified_intent = 'User attempts actions on manual ticket.'
                self.todo = 'No actions needed since ticket was set to manual.'
            elif self.is_approved_admin == 1:
                self.identified_intent = 'The ticket is currently being processed by an AI Agent for Commit Data.'
                self.todo = 'Remind User to wait before doing any actions'
            elif self.is_validated == 1:
                if self.user_type == 'Admin':
                    if self.intent_is_approved == 'APPROVED':
                        self.identified_intent = f"Admin approves the ticket. [SCORE:{self.score}]"
                        #self.todo = f'Send a comment that the AI Agent will begin processing shortly. Then invoke service_layer_commit_data({ticket_id})'
                                                   
                        self.todo = (
                                f"Send a comment that the AI Agent will begin processing shortly."
                                f"\n\nDEBUG_CLAUSE_ANALYSIS={repr(clause)}"
                                f"\n\FINAL_SCORE={self.score}"
                                f"\n\nThen invoke service_layer_commit_data({ticket_id})"
                            )
                        self.is_approved_admin=1
                        ticket.set_ticket_update(ticket_id,{"is_approved_admin":1})
                        sql.set_log_ticket(ticket_id,5,8)                        
                    elif self.intent_is_approved == 'REJECTED':
                        self.identified_intent = f"Admin rejects/invalidates the ticket. [SCORE:{self.score}]"
                        #self.todo = 'No actions needed.'
                        self.todo = (
                                f"Send a comment that the Admin rejects/invalidates the ticket."
                                f"\n\nDEBUG_CLAUSE_ANALYSIS={repr(clause)}"
                                f"\n\FINAL_SCORE={self.score}"
                                f"\n\nThen invoke service_layer_commit_data({ticket_id})"
                            )
                        self.is_validated=0
                        self.is_approved=0
                        self.is_approval_asked=0
                        self.invalidated_count+=1
                        ticket.set_ticket_update(ticket_id,{"is_validated":0,
                                                                 "is_approved":0,
                                                                 "is_approval_asked":0,
                                                                 "invalidated_count":self.invalidated_count})
                        sql.set_log_ticket(ticket_id,12,8)
                    else: # NEED_CLARIFICATION
                        self.identified_intent = f'User may be doing small talk. [SCORE:{self.score}]'
                        self.todo = 'Further identify intent. Might relate to approval/rejection missed by classifier. Ask clarification if approval-related; otherwise ignore.'         
                else: # self.user_type != 'Admin'
                    self.identified_intent = 'Commentor is not Admin therefore it''s invalid approval/rejection'
                    self.todo = 'Remind user only Admin can Approve/Reject this ticket at this time'            
            elif self.is_approved == 1:
                self.identified_intent = 'The ticket is currently being processed by an AI Agent for Data Validation.'
                self.todo = 'Remind User to wait before doing any actions.'
            elif self.is_approval_asked == 1:
                if self.action!="select":                    
                    if self.is_approver == True:
                        if self.intent_is_approved == 'APPROVED':
                            self.identified_intent = f"The ticket was approved. [SCORE:{self.score}]"
                            #self.todo = (
                                #f"First send a comment that the approval was valid and processing "
                                #f"for data validation will now begin. Then invoke "
                                #f"service_data_ingestion({ticket_id})."
                            #)
                            self.todo = (
                                f"First send a comment that the approval was valid and processing "
                                f"for data validation will now begin."
                                f"\n\nDEBUG_CLAUSE_ANALYSIS={repr(clause)}"
                                f"\n\FINAL_SCORE={self.score}"
                                f"\n\nThen invoke service_data_ingestion({ticket_id})."
                            )
                            self.is_approved=1
                            ticket.set_ticket_update(ticket_id,{"is_approved":1})
                            sql.set_log_ticket(ticket_id,3,8)                        
                        elif self.intent_is_approved == 'REJECTED':
                            self.identified_intent = f"The ticket was rejected/invalidated. [SCORE:{self.score}]"
                            #self.todo = 'Remind User that the rejection was valid and now being route back to Client and Reviewer.'
                            self.todo = (
                                "Send a comment informing the user that the rejection was validated "
                                "and the ticket will now be routed back to the Client and Reviewer."
                                f"\n\nDEBUG_CLAUSE_ANALYSIS={repr(clause)}"
                                f"\n\FINAL_SCORE={self.score}"
                            )
                            self.is_approval_asked=0
                            self.invalidated_count+=1
                            ticket.set_ticket_update(ticket_id,{"is_approval_asked":0,"invalidated_count":self.invalidated_count})
                            sql.set_log_ticket(ticket_id,12,8)
                        elif self.intent_is_approved == 'NEED_CLARIFICATION':
                            self.identified_intent = f'User may be doing small talk. [SCORE:{self.score}]'
                            self.todo = 'Send comment using send_comment() to ask clarification for approval/reject related intention.'
                        else:
                            self.identified_intent = 'Intent unidentified.'
                            self.todo = 'Notify user intent detection failed.'
                    else: #elif self.is_approver != True
                        if self.intent_is_approved in ['APPROVED','REJECTED']:
                            self.identified_intent = f"Non-approver user attempted to APPROVE/REJECT. [SCORE:{self.score}]"
                            #self.todo = 'Notify user that he/she is not valid approver.'
                            self.todo = (
                                f"Notify the user that he/she is not an authorized approver for this ticket."
                                f"\n\nDEBUG_CLAUSE_ANALYSIS={repr(clause)}"
                                f"\n\FINAL_SCORE={self.score}"
                            )
                        elif self.intent_is_approved == 'NEED_CLARIFICATION':
                            self.identified_intent = f'User may be doing small talk. [SCORE:{self.score}]'
                            self.todo = 'Further identify intent. Might relate to approval/rejection missed by classifier. Ask clarification if approval-related; otherwise ignore.'
                        else:
                            self.identified_intent = 'Intent unidentified.'
                            self.todo = 'Notify user intent detection failed.'
                else: #self.action=="select"
                    if self.is_approver == True:
                        if self.intent_is_approved == 'APPROVED':
                            self.identified_intent = f"The ticket was approved. [SCORE:{self.score}]"
                            #self.todo = (
                               # f"First send a comment that the approval was valid and processing "
                               # f"for data validation will now begin. Then invoke "
                               # f"service_data_extraction({ticket_id})."
                            #)
                            self.todo = (
                                f"First send a comment that the approval was validated and processing "
                                f"for data extraction will now begin."
                                f"\n\nDEBUG_CLAUSE_ANALYSIS={repr(clause)}"
                                f"\n\FINAL_SCORE={self.score}"
                                f"\n\nThen invoke service_data_extraction({ticket_id})."
                            )                            
                            self.is_approved=1
                            ticket.set_ticket_update(ticket_id,{"is_approved":1})
                            sql.set_log_ticket(ticket_id,3,8)                        
                        elif self.intent_is_approved == 'REJECTED':
                            self.identified_intent = f"The ticket was rejected/invalidated. [SCORE:{self.score}]"
                            #self.todo = 'Remind User that the rejection was valid and now being route back to Client and Reviewer.'
                            self.todo = (
                                "Send a comment informing the user that the rejection was validated "
                                "and the ticket will now be routed back to the Client and Reviewer."
                                f"\n\nDEBUG_CLAUSE_ANALYSIS={repr(clause)}"
                                f"\n\FINAL_SCORE={self.score}"
                            )
                            self.is_approval_asked=0
                            self.invalidated_count+=1
                            ticket.set_ticket_update(ticket_id,{"is_approval_asked":0,"invalidated_count":self.invalidated_count})
                            sql.set_log_ticket(ticket_id,12,8)
                        elif self.intent_is_approved == 'NEED_CLARIFICATION':
                            self.identified_intent = f'User may be doing small talk. [SCORE:{self.score}]'
                            self.todo = 'Further identify intent. Might relate to approval/rejection missed by classifier. Ask clarification if approval-related; otherwise ignore.'
                        else:
                            self.identified_intent = 'Intent unidentified.'
                            self.todo = 'Notify user intent detection failed.'
                    else: #elif self.is_approver != True
                        if self.intent_is_approved in ['APPROVED','REJECTED']:
                            self.identified_intent = f"Non-approver user attempted to APPROVE/REJECT. [SCORE:{self.score}]"
                            self.todo = 'Notify user that he/she is not valid approver.'
                        elif self.intent_is_approved == 'NEED_CLARIFICATION':
                            self.identified_intent = f'User may be doing small talk. [SCORE:{self.score}]'
                            self.todo = 'Further identify intent. Might relate to approval/rejection missed by classifier. Ask clarification if approval-related; otherwise ignore.'
                        else:
                            self.identified_intent = 'Intent unidentified.'
                            self.todo = 'Notify user intent detection failed.'                    
            else: # elif self.is_approval_asked == 0
                if self.user_type == 'Reviewer':

                    # Unified extraction
                    self.info_from_comment = ticket.get_info_from_comment(self.body)

                    extracted_action = self.info_from_comment.get("action")
                    extracted_target_db = self.info_from_comment.get("target_db")
                    extracted_target_table = self.info_from_comment.get("target_table")

                    if self.intent_is_approval_asked == True and (self.action is None or self.target_db is None or self.target_db is None):
                        self.identified_intent = "Required data is not yet specified while requesting approval"
                        self.todo = "Send comment and request the missing"
                    elif (not self.intent_is_approval_asked) and (None in self.info_from_comment.values()):
                        missing_fields = [
                            key
                            for key, value in self.info_from_comment.items()
                            if value is None
                        ]

                        self.identified_intent = (
                            "Some required data is missing from the "
                            f"comment/instructions: {missing_fields}"
                        )

                        self.todo = (
                            "Send comment and request the missing "
                            f"required data: {', '.join(missing_fields)}"
                        )

                        self.invalidated_count += 1

                        ticket.set_ticket_update(
                            ticket_id,
                            {
                                "invalidated_count": self.invalidated_count
                            }
                        )

                    elif extracted_action and extracted_target_db and extracted_target_table:
                        self.target_table = extracted_target_table
                        self.target_db = extracted_target_db
                        self.action = extracted_action

                        ticket.set_ticket_update(
                            ticket_id,
                            {
                                "target_table": self.target_table,
                                "target_db": self.target_db,
                                "action": self.action
                            }
                        )

                        self.identified_intent = (
                            "Reviewer provided valid target database, "
                            "target table, and action."
                        )

                        self.todo = f"Send comment telling the user that these data were succcessfully provided: target_table={self.target_table}, target_db={self.target_db}, action={self.action}"

                        # Approval requested
                        if self.intent_is_approval_asked is True:

                            self.identified_intent = (
                                "Approval requested from valid Reviewer."
                            )

                            self.todo = (
                                "Remind User that the approval request "
                                "was valid and is now waiting for approver."
                            )

                            self.is_approval_asked = 1

                            ticket.set_ticket_update(
                                ticket_id,
                                {
                                    "is_approval_asked": 1
                                }
                            )

                            sql.set_log_ticket(ticket_id, 2, 8)
                    elif self.action and self.target_db and self.target_table and self.intent_is_approval_asked is True:
                         
                        self.identified_intent = (
                              "Approval requested from valid Reviewer."
                            )

                        self.todo = (
                                "Remind User that the approval request "
                                "was valid and is now waiting for approver."
                            )

                        self.is_approval_asked = 1

                        ticket.set_ticket_update(
                                ticket_id,
                                {
                                    "is_approval_asked": 1
                                }
                            )

                        sql.set_log_ticket(ticket_id, 2, 8)                        

                else:  # Commenter is not Reviewer

                    self.identified_intent = (
                        'User is not reviewer and probably doing small talk.'
                    )

                    self.todo = 'No actions needed.'            
                
        else: # sender_id=8 as AI Agent
            self.identified_intent = 'Recent comment comes from Agent'
            self.todo = 'No actions needed.'
            
        
        return self.identified_intent, self.todo
            



    def service_data_ingestion(self, ticket_id):
        """
        Purpose:
            Ingest ticket attachment data into a temporary database table, generate the
            corresponding preupdate SQL and Excel snapshot, and prepare the ticket for
            the next validation step.
        
        Input:
            ticket_id (int):
                The unique identifier of the ticket whose attachment data will be ingested.
        
        Output:
            tuple (str, str):
                Returns:
                    (
                        report: str,   # ingestion status message
                        todo: str      # next recommended step
                    )
        
        Guide/Warning:
            - Builds the ticket number in ZDxxxxxx format using the provided ticket_id.
            - Retrieves the latest non-null attachment from the messages table for the ticket.
            - Loads the attachment into a spreadsheet structure, then creates a temporary
              requested data table and preupdate SQL/Excel artifacts.
            - Depends on multiple external objects and attributes:
                - self.db
                - spreadsheet
                - sql
                - self.target_table_name
            - Assumes the fetched attachment path is valid and accessible.
            - The query currently uses `email` as a parameter, which appears inconsistent with
              the ticket_id-based lookup and may cause runtime errors if not corrected.
            - Raises exceptions from downstream helpers if file reading, table creation, or
              SQL generation fails.
            - This function performs workflow side effects and is not a pure data function.
        """
        #self.ticket_number = f"ZD{ticket_id:06d}"
        self.filepath = self.db.fetch_one(
            "select concat('C:/xampp/htdocs/agentic_ticketing/',attachment) from messages where id in (select max(id) from messages where attachment is not null group by ticket_id) and ticket_id = ?",
            (ticket_id,)
        )[0]

       
        # Create Dataframe
        #raise Exception(self.filepath)
        self.filecontents = spreadsheet.get_spreadsheet(self.filepath)
        self.requesteddata_count = self.filecontents['row_count']
        # self.filename = self.filecontents['file_name']
            
                    
        # Create table in the Database
        self.requested_table_name = sql.set_requested_data(self.filecontents, ticket_id,self.target_db)['table_name']        
            
        # Create .sql        
        self.preupdate_sql = sql.set_preupdate_data(self.target_table,self.requested_table_name,self.target_db)['file_name']
            
        # Create excel file
        self.preupdate_excel = spreadsheet.set_preupdate_data_excel(self.preupdate_sql,self.target_db)
        self.preupdate_excel_file = self.preupdate_excel['excel_file']
        self.preupdate_excel_count = self.preupdate_excel['rows_exported']
        self.preupdate_count = self.preupdate_excel_count        
        

            

       
        
        
        report = "Data Ingestion was successful"
        todo = f"Please invoke service_data_validation({ticket_id})"
        
        return report, todo

    
    def service_data_validation(self, ticket_id):
        """
        Purpose:
            Perform end-to-end data validation for a ticket by comparing the ingested file
            against the target table schema, then generate a validation report and determine
            whether the workflow may proceed.
    
        Input:
            ticket_id (int):
                The unique identifier of the ticket being validated.
    
        Output:
            tuple (str, str):
                Returns:
                    (
                        report: str,   # human-readable validation summary
                        todo: str      # next recommended workflow action
                    )
    
        Guide/Warning:
            - Relies on previously populated instance attributes such as:
                self.target_table_name, self.filepath, self.preupdate_excel, self.preupdate_sql, self.commit_sql
            - Requires a valid schema fetched from sql.get_schema_table(self.target_table_name).
            - Runs multiple validation checks:
                - mismatched columns
                - invalid datatypes
                - missing PK/FK values
                - duplicate records
                - exceeded character length
                - non-exclusive CHECK constraint values
            - If any validation fails, increments invalidated_count and marks the result as failed.
            - If all validations pass, returns a success report and includes pre-update and commit artifacts.
            - Assumes helper functions return dictionaries with the expected keys; missing keys may raise errors.
            - Uses ticket.set_ticket_update() as a side effect to persist validation failure state.
            - The increment expression {"invalidated_count": "invalidated_count+1"} assumes the update layer
              interprets SQL expressions correctly; otherwise it may store the literal string.
            - This function is stateful and depends on earlier ingestion steps completing successfully.
        """
    
        self.schema = sql.get_schema_table(self.target_table,self.target_db)
    
        # Validation for mismatched columns
        self.mismatched_columns = spreadsheet.get_mismatched_columns(
            self.filepath,
            self.target_table,
            self.schema
        )["mismatched_columns"]
    
        # Validation for invalid data types
        self.invalid_datatypes = spreadsheet.get_invalid_datatypes_detailed(
            self.filepath,
            self.target_table,
            self.schema
        )["invalid_datatypes"]
    
        # Validation for PK/FK not found
        self.missing_PKFK = spreadsheet.get_mismatched_PKFK_values(
            self.filepath,
            self.target_table,
            self.schema,
            self.target_db
        )["mismatched_values"]
    
        # Validation for duplicates
        self.duplicates = spreadsheet.get_invalid_duplicates(
            self.filepath,
            self.target_table,
            self.schema
        )["invalid_duplicates"]
    
        # Validation for exceeded character length
        self.exd_charlen = spreadsheet.get_exceeded_char_length(
            self.filepath,
            self.target_table,
            self.schema
        )["exceeded_char_length"]
    
        # Validation for exclusive value in CHECK constraints
        self.not_exval = spreadsheet.get_not_exclusive_value(
            self.filepath,
            self.target_table,
            self.schema
        )["not_exclusive_value"]

        # Validation for exclusive value in FK constraints (technically applies only to DELETE actions)
        self.fk_val = spreadsheet.get_fk_constraint(
            self.filepath,
            self.target_table,
            self.schema,
            db_key=self.target_db,
            action=self.action
        )["fk_constraint"]

        self.der_col = spreadsheet.get_derived_col_constraint(
            self.filepath,
            self.target_table,
            self.schema
        )['derived_col_constraint']
    
        validations = {
            "Mismatch Columns": self.mismatched_columns,
            "Invalid Data Types": self.invalid_datatypes,
            "Missing PK/FK Values": self.missing_PKFK,
            "Duplicate Records": self.duplicates,
            "Exceeded Character Length": self.exd_charlen,
            "Non-Exclusive CHECK Constraint Values": self.not_exval,
            "FK Constraint": self.fk_val,
            "Derived Column Constraint": self.der_col
        }
    
        def has_issues(result):
            if isinstance(result, dict):
                return any(bool(v) for v in result.values())
            return bool(result)
    
        failed = False
        report = "Data Validation Results:\n\n"
    
        for name, result in validations.items():
            if has_issues(result):
                failed = True
                report += f"{name} - Detected\n"
            else:
                report += f"{name} - None detected\n"
    
        # Increment invalidated_count ticket table if validation failed
        if failed:
            self.invalidated_count=self.invalidated_count+1
            ticket.set_ticket_update(
                ticket_id,
                {"invalidated_count": self.invalidated_count,"is_approved_admin":0,"is_validated":0,"is_approved":0,"is_approval_asked":0}
            )
    
            report += "\nVerdict - Data validation failed."
            #todo = "Send comment using send_comment() that the data validation has failed."
            todo = (
                "Send comment using send_comment() that the data validation has failed. "
                "Include all non-empty USER_VISIBLE_ERRORS in a 'Validation Details' section. "
                "Then provide a user-friendly 'Summary' section explaining what the errors mean and how to correct them."
                f"\n\nUSER_VISIBLE_ERRORS:"
                f"\nMismatch Columns = {repr(self.mismatched_columns)}"
                f"\nInvalid Datatypes = {repr(self.invalid_datatypes)}"
                f"\nMissing PK/FK = {repr(self.missing_PKFK)}"
                f"\nDuplicates = {repr(self.duplicates)}"
                f"\nExceeded Char Length = {repr(self.exd_charlen)}"
                f"\nNot Exclusive Values = {repr(self.not_exval)}"
                f"\nFK Constraint = {repr(self.fk_val)}"
                f"\nDrived Column Constraint = {repr(self.der_col)}"
            )
    
        else:
            self.is_validated=1
            ticket.set_ticket_update(
                ticket_id,
                {"is_validated": 1}
            )
            
            # Create Commit Data .sql Script
            self.commit_sql_output_file = sql.set_data_update_sql(self.preupdate_sql,self.action,self.target_db)['output_file']
            
            report += (
                "\nVerdict - Data validation passed. Please proceed.\n\n"
                "Please review the attached Pre-Update artifacts and Commit script.\n"
                "If everything looks correct, please reply with \"Approved\" otherwise \"Rejected\" "
                "to authorize (or reject) the data commit.\n\n"
            )
    
            report += f"Pre-Update Excel: {self.preupdate_excel_file}\n"
            report += f"Pre-Update SQL: {self.preupdate_sql}\n"
            report += f"Commit SQL: {self.commit_sql_output_file}"
            todo = (
                        f"Send comment using "
                        f"ticket_send_comment("
                        f"{ticket_id}, "
                        f"'Data validation passed. Please review the attached Pre-Update artifacts and Commit script. "
                        f"If everything looks correct, please reply with APPROVED otherwise REJECTED "
                        f"to authorize or reject the data commit.', "
                        f"["
                        f"'{self.preupdate_excel_file}', "
                        f"'{self.preupdate_sql}', "
                        f"'{self.commit_sql_output_file}'"
                        f"]"
                        f")"
                    )
    
        return report, todo


    def service_commit_data(self, ticket_id):
        """
        Purpose:
            Execute the commit step for a ticket by applying the generated commit SQL,
            capturing execution results, and updating ticket status when the commit fails.
        
        Input:
            ticket_id (int):
                The unique identifier of the ticket being committed.
        
        Output:
            tuple (str, str):
                Returns:
                    (
                        report: str,   # commit status summary
                        todo: str      # next recommended workflow action
                    )
        
        Guide/Warning:
            - Relies on self.commit_sql being already populated before this function runs.
            - Calls sql.commit_data_update(ticket_id, self.commit_sql) and stores its result in self.commit_results.
            - Uses commit results to determine whether the workflow may continue to report generation.
            - On failure, updates the ticket to manual mode and resets approval/validation flags.
            - Increments invalidated_count on failure as part of the ticket state update.
            - Assumes ticket.set_ticket_update() correctly interprets SQL-style increment expressions
              such as "invalidated_count+1"; otherwise the literal string may be stored.
            - Expects commit_data_update() to return keys such as status, tables_affected,
              rows_affected, execution_time, executed_at, and reason.
            - This function is stateful and depends on external sql and ticket helpers.
            - The current variable usage references commit_results instead of self.commit_results
              in several places, which must be consistent at runtime.
        """

        if self.is_approved_admin == 1:        
            self.commit_results = sql.commit_data_update(ticket_id,self.commit_sql_output_file,self.target_db)
            self.commit_results_status = self.commit_results['status']
            
            
            if self.commit_results_status == 'SUCCESS':                
                self.commit_results_tables_affected = self.commit_results['tables_affected']
                self.commit_results_rows_affected = self.commit_results['rows_affected']
                self.postupdate_count = self.commit_results_rows_affected
                self.commit_results_execution_time = self.commit_results['execution_time']
                self.commit_results_executed_at = self.commit_results['executed_at']
                sql.set_log_output(7,'commit_data_update',self.commit_results)
                self.set_postupdate_data_results = sql.set_postupdate_data(self.target_table,self.requested_table_name,self.target_db)
                self.set_postupdate_data_results_file_name = self.set_postupdate_data_results['file_name']
                spreadsheet.set_postupdate_data_excel(self.set_postupdate_data_results_file_name,self.target_db)
                ticket.set_ticket_update(
                    ticket_id,
                    {
                        "requesteddata_count":self.requesteddata_count,
                        "preupdate_count":self.preupdate_count,
                        "affected_count": self.commit_results_rows_affected,
                        "postupdate_count":self.postupdate_count
                    }
                )

                
                report = "Commit Data was successful"
                todo = f"Please proceed to service_reports_summary({ticket_id})"
            else:            
                self.commit_results_reason = self.commit_results['reason']
                self.is_manual=1
                self.is_approved_admin=0
                self.is_validated=0
                self.is_approved=0
                self.is_approval_asked=0
                self.invalidated_count=self.invalidated_count+1
                ticket.set_ticket_update(
                    ticket_id,
                    {"invalidated_count": self.invalidated_count,
                     "is_manual":1,
                     "is_approved_admin":0,
                     "is_validated":0,
                     "is_approved":0,                 
                     "is_approval_asked":0}
                )
                report = f"Commit data was failed with following reasons: {self.commit_results_reason}"
                todo = "Send comment that the commit data has failed and now in manual mode."

                #sql.set_rollback(self.preupdate_excel_file,self.target_table,self.target_db)
        else:
            report = f"Ticket is not yet approved by Admin"
            todo = "Tell User an approval from Admin is required"             
        
        return report,todo

    def service_reports_summary(self, ticket_id):
        """
        Purpose:
            Finalize the ticket workflow by marking the ticket as solved, generating the
            final report summary, and sending the resolution comment with attachments.
        
        Input:
            ticket_id (int):
                The unique identifier of the ticket to finalize.
        
        Output:
            tuple (str, str):
                Returns:
                    (
                        report: str,   # workflow completion summary
                        todo: str      # next recommended action
                    )
        
        Guide/Warning:
            - Calls ticket.set_ticket_solve(ticket_id, 8) to finalize the ticket and generate/send reports.
            - Uses a hardcoded sender/user ID (8); should be dynamic in production systems.
            - Expects set_ticket_solve() to return a dictionary containing at least a "status" key.
            - Stores the returned result in self.ticket_report and extracts self.ticket_report_status.
            - This function assumes all previous workflow stages completed successfully.
            - Does not explicitly handle failures from set_ticket_solve(); exceptions may propagate.
            - The returned todo indicates no further action unless an error occurs.
            - This function is stateful and modifies instance attributes.
        """
        self.ticket_report = ticket.set_ticket_solve(ticket_id,8)
        self.ticket_report_status = self.ticket_report['status']
        report = "Ticket was solved successfully and sent a comment with detailed report summary."
        todo = "If there's an error, send a comment. Otherwise don't do any action"
        

        
        return report,todo
    
    def service_data_extraction(self, ticket_id):  # services.py
        # Step #1: Use get_recent_comment() and iterate through recent comments until Reviewer is found with its select query instructions
        # Step #2: Generate .sql select script. Name it as <target table>_<ZDxxxxxx>_select.sql
        # Step #3: Generate .xlsx excel spreadsheet according to the previously created sql script (use the sql script and create excel)
        # Step #4: Send comment
        # Step #5. Solve the ticket

        recent_index = 0
        select_instructions = ""
        max_comments = 100  # safety limit
        self.target_table = "tickets"  # test

        reviewer_count = 0

        while recent_index < max_comments:

            recent_comment = ticket.get_recent_comment(
                ticket_id,
                recent_index=recent_index
            )

            # No more comments
            if recent_comment is None:
                break

            # Reviewer found
            if str(recent_comment.get("user_type", "")).strip().lower() == "reviewer":

                reviewer_count += 1

                # Use SECOND reviewer comment only
                if reviewer_count == 2:
                    select_instructions = recent_comment.get("body", "").strip()
                    break

            recent_index += 1

        if not select_instructions:
            return None

        ticket_code = f"ZD{ticket_id:06d}"

        # Step #2: Generate .sql select script
        
        # get_select_data() must accept ticket_code or ticket_id if it creates the filename internally
        select_result = sql.get_select_data(
            self.target_table,
            select_instructions,
            ticket_id,
            self.target_db
        )

        # Step #3: Generate .xlsx excel spreadsheet according to the previously created sql script. Filename format: same filename with sql script but .xlsx instead of .sql
        select_result_excel = spreadsheet.set_data_select_excel(select_result['file_name'],self.target_db) # select_result_excel[excel_file]

        # Step #4. Solve the ticket
        ticket.set_ticket_update(ticket_id,{"is_success":1,"status":"Solved"})
        sql.set_log_ticket(ticket_id,11,8) 

        # Step #5: Send comment
        report = (
            "Data extraction completed successfully. "
            "The SQL script and Excel spreadsheet have been generated."
        )
        todo = (
            f"Send comment using "
            f"ticket_send_comment("
            f"{ticket_id}, "
            f"'Data extraction completed successfully. "
            f"The SQL script and Excel spreadsheet have been generated. "
            f"Please review the attached files carefully. "
            f"If everything looks correct, no further action is required. "
            f"Otherwise, please update this ticket status to Pending "
            f"and state your concern clearly in the comment section.', "
            f"["
            f"'{select_result_excel['excel_file']}', "
            f"'{select_result['file_name']}'"
            f"]"
            f")"
        )



        return report,todo
    

    