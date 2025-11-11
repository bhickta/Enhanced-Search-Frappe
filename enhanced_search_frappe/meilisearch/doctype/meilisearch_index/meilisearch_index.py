import frappe
from frappe.model.document import Document
from enhanced_search_frappe.api.events import get_meili_client, serialize_document
from frappe.utils import slug

class MeilisearchIndex(Document):
    
    @frappe.whitelist()
    def push_index_settings(self):
        client = get_meili_client()
        if not client:
            return frappe.throw("Meilisearch server not configured.")

        try:
            index_uid = slug(self.doctype_to_index)
            index = client.index(index_uid)
            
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
        from enhanced_search_frappe.meilisearch.doctype.meilisearch_index.meilisearch_index import queue_reindex
        queue_reindex(self.name, self.doctype_to_index)
        frappe.msgprint("Re-indexing job has been enqueued. This may take some time.")

    @frappe.whitelist()
    def clear_all_documents(self):
        client = get_meili_client()
        if not client:
            return frappe.throw("Meilisearch server not configured.")
        
        try:
            index_uid = slug(self.doctype_to_index)
            index = client.index(index_uid)
            task = index.delete_all_documents()
            frappe.msgprint(f"Clear all documents job enqueued. Task ID: {task.task_uid}")
        
        except Exception as e:
            frappe.log_error(f"Meilisearch Clear Failed: {e}", "Meilisearch")
            frappe.throw(f"Error: {e}")


def queue_reindex(config_name, doctype):
    config = frappe.get_doc("Meilisearch Index", config_name)
    client = get_meili_client()
    if not client:
        return

    try:
        index_uid = slug(doctype)
        index = client.index(index_uid)

        fieldnames = [field.field_name for field in config.index_fields]
        
        if config.primary_key not in fieldnames:
            fieldnames.append(config.primary_key)
        
        if "name" not in fieldnames:
            fieldnames.append("name")

        documents_to_index = []
        
        for doc_dict in frappe.get_list(doctype, fields=fieldnames):
            doc_obj = frappe._dict(doc_dict)
            doc_obj.doctype = doctype
            
            serialized_doc = serialize_document(doc_obj, config)
            documents_to_index.append(serialized_doc)
            
            if len(documents_to_index) >= 1000:
                index.add_documents(documents_to_index, primary_key=config.primary_key)
                documents_to_index = []
                frappe.db.commit()

        if documents_to_index:
            index.add_documents(documents_to_index, primary_key=config.primary_key)
        
        frappe.log(f"Meilisearch Re-index Job Completed for {doctype}")
            
    except Exception as e:
        frappe.log_error(f"Meilisearch Re-index Job Failed: {e}", "Meilisearch")