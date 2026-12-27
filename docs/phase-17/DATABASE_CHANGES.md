# Database Changes (Phase 17)
- **Zero destructive migrations.**
- Reads existing open paper trades from `BotTrade` (`status='OPEN'`).
- Paper and live books remain strictly isolated; Zerodha is not connected.
