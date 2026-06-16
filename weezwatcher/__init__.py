"""Alert-only watcher for Weezevent ticket availability.

Polls a Weezevent ticket widget's public JSON endpoint and notifies when a
watched (cheap) tier transitions from sold-out to available. It never buys,
reserves, or carts anything -- it only tells you to go buy it yourself.
"""

__version__ = "0.1.0"
