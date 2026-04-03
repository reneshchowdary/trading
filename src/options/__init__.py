"""
Options trade-construction layer.

Translates directional signals into defined-risk NIFTY options spreads.
"""
from src.options.options_types import (
    OptionType,
    SpreadType,
    SpreadDirection,
    OptionsContract,
    OptionsSpread,
    SpreadPosition
)
from src.options.strike_selection import StrikeSelector
from src.options.expiry_selection import ExpirySelector
from src.options.position_state import PositionStateManager
from src.options.spread_constructor import SpreadConstructor
from src.options.trade_service import OptionsTradeService

__all__ = [
    # Types
    "OptionType",
    "SpreadType",
    "SpreadDirection",
    "OptionsContract",
    "OptionsSpread",
    "SpreadPosition",
    # Components
    "StrikeSelector",
    "ExpirySelector",
    "PositionStateManager",
    "SpreadConstructor",
    # Main service
    "OptionsTradeService",
]


# Made with Bob