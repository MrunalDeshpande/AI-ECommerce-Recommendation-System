/* ==========================================================================
   AI-Based E-Commerce Product Recommendation System - Recommendation Scripts
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
    // 1. Asynchronous Cart Operations
    const addToCartBtns = document.querySelectorAll('.add-to-cart-btn');
    addToCartBtns.forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            const productId = btn.getAttribute('data-product-id');
            const qtyInput = document.getElementById('quantity-input');
            const quantity = qtyInput ? parseInt(qtyInput.value) : 1;
            
            fetch('/cart/add', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ product_id: productId, quantity: quantity })
            })
            .then(res => res.json())
            .then(data => {
                if (data.success) {
                    showToast(data.message, 'success');
                    // Update Cart badge if present
                    const badge = document.querySelector('.cart-badge');
                    if (badge) {
                        badge.textContent = data.cart_count;
                        badge.classList.remove('d-none');
                    }
                } else {
                    showToast(data.message || 'Failed to add item to cart.', 'error');
                }
            })
            .catch(err => {
                console.error('Cart Error:', err);
                showToast('Error connecting to the shopping cart.', 'error');
            });
        });
    });

    // 2. Asynchronous Wishlist Operations
    const wishlistBtns = document.querySelectorAll('.wishlist-toggle-btn');
    wishlistBtns.forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            const productId = btn.getAttribute('data-product-id');
            
            fetch('/wishlist/toggle', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ product_id: productId })
            })
            .then(res => res.json())
            .then(data => {
                if (data.success) {
                    showToast(data.message, 'success');
                    // Toggle wishlist icon styling
                    const icon = btn.querySelector('i');
                    if (icon) {
                        if (data.added) {
                            icon.className = 'fas fa-heart text-danger';
                        } else {
                            icon.className = 'far fa-heart';
                            // If we are on wishlist page, remove the parent card
                            if (window.location.pathname === '/wishlist') {
                                const cardCol = btn.closest('.wishlist-item-col');
                                if (cardCol) {
                                    cardCol.style.opacity = '0';
                                    setTimeout(() => {
                                        cardCol.remove();
                                        // If wishlist is empty, refresh page to show empty state
                                        const remaining = document.querySelectorAll('.wishlist-item-col');
                                        if (remaining.length === 0) {
                                            window.location.reload();
                                        }
                                    }, 400);
                                }
                            }
                        }
                    }
                } else {
                    showToast(data.message || 'Please log in to manage your wishlist.', 'warning');
                }
            })
            .catch(err => {
                console.error('Wishlist Error:', err);
                showToast('Error connecting to the wishlist.', 'error');
            });
        });
    });

    // 3. Dynamic Interactive Rating System (Stars selection)
    const starRatingGroup = document.querySelector('.rating-stars-input');
    if (starRatingGroup) {
        const stars = starRatingGroup.querySelectorAll('i');
        const ratingValueInput = document.getElementById('selected-rating-val');
        
        stars.forEach(star => {
            star.addEventListener('mouseover', () => {
                const hoverVal = parseInt(star.getAttribute('data-val'));
                highlightStars(stars, hoverVal);
            });
            
            star.addEventListener('mouseout', () => {
                const selectedVal = parseInt(ratingValueInput.value) || 0;
                highlightStars(stars, selectedVal);
            });
            
            star.addEventListener('click', () => {
                const clickedVal = parseInt(star.getAttribute('data-val'));
                ratingValueInput.value = clickedVal;
                highlightStars(stars, clickedVal);
            });
        });
    }

    function highlightStars(stars, val) {
        stars.forEach(star => {
            const starVal = parseInt(star.getAttribute('data-val'));
            if (starVal <= val) {
                star.className = 'fas fa-star text-warning';
            } else {
                star.className = 'far fa-star text-secondary';
            }
        });
    }
});
