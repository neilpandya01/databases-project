SELECT u.user_id,
    COUNT(o.order_id) total_orders,
    DATEDIFF(NOW(), MAX(o.placed_at)) days_since_last_purchase
FROM users u
LEFT JOIN orders o ON u.user_id = o.user_id AND o.status <> 'cancelled'
GROUP BY u.user_id
ORDER BY u.user_id;