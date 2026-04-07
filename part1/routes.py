import uuid
from decimal import Decimal, InvalidOperation

from flask import Flask, request, current_app

from models import db, Product, Inventory, Warehouse
from auth import get_current_user

app = Flask(__name__)

@app.route('/api/products', methods=['POST'])
def create_product():
    user = get_current_user()  # Require authentication upfront so anonymous clients cannot create products
    if not user:
        return {'error': 'Authentication required'}, 401

    data = request.get_json(silent=True)  # Avoid crashes when Content-Type is wrong or body is invalid JSON
    if data is None:
        return {'error': 'Request must contain valid JSON'}, 400

    required_fields = ['name', 'sku', 'price', 'warehouse_id']
    missing_fields = [field for field in required_fields if field not in data]
    if missing_fields:
        return {'error': f"Missing required fields: {', '.join(missing_fields)}"}, 400

    try:
        warehouse_uuid = uuid.UUID(str(data['warehouse_id']))
    except (ValueError, TypeError):
        return {'error': 'warehouse_id must be a valid UUID'}, 400

    product_name = str(data['name']).strip()
    product_sku = str(data['sku']).strip()
    if not product_name:
        return {'error': 'name cannot be empty'}, 400
    if not product_sku:
        return {'error': 'sku cannot be empty'}, 400

    try:
        product_price = Decimal(str(data['price']))
    except (InvalidOperation, TypeError):
        return {'error': 'price must be a valid decimal number'}, 400
    if product_price <= 0:
        return {'error': 'price must be greater than zero'}, 400

    initial_quantity = data.get('initial_quantity', 0)
    try:
        initial_quantity = int(initial_quantity)
    except (TypeError, ValueError):
        return {'error': 'initial_quantity must be an integer'}, 400
    if initial_quantity < 0:
        return {'error': 'initial_quantity must be zero or positive'}, 400

    existing_product = Product.query.filter_by(sku=product_sku).first()
    if existing_product:
        return {'error': 'SKU already exists'}, 409

    warehouse = Warehouse.query.filter_by(id=str(warehouse_uuid)).first()
    if not warehouse:
        return {'error': 'Warehouse not found'}, 404

    if getattr(user, 'company_id', None) != warehouse.company_id:
        return {'error': 'Forbidden: cannot create products for another company'}, 403

    try:
        product = Product(
            name=product_name,
            sku=product_sku,
            price=product_price,
            company_id=warehouse.company_id,
        )  # Create product with company association to avoid orphaned cross-company products

        db.session.add(product)
        db.session.flush()  # Flush so SQLAlchemy assigns the product ID before creating the inventory row

        inventory = Inventory(
            product_id=product.id,
            warehouse_id=warehouse.id,
            quantity=initial_quantity,
        )  # Create inventory row inside the same transaction to maintain atomicity

        db.session.add(inventory)
        db.session.commit()  # Single commit outside all validation ensures rollback safety on failure

        return {'message': 'Product created', 'product_id': product.id}, 201
    except Exception:
        db.session.rollback()  # Undo any partial database changes on failure
        current_app.logger.exception('Failed to create product and inventory')
        return {'error': 'Internal server error while creating product'}, 500
