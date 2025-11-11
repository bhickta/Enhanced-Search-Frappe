frappe.ui.form.on("Meilisearch Settings", {
    
    // This function is tied to the button's fieldname: "check_connection"
    check_connection: function(frm) {
        
        // 1. Update the status field immediately
        frm.set_value("connection_status", "Attempting to connect...");
        
        // 2. Call the Python method "check_connection"
        frm.call("check_connection")
            .then(r => {
                // 3. This block runs on SUCCESS
                // 'r.message' contains the string returned from Python
                if (r.message) {
                    frm.set_value("connection_status", r.message);
                    frappe.show_alert({
                        message: __("Connection Successful"),
                        indicator: "green"
                    });
                }
            })
            .fail(() => {
                // 4. This block runs on FAILURE (if Python throws an error)
                // The error pop-up is shown automatically by frm.call
                frm.set_value("connection_status", "Connection Failed. See error pop-up for details.");
            });
    }
});