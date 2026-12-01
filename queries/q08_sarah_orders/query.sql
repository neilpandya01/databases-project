SET @sarah_id = (SELECT user_id FROM users WHERE first_name = 'Sarah' ORDER BY user_id LIMIT 1);

SELECT o.order_id, o.placed_at, o.status order_status, p.name product_name, 
    pv.size, pv.color, oi.quantity, oi.unit_price, pm.method_type payment_method, 
    pm.brand_or_institution, pm.last4, pay.status payment_status, so.name shipping_option
FROM orders o
INNER JOIN order_items oi ON o.order_id = oi.order_id
INNER JOIN product_variants pv ON oi.variant_id = pv.variant_id
INNER JOIN products p ON pv.product_id = p.product_id
INNER JOIN shipping_options so ON o.shipping_option_id = so.shipping_option_id
LEFT JOIN payments pay ON o.order_id = pay.order_id AND pay.status = 'captured'
LEFT JOIN payment_methods pm ON pay.payment_method_id = pm.payment_method_id
WHERE o.user_id = @sarah_id
ORDER BY o.placed_at, o.order_id, oi.order_item_id;