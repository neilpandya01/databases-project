SELECT pv.variant_id, pv.product_id, p.name product_name, pv.sku, pv.size, pv.color, pv.quantity_available
FROM product_variants pv
INNER JOIN products p ON pv.product_id = p.product_id
WHERE pv.is_active AND pv.quantity_available < 5
ORDER BY pv.quantity_available, pv.product_id, pv.variant_id;