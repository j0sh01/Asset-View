import frappe
from frappe import _
from frappe.utils import today, getdate, add_days, flt
from frappe.integrations.utils import send_sms  # For notifications (configure Twilio if needed)
import json


@frappe.whitelist()
def get_asset_categories():
    """
    Returns all asset categories.
    """
    categories = frappe.get_all("Asset Category", fields=["name", "category_name", "description"])
    return {"categories": categories}


@frappe.whitelist()
def get_assets_by_category(category_name):
    """
    Returns assets for a given category.
    """
    assets = frappe.get_all("Asset",
        filters={"asset_category": category_name, "status": ["!=", "Scrapped"]},
        fields=["name", "asset_name", "status", "location", "asset_category"]
    )
    return {"assets": assets}
    

@frappe.whitelist()
def loan_asset(asset_name, borrower_employee, due_date=None, notes=None, location_from=None):
    """
    Loan an asset to an employee (like ShareMyToolbox Loan action).
    - Updates Asset status to 'Loaned'.
    - Creates Asset Movement record.
    - Triggers workflow and notification.
    
    Payload example: {
        "asset_name": "TOOL-001",
        "borrower_employee": "EMP-001",
        "due_date": "2025-11-18",
        "notes": "For Site A project"
    }
    """
    if not frappe.has_permission("Asset", "write"):
        frappe.throw(_("Insufficient permission"))

    asset = frappe.get_doc("Asset", asset_name)
    if asset.status != "Available":
        frappe.throw(_("Asset {} is not available for loan.").format(asset_name))

    # Set due_date if not provided
    due_date = due_date or add_days(today(), 7)

    # Create Asset Movement
    movement = frappe.get_doc({
        "doctype": "Asset Movement",
        "purpose": "Issue",  # Or custom 'Loan'
        "asset": asset_name,
        "target_location": location_from or asset.location,
        "reference_name": borrower_employee,  # Link to Employee
        "transaction_date": today(),
        "expected_return_date": due_date,  # Custom field
        "notes": notes or "",
        "transaction_type": "Loan"  # Custom field
    })
    movement.insert(ignore_permissions=True)

    # Update Asset
    asset.status = "Loaned"  # Custom field
    asset.assigned_to = borrower_employee  # Custom field
    asset.save(ignore_permissions=True)

    # Trigger workflow (assumes Loan Workflow is set on Asset Movement)
    frappe.get_doc("Asset Movement", movement.name).submit()

    # Notification
    employee = frappe.get_doc("Employee", borrower_employee)
    frappe.sendmail(
        recipients=[employee.user_id],
        subject=_("Asset Loan: {}").format(asset.asset_name),
        message=_("You have been loaned {}. Due: {}").format(asset.asset_name, due_date)
    )
    # Optional SMS: send_sms([employee.cell_number], message)  # If phone field exists

    return {
        "status": "success",
        "movement_id": movement.name,
        "message": _("Asset {} loaned to {} until {}.").format(asset_name, employee.employee_name, due_date)
    }

@frappe.whitelist()
def return_asset(movement_name, notes=None):
    """
    Return a loaned asset (like ShareMyToolbox Return).
    - Updates Asset status to 'Available'.
    - Closes Asset Movement.
    
    Payload: {"movement_name": "ASM-001", "notes": "Returned in good condition"}
    """
    movement = frappe.get_doc("Asset Movement", movement_name)
    if movement.docstatus != 1 or movement.purpose != "Issue":
        frappe.throw(_("Invalid movement for return"))

    asset = frappe.get_doc("Asset", movement.asset)

    # Update Movement
    movement.append("movement_items", {  # If child table
        "asset": asset.name,
        "target_location": asset.location,  # Back to original
        "notes": notes or ""
    })
    movement.purpose = "Receipt"  # Or custom 'Return'
    movement.save()
    movement.submit()

    # Update Asset
    asset.status = "Available"
    asset.assigned_to = None
    asset.save()

    # Notification
    borrower = frappe.get_doc("Employee", asset.assigned_to) if asset.assigned_to else None
    if borrower:
        frappe.sendmail(
            recipients=[borrower.user_id],
            subject=_("Asset Returned: {}").format(asset.asset_name),
            message=_("Asset {} has been returned.").format(asset.asset_name)
        )

    return {"status": "success", "message": _("Asset returned successfully.")}

@frappe.whitelist()
def transfer_asset(asset_name, target_location, purpose="Transfer", notes=None):
    """
    Transfer asset between locations (like ShareMyToolbox Transfers).
    Supports bulk via asset_names list.
    
    Payload: {
        "asset_name": "TOOL-001",  # Or list: ["TOOL-001", "TOOL-002"]
        "target_location": "SITE-B",
        "purpose": "Transfer",
        "notes": "Moved to new job site"
    }
    """
    if isinstance(asset_name, str):
        asset_name = [asset_name]
    
    results = []
    for name in asset_name:
        asset = frappe.get_doc("Asset", name)
        if asset.status == "Loaned":
            results.append({"error": _("{} is loaned out.").format(name)})
            continue

        movement = frappe.get_doc({
            "doctype": "Asset Movement",
            "purpose": purpose,
            "asset": name,
            "target_location": target_location,
            "transaction_date": today(),
            "notes": notes or "",
            "transaction_type": purpose  # Custom
        })
        movement.insert()
        movement.submit()

        asset.location = target_location
        asset.status = "In-Transit" if purpose == "Transfer" else asset.status
        asset.save()

        results.append({"success": name, "movement_id": movement.name})

    return {"status": "success", "results": results}

