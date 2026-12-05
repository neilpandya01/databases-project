WITH RECURSIVE fashion_cats AS (
    SELECT category_id, name
    FROM categories
    WHERE name = 'fashion'

    UNION ALL

    SELECT c.category_id, c.name
    FROM categories c
    INNER JOIN fashion_cats fc
        ON c.parent_category_id = fc.category_id
)

SELECT
    p.product_id,
    p.name AS product_name,
    p.brand,
    fc.name AS category,
    pv.variant_id,
    pv.size,
    pv.color
FROM products p
INNER JOIN fashion_cats fc
    ON p.category_id = fc.category_id
INNER JOIN product_variants pv
    ON p.product_id = pv.product_id
ORDER BY p.product_id, pv.variant_id;