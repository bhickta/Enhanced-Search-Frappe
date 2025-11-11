import frappe
from frappe.model.document import Document
import meilisearch

class MeilisearchSettings(Document):
    
    @frappe.whitelist()
    def check_connection(self):
        """
        Whitelisted method to check the connection to the Meilisearch server.
        Called by the 'Check Connection' button on the client side.
        """
        if not self.meili_host_url or not self.get_password("meili_master_key"):
            frappe.throw("Meilisearch Host URL and Master Key are required.")

        try:
            # 1. Initialize the client
            client = meilisearch.Client(
                url=self.meili_host_url,
                api_key=self.get_password("meili_master_key")
            )
            
            # 2. Check the health endpoint
            health = client.health()
            
            if health.get("status") == "available":
                # 3. If healthy, get the version
                version_info = client.get_version()
                version = version_info.get('pkgVersion', 'N/A')
                
                # 4. Return a success message
                success_message = f"Success! Connected to Meilisearch v{version}."
                self.connection_status = success_message
                self.save() # Save the status to the DocType
                return success_message
            else:
                frappe.throw(f"Connected, but Meilisearch status is: {health.get('status')}")

        except Exception as e:
            # 5. If anything fails, throw an error
            frappe.log_error(f"Meilisearch Connection Check Failed: {e}", "Meilisearch")
            frappe.throw(f"Connection Failed: {e}")