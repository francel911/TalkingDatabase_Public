import pandas as pd
import numpy as np
import math
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
from pathlib import Path


class CosineSearch:
    def __init__(
        self,
        file_path: str = None,
        top_n: int = 5,
        threshold: float = 0.6,
        model_name: str = "all-MiniLM-L6-v2"
    ):
        """
        file_path  : Path to Excel file
        top_n      : Number of top similar results to return
        threshold  : Minimum cosine similarity threshold
        model_name : SentenceTransformer model
        """
        if file_path is None:
            base_dir = Path(__file__).resolve().parent
            file_path = base_dir / "approval corpus.xlsx"
        self.file_path = file_path
        self.top_n = top_n
        self.threshold = threshold

        # Load model
        self.model = SentenceTransformer(model_name)

        # Load Excel (left-most sheet automatically)
        self.df = pd.read_excel(self.file_path, sheet_name=0)

        # Use first 2 columns only
        self.df = self.df.iloc[:, :2]
        self.df.columns = ["text", "label"]

        # Drop NA rows
        self.df = self.df.dropna(subset=["text"])

        # Precompute embeddings
        self.embeddings = self.model.encode(
            self.df["text"].tolist(),
            convert_to_numpy=True
        )

    def search(self, query: str, top_n: int = None, threshold: float = None):
        """
        Perform cosine similarity search.

        query      : Input query string
        top_n      : Optional override of top_n
        threshold  : Optional override of threshold
        """

        top_n = top_n if top_n is not None else self.top_n
        threshold = threshold if threshold is not None else self.threshold

        query_embedding = self.model.encode([query], convert_to_numpy=True)

        similarities = cosine_similarity(
            query_embedding,
            self.embeddings
        )[0]

        results = []

        for idx, score in enumerate(similarities):
            if score >= threshold:
                results.append({
                    "text": self.df.iloc[idx]["text"],
                    "label": self.df.iloc[idx]["label"],
                    "score": math.floor(float(score) * 100 + 0.5) / 100
                })

        # Sort by score descending
        results = sorted(results, key=lambda x: x["score"], reverse=True)

        return results[:top_n]