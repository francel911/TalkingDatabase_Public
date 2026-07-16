# Dependency_Loader.py

from My_Semantic_Search import CosineSearch

class DependencyLoader:
    """
    Centralized loader for heavy dependencies (models, pipelines, etc.)
    Ensures each resource is loaded only once.
    """

    _cosine_search_instance = None

    @classmethod
    def get_cosine_search(cls):
        """
        Returns a singleton instance of CosineSearch.
        Loads model only once.
        """
        if cls._cosine_search_instance is None:
            #print("[DependencyLoader] Loading CosineSearch model...")
            cls._cosine_search_instance = CosineSearch(None, 5, 0)
            #print("[DependencyLoader] CosineSearch ready.")

        return cls._cosine_search_instance