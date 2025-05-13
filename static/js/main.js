// main.js - Common JavaScript functions for the application

document.addEventListener('DOMContentLoaded', function() {
    // Initialize tooltips
    var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    var tooltipList = tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });

    // Initialize popovers
    var popoverTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="popover"]'));
    var popoverList = popoverTriggerList.map(function (popoverTriggerEl) {
        return new bootstrap.Popover(popoverTriggerEl);
    });
    
    // Handle "Open in Folder" links
    document.querySelectorAll('a[href^="file://"]').forEach(function(link) {
        link.addEventListener('click', function(e) {
            e.preventDefault();
            
            // Show a copy dialog instead since browsers can't open file:// links directly
            const filePath = this.getAttribute('href').substring(7);
            
            // Create a temporary input element to copy the path
            const tempInput = document.createElement('input');
            tempInput.value = filePath;
            document.body.appendChild(tempInput);
            tempInput.select();
            document.execCommand('copy');
            document.body.removeChild(tempInput);
            
            // Create custom alert using Bootstrap
            const alertHtml = `
                <div class="alert alert-success alert-dismissible fade show" role="alert">
                    <strong>Path copied to clipboard!</strong> 
                    Paste this in your file explorer to find the file.
                    <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
                </div>
            `;
            
            const alertPlaceholder = document.createElement('div');
            alertPlaceholder.innerHTML = alertHtml;
            
            // Find the closest card and insert alert before it
            const cardElement = this.closest('.card');
            if (cardElement) {
                cardElement.parentNode.insertBefore(alertPlaceholder.firstChild, cardElement);
            } else {
                // Fallback to body
                document.body.insertBefore(alertPlaceholder.firstChild, document.body.firstChild);
            }
        });
    });
});
