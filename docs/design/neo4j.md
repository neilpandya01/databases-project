# Neo4j graph model

MySQL is the source of truth for the catalog and orders. Neo4j uses the same integer IDs and stores the relationships needed to follow purchases across orders, products, and categories.

```mermaid
flowchart LR
    User -->|PLACED| Order
    Order -->|CONTAINS| ProductVariant
    ProductVariant -->|VARIANT_OF| Product
    Product -->|IN_CATEGORY| Category
    Category -->|SUBCATEGORY_OF| Category
```

## Nodes

| Label | Properties | MySQL source |
|---|---|---|
| `User` | `user_id` (integer) | `users` |
| `Order` | `order_id` (integer), `placed_at` (local datetime), `status` (string) | `orders` |
| `ProductVariant` | `variant_id` (integer) | `product_variants` |
| `Product` | `product_id` (integer), `name` (string) | `products` |
| `Category` | `category_id` (integer), `name` (string) | `categories` |

`Order.placed_at` preserves the local date and time stored in MySQL's `DATETIME` column. Copy category names as stored in MySQL so lookups can use the same spelling.

## Relationships

| From | Relationship | To | MySQL source and cardinality |
|---|---|---|---|
| `User` | `PLACED` | `Order` | `orders.user_id`. Every order has one user. A user can place many orders. |
| `Order` | `CONTAINS` | `ProductVariant` | One relationship per `order_items` row. It carries `order_item_id` and `quantity`, both integers. An order can have multiple lines for the same variant. |
| `ProductVariant` | `VARIANT_OF` | `Product` | `product_variants.product_id`. Each variant belongs to one product. |
| `Product` | `IN_CATEGORY` | `Category` | `products.category_id`. Each product belongs to one category. |
| `Category` (child) | `SUBCATEGORY_OF` | `Category` (parent) | `categories.parent_category_id`. Create the relationship when the parent ID is present. |

The DDL enforces uniqueness for each node ID, category name, and order-item ID. These constraints also provide indexes for looking up IDs and category names. The loader is responsible for supplying the documented properties and connecting each edge to the endpoints identified by the MySQL foreign keys.

## Co-purchases

For Task 12, an indexed category lookup can start at headphones and follow their products and variants to the orders containing them. From those orders, the same graph links lead to the other products in each basket. In SQL, the same question joins the order lines back to each other on `order_id` and joins each set of lines through variants to products. The graph stores those connections as traversable relationships and can limit the starting orders to ones that contain headphones.

An order is the unit of co-occurrence. The order-item IDs preserve individual lines, and resolving variants to their product lets the query count each product at most once per matching order, even when a basket contains several of its variants.

## Apply the schema

From the repository root, with the Neo4j service running from Docker Compose, run the following before loading graph data.

```sh
docker compose exec -T neo4j sh -c \
  'cypher-shell -u neo4j -p "${NEO4J_AUTH#*/}" -d neo4j' \
  < schema/neo4j/01_schema.cypher
```

The statements can be run again on the same database. Use `SHOW CONSTRAINTS` in Neo4j Browser or Cypher Shell to list the seven constraints.