@frappe.whitelist()
def conduct_audit(location_name, user_notes=None, photos=None):
    """
    Perform location-based audit (like ShareMyToolbox Audits + AssetPanda Checklists).
    - Fetches assets at location.
    - Updates last_audit_date; requires confirmation.
    - Photos: List of base64 or URLs (upload via frappe.attach_file if needed).
    
    Payload: {
        "location_name": "WAREHOUSE-1",
        "user_notes": "All tools accounted for",
        "photos": ["data:image/jpeg;base64,..."]  # Optional
    }
    Returns list of assets with status.
    """
    location = frappe.get_doc("Location", location_name)
    assets = frappe.get_all("Asset",
        filters={"location": location_name, "status": ["!=", "Scrapped"]},
        fields=["name", "asset_name", "status", "last_audit_date"]
    )

    audit_results = []
    for asset in assets:
        doc = frappe.get_doc("Asset", asset.name)
        doc.last_audit_date = today()  # Custom field
        doc.audit_notes = user_notes or ""  # Custom
        doc.save()

        # Attach photos if provided (simplified; use frappe.upload_file for full)
        if photos:
            for photo in photos:
                frappe.attach_file(
                    fid=doc.name,
                    filedata=photo,
                    filename="audit_photo.jpg",
                    doctype="Asset"
                )

        audit_results.append({
            "asset_name": asset.asset_name,
            "status": asset.status,
            "updated": True
        })

    # Log audit in Asset Maintenance if needed
    maintenance = frappe.get_doc({
        "doctype": "Asset Maintenance",
        "maintenance_type": "Audit",
        "location": location_name,
        "completion_date": today(),
        "notes": user_notes or "Audit completed via mobile"
    })
    maintenance.insert()

    return {
        "status": "success",
        "audited_assets": len(assets),
        "results": audit_results,
        "maintenance_log": maintenance.name
    }

@frappe.whitelist()
def log_maintenance(asset_name, maintenance_type, notes=None, checklist=None, photos=None):
    """
    Log maintenance/repair (like AssetPanda Work Orders).
    - Creates Asset Maintenance record.
    - Updates asset status if 'Repair'.
    - Checklist: JSON list of {item: "Check brakes", status: "Pass/Fail", notes: ""}.
    
    Payload: {
        "asset_name": "TOOL-001",
        "maintenance_type": "Routine",
        "notes": "Oil change done",
        "checklist": [{"item": "Brakes", "status": "Pass"}],
        "photos": ["base64..."]
    }
    """
    asset = frappe.get_doc("Asset", asset_name)

    maintenance = frappe.get_doc({
        "doctype": "Asset Maintenance",
        "asset": asset_name,
        "maintenance_type": maintenance_type,
        "start_date": today(),
        "completion_date": today(),
        "notes": notes or "",
        "inspection_checklist": checklist or []  # Custom child table; parse JSON
    })

    # Parse checklist if string
    if isinstance(checklist, str):
        maintenance.inspection_checklist = json.loads(checklist)

    # Handle photos
    if photos:
        for i, photo in enumerate(photos):
            frappe.attach_file(
                fid=maintenance.name,
                filedata=photo,
                filename=f"maintenance_photo_{i}.jpg",
                doctype="Asset Maintenance"
            )

    maintenance.insert()

    if maintenance_type == "Repair":
        asset.status = "In-Repair"
        asset.save()

        # Link to Asset Repair if costs involved (extend as needed)
        repair = frappe.get_doc({
            "doctype": "Asset Repair",
            "asset": asset_name,
            "failure_date": today(),
            "repair_status": "Completed",
            "repair_cost": 0  # Calculate if provided
        })
        repair.insert()

    # Notification to team
    team = frappe.get_all("Asset Maintenance Team", filters={"parent": maintenance.name})  # If teams linked
    if team:
        # Send to team members...
        # No-op placeholder to satisfy Python's requirement for a non-empty block
        pass

    return {
        "status": "success",
        "maintenance_id": maintenance.name,
        "message": _("Maintenance logged for {}.").format(asset.asset_name)
    }

@frappe.whitelist()
def get_dashboard_data(user_location=None):
    """
    Dashboard summary (like ShareMyToolbox real-time sync).
    - Counts by status/location.
    - Upcoming due dates.
    
    Payload: Optional {"user_location": "SITE-A"}
    """
    filters = {"status": ["!=", "Scrapped"]}
    if user_location:
        filters["location"] = user_location

    data = {
        "total_assets": frappe.db.count("Asset", filters=filters),
        "available": len(frappe.get_all("Asset", filters={**filters, "status": "Available"})),
        "loaned": len(frappe.get_all("Asset", filters={**filters, "status": "Loaned"})),
        "due_today": frappe.db.sql("""
            SELECT COUNT(*) FROM `tabAsset Movement`
            WHERE expected_return_date = %s AND docstatus = 1
        """, today())[0][0],
        "upcoming_maintenance": frappe.get_all("Asset Maintenance",
            fields=["asset", "next_maintenance_date"],
            filters={"next_maintenance_date": [">", today()], "docstatus": 1},
            limit=5
        )
    }

    return data
