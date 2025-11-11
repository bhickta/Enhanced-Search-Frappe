import frappe
import meilisearch
from frappe.utils import get_url

# --- HELPER FUNCTIONS ---

def get_meili_client():
    """Returns an initialized Meilisearch client instance."""
    settings = frappe.get_cached_doc("Meilisearch Settings")
    if not settings.meili_host_url or not settings.meili_master_key:
        frappe.log_error("Meilisearch Settings are missing.", "Meilisearch")
        return None
    
    return meilisearch.Client(
        url=settings.meili_host_url,
        api_key=settings.get_password("meili_master_key")
    )

def get_index_config(doctype_name):
    """
    Checks if a 'Meilisearch Index' config doc exists and is enabled
    for the given doctype. Returns the config doc if found.
    """
    # Use cache for performance
    config = frappe.get_cached_doc("Meilisearch Index", {
        "doctype_to_index": doctype_name,
        "enabled": 1
    })
    
    if config:
        return config
    return None

def serialize_document(doc, config):
    """
    Serializes a Frappe doc into a dictionary based on the
    fields defined in the 'Meilisearch Index' config.
    """
    doc_for_meili = {}
    
    # Add all fields defined in the child table
    for field in config.index_fields:
        doc_for_meili[field.field_name] = doc.get(field.field_name)
    
    # Add the primary key (e.g., 'name')
    pk = config.primary_key or "name"
    if pk not in doc_for_meili:
        doc_for_meili[pk] = doc.get(pk)
        
    # Add doctype and site_url for reference
    doc_for_meili["doctype"] = doc.doctype
    # Use doc.name here, as doc.get_url() might not exist on a dict-like object
    doc_for_meili["site_url"] = get_url(f"/app/{frappe.utils.slug(doc.doctype)}/{doc.name}") 
    
    return doc_for_meili

# --- GLOBAL HOOKS ---

def global_sync(doc, method):
    """
    Called via '*' hooks (after_insert, on_update).
    Checks if the doctype should be synced and, if so, sends it.
    """
    # 1. Check if we have an enabled config for this DocType
    config = get_index_config(doc.doctype)
    if not config:
        return # No config found, so we do nothing

    # 2. Get the client
    client = get_meili_client()
    if not client:
        return

    try:
        # 3. Serialize the document based on the config
        doc_for_meili = serialize_document(doc, config)
        
        # 4. Get the index and add the document
        index = client.index(doc.doctype)
        index.add_documents([doc_for_meili], primary_key=config.primary_key)
        
        frappe.log(f"Synced to Meilisearch: {doc.doctype} {doc.name}", "Meilisearch")

    except Exception as e:
        frappe.log_error(f"Meilisearch Sync Failed: {e}", "Meilisearch")

def global_delete(doc, method):
    """
    Called via '*' hook (on_trash).
    Deletes a document from the Meilisearch index.
    """
    # 1. Check if we have a config (no need to check 'enabled' for deletion)
    config = frappe.get_cached_doc("Meilisearch Index", {"doctype_to_index": doc.doctype})
    if not config:
        return # No config, nothing to delete

    # 2. Get the client
    client = get_meili_client()
    if not client:
        return

    try:
        # 3. Get the index and delete the document
        index = client.index(doc.doctype)
        # Use the primary key from config, default to 'name'
        pk = config.primary_key or "name"
        index.delete_document(doc.get(pk))
        
        frappe.log(f"Deleted from Meilisearch: {doc.doctype} {doc.name}", "Meilisearch")

    except Exception as e:
        frappe.log_error(f"Meilisearch Delete Failed: {e}", "Meilisearch")