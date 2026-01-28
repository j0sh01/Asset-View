import frappe
from frappe import _
from frappe.utils import today, getdate, add_days, flt
import json


@frappe.whitelist()
def get_current_user_profile():
    """
    Get the current logged-in user's profile information including linked employee details
    """
    try:
        # Get current user
        user = frappe.session.user
        
        if not user or user == "Guest":
            frappe.throw("No user logged in")
        
        # Get user document
        user_doc = frappe.get_doc("User", user)
        
        # Get user image URL if available
        user_image = None
        if user_doc.user_image:
            user_image = frappe.utils.get_url() + user_doc.user_image
        
        # Try to get linked employee information
        employee_info = None
        try:
            # Check if user is linked to an employee
            employee = frappe.get_value("Employee", {"user_id": user}, ["name", "employee_name", "designation", "department", "image"], as_dict=True)
            
            if employee:
                employee_image = None
                if employee.get("image"):
                    employee_image = frappe.utils.get_url() + employee.image
                
                employee_info = {
                    "name": employee.name,
                    "employee_name": employee.employee_name,
                    "designation": employee.designation,
                    "department": employee.department,
                    "image": employee_image
                }
        except Exception as e:
            frappe.log_error(f"Error fetching employee info: {str(e)}")
        
        # Prepare user profile response
        profile = {
            "user": user_doc.name,
            "email": user_doc.email,
            "full_name": user_doc.full_name,
            "first_name": user_doc.first_name,
            "last_name": user_doc.last_name,
            "mobile_no": user_doc.mobile_no,
            "phone": user_doc.phone,
            "user_image": user_image,
            "language": user_doc.language,
            "time_zone": user_doc.time_zone,
            "employee": employee_info
        }
        
        return profile
        
    except Exception as e:
        frappe.log_error(f"Error fetching user profile: {str(e)}")
        frappe.throw(f"Error fetching user profile: {str(e)}")


@frappe.whitelist()
def update_user_profile(full_name=None, mobile_no=None, phone=None):
    """
    Update the current logged-in user's profile information
    """
    try:
        # Get current user
        user = frappe.session.user
        
        if not user or user == "Guest":
            frappe.throw("No user logged in")
        
        # Get user document
        user_doc = frappe.get_doc("User", user)
        
        # Update fields if provided
        if full_name:
            user_doc.full_name = full_name
        
        if mobile_no:
            user_doc.mobile_no = mobile_no
        
        if phone:
            user_doc.phone = phone
        
        # Save the document
        user_doc.save(ignore_permissions=True)
        frappe.db.commit()
        
        return {
            "status": "success",
            "message": "Profile updated successfully"
        }
        
    except Exception as e:
        frappe.log_error(f"Error updating user profile: {str(e)}")
        frappe.throw(f"Error updating user profile: {str(e)}")


@frappe.whitelist()
def get_asset_categories():
    """
    Returns all asset categories with internal name and display name.
    """
    categories = frappe.get_all(
        "Asset Category",
        fields=["name", "asset_category_name"]
    )
    return {
        "categories": [
            {
                "name": cat["name"], # internal docname (e.g., "Motor Vehicle 2")
                "asset_category_name": cat["asset_category_name"] # display label (e.g., "Motor Vehicle 2")
            }
            for cat in categories
        ]
    }
    

