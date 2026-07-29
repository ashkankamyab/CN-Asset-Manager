from abc import ABC, abstractmethod


class BaseCostProvider(ABC):
    @abstractmethod
    def refresh_costs(self, accounts) -> dict:
        """Fetch and update costs for the given accounts. Return summary dict."""
        ...
