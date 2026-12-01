SELECT c.cart_id, MAX(c.user_id), MAX(c.last_device_type),
    COALESCE(SUM(ci.quantity), 0) item_count,
    COALESCE(SUM(ci.quantity * ci.unit_price), 0) total_amount
FROM carts c
LEFT JOIN cart_items ci ON c.cart_id = ci.cart_id
WHERE c.status = 'active'
GROUP BY c.cart_id
ORDER BY c.cart_id;