@frappe.whitelist()
def get_assets_by_category(category_name=None):
    """
    Returns assets for a given category.
    Accepts either 'name' (docname) or 'asset_category_name'.
    Filters out scrapped assets.
    """
    # Debug information
    frappe.logger().info(f"=== DEBUG get_assets_by_category ===")
    frappe.logger().info(f"Request method: {frappe.request.method if frappe.request else 'No request'}")
    frappe.logger().info(f"category_name parameter: {category_name}")
    frappe.logger().info(f"form_dict: {frappe.form_dict}")
    frappe.logger().info(f"Request args: {frappe.request.args if frappe.request else 'No request'}")
    
    # Try to get from form_dict (for POST requests)
    if not category_name and frappe.form_dict:
        category_name = frappe.form_dict.get('category_name')
        frappe.logger().info(f"From form_dict: {category_name}")
    
    # Try to get from request JSON data
    if not category_name and frappe.request and frappe.request.data:
        try:
            import json
            data = json.loads(frappe.request.data)
            category_name = data.get('category_name')
            frappe.logger().info(f"From request.data: {category_name}")
        except:
            pass
    
    frappe.logger().info(f"Final category_name: {category_name}")
    
    if not category_name:
        frappe.throw("Category name is required. Please provide 'category_name' in the request body.")
    
    # Rest of the function remains the same
    category_doc = frappe.db.get_value(
        "Asset Category",
        category_name,
        "name"
    )
    
    if category_doc:
        category_filter = category_name
    else:
        category_doc = frappe.db.get_value(
            "Asset Category",
            {"asset_category_name": category_name},
            "name"
        )
        if category_doc:
            category_filter = category_doc
        else:
            frappe.throw(f"Asset Category '{category_name}' not found")
    
    assets = frappe.get_all(
        "Asset",
        filters={"asset_category": category_filter, "status": ["!=", "Scrapped"]},
        fields=["name", "asset_name", "status", "location", "asset_category"]
    )
    
    return {
        "assets": [
            {
                "name": asset["name"],
                "asset_name": asset["asset_name"],
                "status": asset["status"],
                "location": asset["location"],
                "asset_category": asset["asset_category"]
            }
            for asset in assets
        ]
    }
  

@frappe.whitelist()
def get_asset_locations(location=None, category=None):
    """
    Returns assets filtered by location and/or category.
    Includes geolocation fields (tooltrack_latitude, tooltrack_longitude).
    Filters out scrapped assets.
    """
    filters = {"status": ["!=", "Scrapped"]}
    if location:
        filters["location"] = location
    if category:
        filters["asset_category"] = category

    assets = frappe.get_all(
        "Asset",
        filters=filters,
        fields=[
            "name",
            "asset_name",
            "status",
            "location",
            "asset_category",
            "tooltrack_latitude",
            "tooltrack_longitude"
        ]
    )

    # Normalize output for reviewer-friendly API
    formatted = [
        {
            "id": asset["name"],                  # internal docname
            "asset_name": asset["asset_name"],    # human-readable name
            "status": asset["status"],
            "location": asset["location"],
            "asset_category": asset["asset_category"],
            "latitude": asset.get("tooltrack_latitude"),
            "longitude": asset.get("tooltrack_longitude")
        }
        for asset in assets
    ]

    return {"assets": formatted}

    
    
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
    """Get dashboard summary data with optional location filtering"""
    try:
        # Build filters based on location
        asset_filters = {}
        if user_location:
            asset_filters['location'] = user_location
        
        # Count total assets (with optional location filter)
        total_assets = frappe.db.count('Asset', asset_filters)
        
        # Count assets by tooltrack_status
        available = frappe.db.count('Asset', {
            **asset_filters,
            'tooltrack_status': 'Available'
        })
        
        loaned = frappe.db.count('Asset', {
            **asset_filters,
            'tooltrack_status': 'Loaned'
        })
        
        today = frappe.utils.today()
        due_today = 0  # Simplified, since no due date tracking
        
        # Upcoming maintenance: look at depreciation schedules
        upcoming_maintenance = []
        try:
            # Get schedules within next 10 days
            next_10_days = frappe.utils.add_days(today, 10)
            schedules = frappe.get_all(
                'Depreciation Schedule',
                filters={
                    'schedule_date': ['between', [today, next_10_days]]
                },
                fields=['parent', 'schedule_date', 'depreciation_amount'],
                order_by='schedule_date asc',
                limit=5
            )
            
            # Enhance with asset info
            for s in schedules:
                asset_info = frappe.db.get_value(
                    'Asset Depreciation Schedule',
                    s.parent,
                    ['asset', 'company'],
                    as_dict=True
                )
                if asset_info:
                    upcoming_maintenance.append({
                        'asset': asset_info['asset'],
                        'company': asset_info['company'],
                        'schedule_date': s.schedule_date,
                        'depreciation_amount': s.depreciation_amount
                    })
        except Exception as e:
            frappe.log_error(f"Upcoming maintenance error: {str(e)}")
        
        # Get recent asset movements for activity feed
        recent_movements = frappe.get_all(
            'Asset Movement',
            filters={'docstatus': 1},
            fields=['name', 'purpose', 'transaction_date', 'reference_doctype'],
            order_by='transaction_date desc',
            limit=5
        )
        
        # Enhance recent movements with asset details
        for movement in recent_movements:
            movement_assets = frappe.get_all(
                'Asset Movement Item',
                filters={'parent': movement.name},
                fields=['asset', 'asset_name', 'target_location'],
                limit=3
            )
            movement['assets'] = movement_assets
        
        return {
            'total_assets': total_assets,
            'available': available,
            'loaned': loaned,
            'due_today': due_today,
            'upcoming_maintenance': upcoming_maintenance,
            'recent_activity': recent_movements,
            'filtered_location': user_location
        }
    except Exception as e:
        frappe.log_error(f"Dashboard data error: {str(e)}")
        frappe.throw(f"Failed to get dashboard data: {str(e)}")


