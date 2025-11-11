import frappe
from frappe.model.document import Document
# Import the helper functions from your events.py
from enhanced_search_frappe.api.events import get_meili_client, serialize_document

class MeilisearchIndex(Document):
    
    @frappe.whitelist()
    def push_index_settings(self):
        """
        Pushes the defined settings (filterable, sortable) to Meilisearch.
        """
        client = get_meili_client()
        if not client:
            return frappe.throw("Meilisearch server not configured.")

        try:
            index = client.index(self.doctype_to_index)
            
            settings = {}
            if self.filterable_attributes:
                settings["filterableAttributes"] = [x.strip() for x in self.filterable_attributes.split(',')]
            
            if self.sortable_attributes:
                settings["sortableAttributes"] = [x.strip() for x in self.sortable_attributes.split(',')]
            
            if not settings:
                frappe.msgprint("No settings to push.")
                return
                
            task = index.update_settings(settings)
            frappe.msgprint(f"Index settings update enqueued. Task ID: {task.task_uid}")
        
        except Exception as e:
            frappe.log_error(f"Meilisearch Settings Push Failed: {e}", "Meilisearch")
            frappe.throw(f"Error: {e}")

    @frappe.whitelist()
    def re_index_all_documents(self):
        """
        Enqueues a background job to re-index all documents for this DocType.
        """
        # This is a long-running task, so we enqueue it.
        frappe.enqueue(
            "meilisearch_integration.doctype.meilisearch_index.meilisearch_index.queue_reindex",
            queue="long",
            timeout=1800, # 30 mins
            config_name=self.name,
            doctype=self.doctype_to_index
        )
        frappe.msgprint("Re-indexing job has been enqueued. This may take some time.")

    @frappe.whitelist()
    def clear_all_documents(self):
        """
        Deletes ALL documents from the Meilisearch index for this DocType.
        """
        client = get_meili_client()
        if not client:
            return frappe.throw("Meilisearch server not configured.")
        
        try:
            index = client.index(self.doctype_to_index)
            task = index.delete_all_documents()
            frappe.msgprint(f"Clear all documents job enqueued. Task ID: {task.task_uid}")
        
        except Exception as e:
            frappe.log_error(f"Meilisearch Clear Failed: {e}", "Meilisearch")
            frappe.throw(f"Error: {e}")

# --- Background Job for Re-indexing ---
# This part MUST be outside the class

def queue_reindex(config_name, doctype):
    """
    This function runs in the background worker.
    """
    # Use frappe.get_doc, not get_cached_doc, to ensure we have the latest config
    config = frappe.get_doc("Meilisearch Index", config_name)
    client = get_meili_client()
    if not client:
        return

    try:
        index = client.index(doctype)
        index.update_settings({"primaryKey": config.primary_key or "name"})

        # Get all fields needed for serialization
        fieldnames = [field.field_name for field in config.index_fields]
        # Also include the primary key in the database fetch
        if config.primary_key not in fieldnames:
            fieldnames.append(config.primary_key)
        # Also include 'name' for the doc object
        if "name" not in fieldnames:
            fieldnames.append("name")

        documents_to_index = []
        # Get all documents for the doctype
        for doc_dict in frappe.get_list(doctype, fields=fieldnames, as_dict=True):
            # Create a "fake" doc object for the serializer
            # The serializer needs .get(), .doctype, and .name
            doc_obj = frappe._dict(doc_dict)
            doc_obj.doctype = doctype
            
            # Serialize
            serialized_doc = serialize_document(doc_obj, config)
            documents_to_index.append(serialized_doc)
            
            # Add to Meilisearch in batches of 1000
            if len(documents_to_index) >= 1000:
                index.add_documents(documents_to_index, primary_key=config.primary_key)
                documents_to_index = []
                frappe.db.commit() # Commit to avoid long-running transaction issues

        # Add any remaining documents
        if documents_to_index:
            index.add_documents(documents_to_index, primary_key=config.primary_key)
        
        frappe.log(f"Meilisearch Re-index Job Completed for {doctype}", "Meilisearch")
            
    except Exception as e:
        frappe.log_error(f"Meilisearch Re-index Job Failed: {e}", "Meilisearch")