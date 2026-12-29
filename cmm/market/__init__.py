"""Market intelligence: trade tables, buyer estimates and the chrome netback.

Everything here returns plain data (dicts, lists, dataclasses). Nothing goes
online, and nothing is drawn: the dashboard and the command line do that.
Numbers and their sources are in config/market.yaml."""
from .estimates import buyer_estimates
from .netback import NetbackInputs, NetbackResult, netback, netback_inputs
from .trade import ensure_trade_data, trade_view

__all__ = ["NetbackInputs", "NetbackResult", "buyer_estimates", "ensure_trade_data", "netback", "netback_inputs",
           "trade_view"]