@frappe.whitelist()
def get_asset_details(asset_name):
    """
    Get detailed information about a specific asset including image, employee details, and movements
    """
    try:
        # Fetch the asset document
        asset = frappe.get_doc("Asset", asset_name)
        
        # Get company currency
        company_currency = frappe.get_cached_value("Company", asset.company, "default_currency")
        
        # Get the image URL if available
        image_url = None
        if asset.image:
            image_url = frappe.utils.get_url() + asset.image
        
        # Get assigned employee details if available
        assigned_employee = None
        if asset.get("tooltrack_assigned_to"):
            try:
                employee = frappe.get_doc("Employee", asset.tooltrack_assigned_to)
                assigned_employee = {
                    "name": employee.name,
                    "employee_name": employee.employee_name,
                    "designation": employee.designation,
                    "department": employee.department,
                    "image": frappe.utils.get_url() + employee.image if employee.image else None
                }
            except Exception as e:
                frappe.log_error(f"Error fetching employee details: {str(e)}")
        
        # Get recent movements/transactions for this asset
        movements = []
        try:
            asset_movements = frappe.get_all(
                "Asset Movement",
                filters={"asset": asset_name},
                fields=["name", "transaction_date", "purpose", "source_location", "target_location", "company"],
                order_by="transaction_date desc",
                limit=5
            )
            movements = asset_movements
        except Exception as e:
            frappe.log_error(f"Error fetching asset movements: {str(e)}")
        
        # Prepare the response
        asset_details = {
            "name": asset.name,
            "asset_name": asset.asset_name,
            "status": asset.status,
            "image": image_url,
            
            # Basic Information
            "asset_category": asset.asset_category,
            "location": asset.location,
            "item_code": asset.item_code,
            "company": asset.company,
            "department": asset.department,
            "custodian": asset.custodian,
            
            # Custom fields
            "tooltrack_status": asset.get("tooltrack_status"),
            "tooltrack_assigned_to": asset.get("tooltrack_assigned_to"),
            "tooltrack_qr_code": asset.get("tooltrack_qr_code"),
            "tooltrack_latitude": asset.get("tooltrack_latitude"),
            "tooltrack_longitude": asset.get("tooltrack_longitude"),
            "tooltrack_last_audit_date": asset.get("tooltrack_last_audit_date"),
            "tooltrack_audit_notes": asset.get("tooltrack_audit_notes"),
            
            # Financial Information with currency
            "purchase_date": asset.purchase_date,
            "gross_purchase_amount": asset.gross_purchase_amount,
            "current_value": asset.get("value_after_depreciation"),
            "currency": company_currency,
            
            # Additional details
            "assigned_employee": assigned_employee,
            "recent_movements": movements
        }
        
        return asset_details
        
    except frappe.DoesNotExistError:
        frappe.throw(f"Asset {asset_name} not found")
    except Exception as e:
        frappe.log_error(f"Error fetching asset details for {asset_name}: {str(e)}")
        frappe.throw(f"Error fetching asset details: {str(e)}")
        
        


