/* ==========================================================================
   AI-Based E-Commerce Product Recommendation System - Live Search
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
    const searchInput = document.getElementById('search-input');
    const searchForm = document.getElementById('search-form');
    
    if (searchInput) {
        // Create suggestion dropdown container and append below searchInput parent
        const suggestionBox = document.createElement('div');
        suggestionBox.className = 'autocomplete-suggestions d-none';
        searchInput.parentNode.appendChild(suggestionBox);
        
        let debounceTimer;
        
        searchInput.addEventListener('input', () => {
            clearTimeout(debounceTimer);
            const query = searchInput.value.trim();
            
            if (query.length < 2) {
                suggestionBox.classList.add('d-none');
                return;
            }
            
            // Debounce API requests by 250ms
            debounceTimer = setTimeout(() => {
                fetch(`/api/suggest?q=${encodeURIComponent(query)}`)
                    .then(response => response.json())
                    .then(data => {
                        suggestionBox.innerHTML = '';
                        
                        if (data.length === 0) {
                            suggestionBox.classList.add('d-none');
                            return;
                        }
                        
                        data.forEach(item => {
                            const suggestion = document.createElement('div');
                            suggestion.className = 'autocomplete-suggestion d-flex justify-content-between align-items-center';
                            
                            let discountText = item.discount > 0 ? ` <span class="badge bg-danger ms-1">${item.discount}% OFF</span>` : '';
                            
                            suggestion.innerHTML = `
                                <div>
                                    <strong style="color: var(--text-primary); font-size: 0.95rem;">${item.name}</strong>
                                    <div style="font-size: 0.75rem; color: var(--text-light);">${item.category} | ${item.brand}</div>
                                </div>
                                <div class="text-end">
                                    <strong class="text-indigo" style="color: var(--primary-color);">${item.price_formatted}</strong>
                                    ${discountText}
                                </div>
                            `;
                            
                            suggestion.addEventListener('click', () => {
                                window.location.href = `/product/${item.id}`;
                            });
                            
                            suggestionBox.appendChild(suggestion);
                        });
                        
                        suggestionBox.classList.remove('d-none');
                    })
                    .catch(err => {
                        console.error('Error fetching search suggestions:', err);
                    });
            }, 250);
        });
        
        // Hide autocomplete when clicking outside
        document.addEventListener('click', (e) => {
            if (!searchInput.contains(e.target) && !suggestionBox.contains(e.target)) {
                suggestionBox.classList.add('d-none');
            }
        });
        
        // Show suggestions again if field is focused and not empty
        searchInput.addEventListener('focus', () => {
            if (searchInput.value.trim().length >= 2 && suggestionBox.children.length > 0) {
                suggestionBox.classList.remove('d-none');
            }
        });
    }
});
