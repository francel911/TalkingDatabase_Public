# Account_Module.py

import warnings
warnings.filterwarnings("ignore")

from database import Database
import sqlite3
import re


class AccountModule:
    def __init__(self, db_path):
        self.db = Database(db_path)

    def is_user_exists(self, id):
        """
        Purpose:
            Check whether a user exists in the database using their user ID.
        
        Input:
            id (int | str):
                The user ID to be checked against the users table.
        
        Output:
            bool:
                Returns True if the user exists, otherwise False.
        
        Guide/Warning:
            - This function performs a minimal existence check (SELECT 1), making it efficient.
            - Assumes the `id` column is unique in the database.
            - Returns only existence status and does not retrieve user details.
        """
        row = self.db.fetch_one(
            "SELECT 1 FROM users WHERE id = ?",
            (id,)
        )
        return row is not None        

    def get_user_details(self, id):
        """
        Purpose:
            Retrieve detailed user information, including reporting hierarchy and audit fields,
            based on the provided user ID.
        
        Input:
            id (int | str):
                The user ID used to locate the user record.
        
        Output:
            dict or None:
                Returns a dictionary containing user details if found:
                    {
                        "id": int,
                        "full_name": str,
                        "user_type": str,
                        "reports_to": str or None,
                        "reports_to_id": int | str | None,
                        "created_at": datetime/str,
                        "created_by": str,
                        "deactivated_at": datetime/str or None,
                        "deactivated_by": str or None
                    }
        
                Returns None if no matching user is found.
        
        Guide/Warning:
            - The function uses a LEFT JOIN to resolve supervisor information; if no supervisor exists,
              both `reports_to` and `reports_to_id` will be None.
            - Assumes database column order remains unchanged—modifying the SELECT clause without
              updating index mapping will break the output.
            - No error handling is implemented; database failures will propagate upward.
            - Sensitive audit fields (`created_by`, `deactivated_by`) are exposed—ensure proper access control.
        """
        
        row = self.db.fetch_one(
            r"""
                SELECT 
                    employee.id,
                    employee.full_name,
                    employee.user_type,
                    
                    supervisor.full_name AS reports_to,
                    supervisor.id AS reports_to_id,
                    
                    employee.created_at,
                    employee.created_by,
                    employee.deactivated_at,
                    employee.deactivated_by
                
                FROM users AS employee
                
                LEFT JOIN users AS supervisor
                    ON supervisor.id = employee.reports_to
                
                WHERE employee.id = ?
            """,
            (id,)
        )        
        if row:
            return {
                "id": row[0],
                "full_name": row[1],
                "user_type": row[2],
                "reports_to": row[3],
                "reports_to_id": row[4],
                "created_at": row[5],
                "created_by": row[6],
                "deactivated_at": row[7],
                "deactivated_by": row[8]                
            }
        
        return None
    
    def get_fullname(self, id):
        """
        Purpose:
            Retrieve the full name of a user based on their user ID.
        
        Input:
            id (int | str):
                The user ID used to locate the user.
        
        Output:
            str or None:
                Returns the full name of the user if found, otherwise None.
        
        Guide/Warning:
            - Assumes the `id` column is unique in the database.
            - Directly accesses row[0]; ensure the query structure is not modified.
            - Returns None if the user does not exist—handle this case to avoid downstream errors.
        """
        row = self.db.fetch_one(
            "SELECT full_name FROM users WHERE id = ?",
            (id,)
        )
        return row[0] if row else None
    


    def get_user_type(self, id):
        """
        Purpose:
            Retrieve the user type (e.g., role or classification) of a user based on their user ID.
        
        Input:
            id (int | str):
                The user ID used to locate the user.
        
        Output:
            str or None:
                Returns the user type if found, otherwise None.
        
        Guide/Warning:
            - Assumes the `id` column is unique in the users table.
            - Relies on fixed column ordering (row[0]); altering the query may break the function.
            - Returns None if no matching user is found—caller must handle this safely.
        """
        row = self.db.fetch_one(
            "SELECT user_type FROM users WHERE id = ?",
            (id,)
        )
        return row[0] if row else None

    def get_approver(self, id):
        """
        Purpose:
            Retrieve the full name of the approver (i.e., the user that the given user reports to)
            based on the user's ID.
        
        Input:
            id (int | str):
                The user ID whose approver is to be retrieved.
        
        Output:
            str or None:
                Returns the full name of the approver if found, otherwise None.
        
        Guide/Warning:
            - Uses a LEFT JOIN; if the user has no assigned approver (`reports_to` is NULL),
              the result will be None.
            - Assumes the `id` column is unique in the users table.
            - Relies on fixed column indexing (row[0]); modifying the SELECT clause may break the function.
            - Returns None if the user does not exist or has no approver—ensure proper handling downstream.
        """
        row = self.db.fetch_one(            
            r"""
                select us_parent.full_name
                from users us_child
                left join users us_parent
                	on
                		us_parent.id=us_child.reports_to
                where 
                us_child.id = ?
            """,
            (id,)
        )
        return row[0] if row else None

    