# ============================================================================
# COST CENTERS
# ============================================================================

@frappe.whitelist()
def get_cost_centers():
    """Get all cost centers"""
    try:
        cost_centers = frappe.get_all(
            'Cost Center',
            fields=['name', 'company', 'parent_cost_center', 'is_group'],
            filters={'disabled': 0},
            order_by='name'
        )
        
        return {
            'cost_centers': cost_centers
        }
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), 'Get Cost Centers Error')
        frappe.throw(_('Error fetching cost centers: {0}').format(str(e)))


@frappe.whitelist()
def get_assets_by_cost_center(cost_center):
    """Get all assets for a specific cost center"""
    try:
        assets = frappe.get_all(
            'Asset',
            fields=[
                'name',           # Asset ID (e.g., ACC-ASS-2025-00795)
                'asset_name',     # Asset Name (e.g., "Laptop Dell XPS")
                'status',         # Status (e.g., "Submitted", "Draft", "Cancelled")
                'asset_category',
                'location',
                'cost_center',
                'company',
                'tooltrack_status',      # Custom field: Available, Loaned, In Repair, etc.
                'tooltrack_assigned_to', # Custom field: Employee assigned to
                'tooltrack_latitude',    # Custom field: GPS latitude
                'tooltrack_longitude'    # Custom field: GPS longitude
            ],
            filters={'cost_center': cost_center, 'docstatus': ['<', 2]},
            order_by='asset_name'
        )

        return {
            'assets': assets
        }
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), 'Get Assets By Cost Center Error')
        frappe.throw(_('Error fetching assets: {0}').format(str(e)))


# ============================================================================
# AUDITS
# ============================================================================

@frappe.whitelist()
def conduct_audit(cost_center, notes, photos, results):
    """Conduct an audit for a cost center - Updates asset custom fields"""
    try:
        import json
        from frappe.utils import now

        # Parse results if it's a string
        if isinstance(results, str):
            results = json.loads(results)

        # Parse photos if it's a string
        if isinstance(photos, str):
            photos = json.loads(photos)

        # Update each asset with audit information
        audit_date = now()
        for result in results:
            asset_name = result.get('asset')
            audit_status = result.get('status')  # 'Present' or 'Missing'

            # Update asset custom fields
            frappe.db.set_value('Asset', asset_name, {
                'tooltrack_last_audit_date': audit_date,
                'tooltrack_audit_notes': f"Audit on {audit_date}: {audit_status}. Notes: {notes}"
            })

            # If asset is missing, update status
            if audit_status == 'Missing':
                frappe.db.set_value('Asset', asset_name, 'tooltrack_status', 'Missing')

        frappe.db.commit()

        # Log the audit in a comment/note (using Comment doctype)
        audit_summary = f"Audit conducted for {cost_center}\n"
        audit_summary += f"Date: {audit_date}\n"
        audit_summary += f"Conducted by: {frappe.session.user}\n"
        audit_summary += f"Notes: {notes}\n"
        audit_summary += f"Results: {len(results)} assets audited\n"

        return {
            'success': True,
            'message': 'Audit conducted successfully',
            'audited_assets': len(results),
            'cost_center': cost_center
        }
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), 'Conduct Audit Error')
        frappe.throw(_('Error conducting audit: {0}').format(str(e)))


# ============================================================================
# ASSET LOANS
# ============================================================================

