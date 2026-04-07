import uuid
from decimal import Decimal

from flask import Flask, request, current_app
from sqlalchemy import func, and_, text
from sqlalchemy.orm import aliased

from auth import get_current_user
from models import (
    db,
    Company,
    Warehouse,
    Product,
    Inventory,
    InventoryLog,
    ProductSupplier,
    Supplier,
)

app = Flask(__name__)

@app.route('/api/companies/<company_id>/alerts/low-stock', methods=['GET'])
def get_low_stock_alerts(company_id):
    user = get_current_user()  # Ensure the request is authenticated before querying company data
    if not user:
        return {'error': 'Authentication required'}, 401

    try:
        company_uuid = uuid.UUID(company_id)
    except (ValueError, TypeError):
        return {'error': 'company_id must be a valid UUID'}, 400

    company = Company.query.filter_by(id=str(company_uuid)).first()
    if not company:
        return {'error': 'Company not found'}, 404

    if getattr(user, 'company_id', None) != company.id:
        return {'error': 'Forbidden: user does not belong to this company'}, 403

    try:
        sales_30d_subquery = (
            db.session.query(
                InventoryLog.inventory_id.label('inventory_id'),
                func.sum(func.abs(InventoryLog.quantity_change)).label('total_sold')
            )
            .filter(
                InventoryLog.reason == 'sale',
                InventoryLog.changed_at >= text("now() - interval '30 days'")
            )
            .group_by(InventoryLog.inventory_id)
            .subquery()
        )

        supplier_ranked = (
            db.session.query(
                ProductSupplier.product_id.label('product_id'),
                Supplier.id.label('supplier_id'),
                Supplier.name.label('supplier_name'),
                Supplier.contact_email.label('supplier_contact_email'),
                func.row_number()
                .over(partition_by=ProductSupplier.product_id, order_by=Supplier.name)
                .label('rn')
            )
            .join(Supplier, ProductSupplier.supplier_id == Supplier.id)
            .subquery()
        )

        supplier_first = aliased(supplier_ranked)

        query = (
            db.session.query(
                Inventory,
                Product,
                Warehouse,
                supplier_first.c.supplier_id,
                supplier_first.c.supplier_name,
                supplier_first.c.supplier_contact_email,
                sales_30d_subquery.c.total_sold,
            )
            .join(Product, Inventory.product_id == Product.id)
            .join(Warehouse, Inventory.warehouse_id == Warehouse.id)
            .join(sales_30d_subquery, Inventory.id == sales_30d_subquery.c.inventory_id)
            .outerjoin(
                supplier_first,
                and_(
                    supplier_first.c.product_id == Product.id,
                    supplier_first.c.rn == 1,
                ),
            )
            .filter(
                Warehouse.company_id == company.id,
                Inventory.quantity < Inventory.threshold,
            )
        )

        result_rows = query.all()

        alerts = []
        for inventory, product, warehouse, supplier_id, supplier_name, supplier_email, total_sold in result_rows:
            if total_sold is None or total_sold == 0:
                continue  # Skip rows with no recent sales velocity even though the join should already filter them

            average_daily_sales = float(total_sold) / 30.0
            days_until_stockout = None
            if average_daily_sales > 0:
                days_until_stockout = float(inventory.quantity) / average_daily_sales
                if days_until_stockout.is_integer():
                    days_until_stockout = int(days_until_stockout)

            alerts.append({
                'product_id': product.id,
                'product_name': product.name,
                'sku': product.sku,
                'warehouse_id': warehouse.id,
                'warehouse_name': warehouse.name,
                'current_stock': inventory.quantity,
                'threshold': inventory.threshold,
                'days_until_stockout': days_until_stockout,
                'supplier': {
                    'id': supplier_id,
                    'name': supplier_name,
                    'contact_email': supplier_email,
                } if supplier_id is not None else None,
            })

        return {'alerts': alerts, 'total_alerts': len(alerts)}, 200
    except Exception:
        current_app.logger.exception('Failed to fetch low-stock alerts')
        return {'error': 'Internal server error while retrieving alerts'}, 500
