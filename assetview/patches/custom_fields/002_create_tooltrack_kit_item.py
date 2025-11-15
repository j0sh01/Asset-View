import frappe

def execute():
    """
    Patch to create missing Tooltrack Kit Item doctype
    """
    # Check if Tooltrack Kit Item exists
    if not frappe.db.exists("DocType", "Tooltrack Kit Item"):
        frappe.log_error("Creating missing Tooltrack Kit Item doctype")
        
        kit_item = frappe.get_doc({
            "doctype": "DocType",
            "name": "Tooltrack Kit Item",
            "module": "AssetView",
            "app_name": "assetview",
            "title": "Tooltrack Kit Item", 
            "description": "Child table for bundling assets into kits or groups in AssetView.",
            "custom": 1,
            "fields": [
                {
                    "label": "Asset",
                    "fieldname": "asset",
                    "fieldtype": "Link", 
                    "options": "Asset",
                    "reqd": 1
                },
                {
                    "label": "Quantity",
                    "fieldname": "quantity",
                    "fieldtype": "Int",
                    "default": "1",
                    "reqd": 1
                },
                {
                    "label": "Notes", 
                    "fieldname": "notes",
                    "fieldtype": "Small Text"
                }
            ],
            "permissions": [
                {
                    "role": "System Manager",
                    "read": 1,
                    "write": 1,
                    "create": 1, 
                    "delete": 1
                }
            ],
            "sort_field": "modified",
            "sort_order": "DESC",
            "istable": 1,
            "engine": "InnoDB",
            "allow_import": 0,
            "allow_rename": 0,
            "show_name_in_global_search": 0,
            "quick_entry": 0,
            "beta": 0,
            "search_fields": "asset"
        })
        
        kit_item.insert(ignore_permissions=True)
        frappe.db.commit()
        print("Tooltrack Kit Item created successfully in patch")
    else:
        print("Tooltrack Kit Item already exists")