@frappe.whitelist()
def create_asset_loan(asset, employee, loan_date, expected_return_date, notes=None):
    """Create an asset loan"""
    try:
        # Create Asset Movement for loan
        movement = frappe.get_doc({
            'doctype': 'Asset Movement',
            'purpose': 'Issue',
            'transaction_date': loan_date,
            'company': frappe.get_value('Asset', asset, 'company'),
            'reference_doctype': 'Employee',
            'reference_name': employee
        })
        
        # Add asset to movement
        movement.append('assets', {
            'asset': asset,
            'source_location': frappe.get_value('Asset', asset, 'location'),
            'to_employee': employee
        })
        
        if notes:
            movement.purpose_description = notes
        
        movement.insert()
        movement.submit()
        frappe.db.commit()
        
        # Update custom fields
        frappe.db.set_value('Asset', asset, {
            'tooltrack_status': 'Loaned',
            'tooltrack_assigned_to': employee
        })
        
        return {
            'success': True,
            'movement_name': movement.name,
            'message': 'Asset loaned successfully'
        }
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), 'Create Asset Loan Error')
        frappe.throw(_('Error creating loan: {0}').format(str(e)))


# ============================================================================
# ASSET REPAIR
# ============================================================================

@frappe.whitelist()
def create_asset_repair(asset, failure_date, error_description, repair_cost=None, repair_status=None, completion_date=None):
    """Create an asset repair record"""
    try:
        repair_doc = frappe.get_doc({
            'doctype': 'Asset Repair',
            'asset': asset,
            'failure_date': failure_date,
            'error_description': error_description,
            'repair_cost': repair_cost or 0,
            'repair_status': repair_status or 'Pending',
            'completion_date': completion_date,
            'company': frappe.get_value('Asset', asset, 'company')
        })

        repair_doc.insert()
        frappe.db.commit()

        # Update asset status
        frappe.db.set_value('Asset', asset, 'tooltrack_status', 'In Repair')

        return {
            'success': True,
            'repair_name': repair_doc.name,
            'message': 'Asset repair created successfully'
        }
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), 'Create Asset Repair Error')
        frappe.throw(_('Error creating repair: {0}').format(str(e)))


# ============================================================================
# ASSET MOVEMENT
# ============================================================================

@frappe.whitelist()
def create_asset_movement(asset, purpose, transaction_date, company, due_date=None, source_location=None, target_location=None):
    """Create an asset movement"""
    try:
        movement = frappe.get_doc({
            'doctype': 'Asset Movement',
            'purpose': purpose,  # Transfer, Receipt, or Issue
            'transaction_date': transaction_date,
            'tooltrack_due_date': due_date or transaction_date,
            'company': company
        })

        # Add asset to movement
        movement.append('assets', {
            'asset': asset,
            'source_location': source_location,
            'target_location': target_location
        })

        movement.insert()
        movement.submit()
        frappe.db.commit()

        # Update asset location if target_location is provided
        if target_location:
            frappe.db.set_value('Asset', asset, 'location', target_location)

        return {
            'success': True,
            'movement_name': movement.name,
            'message': 'Asset movement created successfully'
        }
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), 'Create Asset Movement Error')
        frappe.throw(_('Error creating movement: {0}').format(str(e)))


# ============================================================================
# ASSET CAPITALIZATION
# ============================================================================

@frappe.whitelist()
def create_asset_capitalization(asset, capitalization_date, entry_type, target_asset=None, finance_book=None, cost_center=None):
    """Create an asset capitalization"""
    try:
        capitalization = frappe.get_doc({
            'doctype': 'Asset Capitalization',
            'entry_type': entry_type,  # Capitalization or Decapitalization
            'capitalization_date': capitalization_date,
            'target_asset': target_asset,
            'finance_book': finance_book,
            'cost_center': cost_center,
            'company': frappe.get_value('Asset', asset, 'company')
        })

        # Add asset item
        capitalization.append('asset_items', {
            'asset': asset,
            'asset_value': frappe.get_value('Asset', asset, 'value_after_depreciation') or 0
        })

        capitalization.insert()
        frappe.db.commit()

        return {
            'success': True,
            'capitalization_name': capitalization.name,
            'message': 'Asset capitalization created successfully'
        }
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), 'Create Asset Capitalization Error')
        frappe.throw(_('Error creating capitalization: {0}').format(str(e)))
