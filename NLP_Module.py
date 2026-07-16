# NLP_Module.py

import warnings
warnings.filterwarnings("ignore")

import sys
import contextlib
import os

from openai import OpenAI
from My_Semantic_Search import CosineSearch


OPENAI_API_KEY = 'TEST'


class NLPModule:
    def __init__(self):
        self.client = OpenAI(api_key=OPENAI_API_KEY)
        self.search = None  # lazy load
        

    # =========================================
    # INTERNAL: Lazy load cosine search
    # =========================================
    def get_search(self):
        """
        Purpose:
            Lazily initialize and retrieve a CosineSearch instance, ensuring it is created
            only once and reused across calls.
        
        Input:
            None
        
        Output:
            CosineSearch:
                Returns an initialized CosineSearch object.
        
        Guide/Warning:
            - Uses lazy initialization; the search object is created only if self.search is None.
            - Suppresses stdout during model initialization by redirecting output to stderr.
            - Assumes CosineSearch constructor signature: CosineSearch(model, top_k, threshold).
            - Hardcoded parameters (None, 5, 0); adjust if different behavior is required.
            - Not thread-safe; concurrent access may create multiple instances if not controlled.
            - Requires CosineSearch class to be available in scope.
        """
        if self.search is None:
            # 🔇 prevent stdout pollution during model load
            with contextlib.redirect_stdout(sys.stderr):
                self.search = CosineSearch(None, 5, 0)
        return self.search

    # =========================================
    # APPROVAL REQUEST DETECTION
    # =========================================
    def is_approval_asked(self, comment: str) -> bool:
        """
        Purpose:
            Determine whether a given comment expresses intent to request approval using
            an LLM-based classifier.
        
        Input:
            comment (str):
                The message text to be analyzed for approval request intent.
        
        Output:
            bool:
                Returns True if the comment is interpreted as asking for approval,
                otherwise False.
        
        Guide/Warning:
            - Uses an external LLM (gpt-5-mini) for intent classification; results are probabilistic,
              not guaranteed deterministic.
            - Prompt enforces strict output ("TRUE" or "FALSE"), but response parsing relies on
              text.startswith("TRUE"); unexpected formats may affect accuracy.
            - Network/API latency and availability will impact performance and reliability.
            - No retry or error handling for API failures—exceptions may propagate.
            - Sensitive to prompt wording; modifying examples or instructions may change behavior.
            - Input comment is directly embedded into the prompt; ensure it is properly sanitized
              if used in sensitive contexts.
        """

        prompt = f"""
You are an intent classifier for helpdesk tickets.

Determine whether the message is ASKING someone to approve or authorize something.

Approval intent includes requests for:
- approval
- authorization
- sign-off
- clearance
- permission
- go-ahead
- confirmation to proceed

Examples:

"Please approve this request" -> TRUE  
"Can you authorize this?" -> TRUE  
"Kindly sign off on this ticket" -> TRUE  
"May I get approval?" -> TRUE  
"Please allow this change" -> TRUE  

"I approve this request." -> FALSE  
"This is already approved." -> FALSE  
"I rejected the request." -> FALSE  
"This looks good." -> FALSE  

Return ONLY one word: TRUE or FALSE.

Message:
{comment}
"""

        response = self.client.responses.create(
            model="gpt-5-mini",
            input=prompt,
            max_output_tokens=128
        )

        text = response.output_text.strip().upper()
        return text.startswith("TRUE")

    # =========================================
    # APPROVAL DECISION ENGINE
    # =========================================
    def is_approved(self, raw_text):
        """
        Purpose:
            Analyze a raw approval message and determine the final decision state
            (APPROVED, REJECTED, or NEED_CLARIFICATION) using clause-level semantic
            classification via cosine similarity.
    
        Input:
            raw_text (str):
                The full message text containing one or more decision clauses.
    
        Output:
            tuple (dict, str, float):
                (
                    clause_results: dict,   # per-clause classification results from search engine
                    final_decision: str,    # "APPROVED", "REJECTED", or "NEED_CLARIFICATION"
                    current_score: float    # similarity score of the clause that determined the final decision
                )
    
        Guide/Warning:
            - Splits input into clauses using "."; complex sentence structures may not be parsed correctly.
            - Uses cosine similarity search (CosineSearch) for classification; results depend on embedding quality and dataset.
            - LABEL_MAP converts model labels into short codes:
                A = Approve, R = Reject, W = Warning, S = Soft Conditional, C = Conditional.
            - Decision logic:
                - If no strong signal (A or R) is found → NEED_CLARIFICATION.
                - First strong label sets initial state.
                - "W" and "S" have minimal impact and are ignored.
                - "C" (conditional) converts APPROVE into REJECT (treated as a blocker).
                - Later strong signals (A or R) override earlier ones.
            - current_score tracks the similarity score of the clause that most recently affected the final decision state.
            - Returns both raw clause-level results and final decision for traceability.
            - Special input "NO_DECISION_CLAUSE" immediately returns NEED_CLARIFICATION.
            - Not deterministic; depends on similarity scoring and underlying search model behavior.
            - Assumes get_search() is properly initialized and returns a valid search object.
        """
    
        LABEL_MAP = {
            "APPROVE": "A",
            "REJECT": "R",
            "WARNING": "W",
            "SOFT_CONDITIONAL": "S",
            "CONDITIONAL": "C"
        }
        # ========================
        # STEP 1: CHOOSE SCORE THRESHOLD
        # ========================
        score_threshold = 0.5 # starting this value, the intent identified thru deterministic is good. Below it. the Language model tries to infere as fallback
    
        # ========================
        # STEP 2: SPLIT
        # ========================
        current_score = 0
    
        if raw_text == "NO_DECISION_CLAUSE":
            return {}, "NEED_CLARIFICATION", current_score
    
        clauses = [c.strip() for c in raw_text.split(".") if c.strip()]
    
        if not clauses:
            return {}, "NEED_CLARIFICATION", current_score
    
        # ========================
        # STEP 3: COSINE SEARCH
        # ========================
        clause_results = {}
        labels = []
        scores = []
    
        search = self.get_search()
    
        for clause in clauses:
            result = search.search(
                clause,
                top_n=1,
                threshold=0
            )
    
            label = result[0]["label"]
            short = LABEL_MAP.get(label, "W")
    
            labels.append(short)
            scores.append(result[0]["score"])
            clause_results[clause] = result
    
        # ========================
        # STEP 4: FINAL DECISION
        # ========================
        if not any(l in ["A", "R"] for l in labels):
            return clause_results, "NEED_CLARIFICATION", current_score
    
        state = labels[0]
        current_score = scores[0]
    
        for i, nxt in enumerate(labels[1:], start=1):
    
            if nxt in ["W", "S"]:  # Almost no weight
                continue
    
            if nxt == "C":
                if state == "A":
                    state = "R"  # Conditional approval = roadblock → treat as reject
                    current_score = scores[i]
                continue
    
            if nxt in ["A", "R"]:
                state = nxt
                current_score = scores[i]
        
        
        
        
    
        # Final mapping
        if state == "A":
            final = "APPROVED"
        elif state == "R":
            final = "REJECTED"
        else:
            final = "NEED_CLARIFICATION"

        
        # LLM overrides
        if current_score < score_threshold:

            llm_result = self.is_approved_llm(raw_text)

            final = llm_result["label"]
            # current_score='N/A'
        

                
        return clause_results, final, current_score 
    
    
    
    def is_approved_llm(self, raw_text)->dict:

        prompt = f"""
    You are a workflow approval classifier.

    Return EXACTLY ONE label:

    APPROVED
    REJECTED
    APPROVED_WITH_WARNING
    REJECTED_HARD_CONDITION
    NEED_CLARIFICATION

    Definitions:

    APPROVED
    - Execution may proceed immediately.

    APPROVED_WITH_WARNING
    - Execution may proceed immediately.
    - User gives advice, caution, reminder, or warning.
    - Warning does NOT block execution.

    REJECTED
    - User explicitly denies or stops execution.

    REJECTED_HARD_CONDITION
    - User appears to approve but introduces a roadblock.
    - Execution must NOT proceed yet.

    NEED_CLARIFICATION
    - No approval intent can be determined.
    - Message is ambiguous, unrelated, nonsensical, or lacks a decision.
  

    Rule:
    If execution cannot start immediately because of any condition,
    dependency, approval, review, validation, testing, signoff,
    future date, or prerequisite, return REJECTED_HARD_CONDITION.

    Message:
    {raw_text}

    Return ONLY the label.
    """

        response = self.client.chat.completions.create(
            model="gpt-4.1",
            messages=[
                {"role": "user", "content": prompt}
            ]
        )

        reason = (
            response.choices[0]
            .message.content
            .strip()
            .splitlines()[0]
            .strip()
            .upper()
        )

        VALID_REASONS = {
            "APPROVED",
            "REJECTED",
            "APPROVED_WITH_WARNING",
            "REJECTED_HARD_CONDITION",
            "NEED_CLARIFICATION"
        }

        if reason not in VALID_REASONS:
            reason = "NEED_CLARIFICATION"

        # Convert detailed reason into final label
        if reason in ["APPROVED", "APPROVED_WITH_WARNING"]:
            label = "APPROVED"
        elif reason in ["REJECTED", "REJECTED_HARD_CONDITION"]:
            label = "REJECTED"
        else:
            label = "NEED_CLARIFICATION"

        #return label, reason
        return {
            "label":label,
            "reason":reason
        }
    

    