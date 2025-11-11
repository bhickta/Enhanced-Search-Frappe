// Copyright (c) 2025, Nishant Bhickta and contributors
// For license information, please see license.txt

frappe.ui.form.on("Meilisearch Index", {
    refresh(frm) {
        // This 'if' block prevents buttons from showing on a brand new, unsaved document
        if (!frm.doc.__islocal) {

            // Button 1: Push Index Settings
            frm.add_custom_button(__("Push Index Settings"), () => {
                // Calls the Python method "push_index_settings"
                frm.call("push_index_settings")
                   .then(r => {
                       // Shows a success pop-up
                       frappe.show_alert({message: "Settings push enqueued!", indicator: "green"});
                   });
            });

            // Button 2: Re-index All Documents
            frm.add_custom_button(__("Re-index All Documents"), () => {
                // Asks for confirmation first
                frappe.confirm(
                    "This will read all documents from the database and send them to Meilisearch. Continue?",
                    () => {
                        // If confirmed, calls the Python method "re_index_all_documents"
                        frm.call("re_index_all_documents")
                           .then(r => {
                               frappe.show_alert({message: "Re-indexing enqueued!", indicator: "green"});
                           });
                    }
                );
            });

            // Button 3: Clear All Documents
            frm.add_custom_button(__("Clear All Documents from Index"), () => {
                // Asks for a very serious confirmation
                frappe.confirm(
                    "This will DELETE ALL data from this index in Meilisearch. This cannot be undone. Continue?",
                    () => {
                        // If confirmed, calls the Python method "clear_all_documents"
                        frm.call("clear_all_documents")
                           .then(r => {
                               frappe.show_alert({message: "Clear index job enqueued!", indicator: "red"});
                           });
                    }
                );
            });
        }
    }
});