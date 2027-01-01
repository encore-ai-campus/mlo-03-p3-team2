"""Kafka topics owned by the batch analytics pipeline."""

LIVE_WATCH_TOPIC = "enshora.live.watch.v1"
LIVE_CHAT_TOPIC = "enshora.live.chat.v1"
LIVE_BROADCAST_TOPIC = "enshora.live.broadcast.v1"
LIVE_STUDIO_SESSION_TOPIC = "enshora.live.studio-session.v1"
LIVE_LIKE_TOPIC = "enshora.live.like.v1"
LIVE_BROADCAST_PRODUCT_TOPIC = "enshora.live.broadcast-product.v1"
USER_ORDER_TOPIC = "enshora.commerce.order.v2"
USER_ORDER_ITEM_TOPIC = "enshora.commerce.order-item.v2"
USER_PRODUCT_VIEW_TOPIC = "enshora.catalog.product-view.v2"
USER_SEARCH_EVENT_TOPIC = "enshora.catalog.search-event.v1"
VIDEO_ASSET_TOPIC = "enshora.video.asset.v1"
SECURITY_NETWORK_TOPIC = "enshora.security.network.v1"

RAW_TOPICS = (
    LIVE_BROADCAST_TOPIC,
    LIVE_STUDIO_SESSION_TOPIC,
    USER_ORDER_TOPIC,
    USER_ORDER_ITEM_TOPIC,
    VIDEO_ASSET_TOPIC,
    LIVE_LIKE_TOPIC,
    LIVE_BROADCAST_PRODUCT_TOPIC,
    LIVE_WATCH_TOPIC,
    USER_PRODUCT_VIEW_TOPIC,
)
