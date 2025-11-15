import frappe

def execute():
    """
    Patch to create Tooltrack Kit Item and Tooltrack Checklist Item doctypes.
    Executed during bench migrate.
    """

    # Create Tooltrack Checklist Item (child table for Asset Maintenance checklists)
    if not frappe.db.exists("DocType", "Tooltrack Checklist Item"):
        checklist_item = frappe.get_doc({
            "doctype": "DocType",
            "name": "Tooltrack Checklist Item",
            "module": "AssetView",
            "app_name": "assetview",
            "title": "Tooltrack Checklist Item",
            "description": "Child table for inspection checklists in Asset Maintenance.",
            "custom": 1,
            "fields": [
                {
                    "label": "Item",
                    "fieldname": "item",
                    "fieldtype": "Data",
                    "reqd": 1
                },
                {
                    "label": "Status",
                    "fieldname": "status",
                    "fieldtype": "Select",
                    "options": "Pass\nFail\nN/A",
                    "default": "N/A",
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
            "search_fields": "item"
        })
        checklist_item.insert(ignore_permissions=True)
        frappe.db.commit()