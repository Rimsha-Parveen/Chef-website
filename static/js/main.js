// Simple fade animation
document.addEventListener("DOMContentLoaded", () => {
    document.body.style.opacity = 0;
    setTimeout(() => {
        document.body.style.transition = "0.5s";
        document.body.style.opacity = 1;
    }, 50);
    
    // Initialize testimonials slider
    initTestimonialsSlider();
});

// ================================ TESTIMONIALS SLIDER ===================================
let currentIndex = 0;
let slider, slides, dotsContainer, dots;

function initTestimonialsSlider() {
    slider = document.getElementById("slider");
    slides = document.querySelectorAll(".slide");
    dotsContainer = document.getElementById("dots");
    
    if (!slider || !slides.length || !dotsContainer) {
        return; // Exit if elements don't exist
    }
    
    // Clear existing dots
    dotsContainer.innerHTML = '';
    
    // Create dots dynamically
    slides.forEach((_, index) => {
        const dot = document.createElement("div");
        dot.classList.add("dot");
        if (index === 0) dot.classList.add("active");
        dot.onclick = () => goToSlide(index);
        dotsContainer.appendChild(dot);
    });
    
    dots = document.querySelectorAll(".dot");
    
    // Initialize slider
    updateSlider();
    
    // Auto-play slider
    setInterval(() => {
        nextSlide();
    }, 5000);
}

function updateSlider() {
    if (!slider || !slides.length) return;
    
    slider.style.transform = `translateX(-${currentIndex * 100}%)`;

    if (dots && dots.length > 0) {
        dots.forEach(d => d.classList.remove("active"));
        if (dots[currentIndex]) {
            dots[currentIndex].classList.add("active");
        }
    }
}

function nextSlide() {
    if (!slides || slides.length === 0) return;
    currentIndex = (currentIndex + 1) % slides.length;
    updateSlider();
}

function prevSlide() {
    if (!slides || slides.length === 0) return;
    currentIndex = (currentIndex - 1 + slides.length) % slides.length;
    updateSlider();
}

function goToSlide(index) {
    if (!slides || slides.length === 0) return;
    if (index >= 0 && index < slides.length) {
        currentIndex = index;
        updateSlider();
    }
}

// Make functions globally available
window.nextSlide = nextSlide;
window.prevSlide = prevSlide;
window.goToSlide = goToSlide;

// ================================ CART SIDEBAR ===================================
function toggleCartSidebar() {
    const sidebar = document.getElementById('cart-sidebar');
    if (sidebar) {
        sidebar.classList.toggle('active');
        if (sidebar.classList.contains('active')) {
            loadCartSidebar();
        }
    }
}

function loadCartSidebar() {
    const cartBody = document.getElementById('cart-sidebar-body');
    const cartFooter = document.getElementById('cart-sidebar-footer');
    
    if (!cartBody) return;
    
    cartBody.innerHTML = '<div class="cart-loading">Loading...</div>';
    
    fetch('/cart-data')
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                renderCartSidebar(data.cart_items, data.total);
                updateCartCount(data.cart_count);
            } else {
                cartBody.innerHTML = `
                    <div class="cart-sidebar-empty">
                        <i class="fas fa-shopping-cart"></i>
                        <p>Your cart is empty!</p>
                        <a href="/#menu" class="cta-button" style="margin-top: 1rem; display: inline-block;">Browse Menu</a>
                    </div>
                `;
                cartFooter.style.display = 'none';
            }
        })
        .catch(error => {
            console.error('Error loading cart:', error);
            cartBody.innerHTML = '<div class="cart-sidebar-empty"><p>Error loading cart. Please try again.</p></div>';
        });
}

function renderCartSidebar(cartItems, total) {
    const cartBody = document.getElementById('cart-sidebar-body');
    const cartFooter = document.getElementById('cart-sidebar-footer');
    
    if (!cartItems || cartItems.length === 0) {
        if (cartBody) {
            cartBody.innerHTML = `
                <div class="cart-sidebar-empty">
                    <i class="fas fa-shopping-cart"></i>
                    <p>Your cart is empty!</p>
                    <a href="/#menu" class="cta-button" style="margin-top: 1rem; display: inline-block;">Browse Menu</a>
                </div>
            `;
        }
        if (cartFooter) {
            cartFooter.style.display = 'none';
        }
        return;
    }
    
    if (cartFooter) {
        cartFooter.style.display = 'block';
        const totalPriceEl = document.getElementById('cart-total-price');
        if (totalPriceEl) {
            totalPriceEl.textContent = `Rs ${parseFloat(total).toFixed(2)}`;
        }
    }
    
    if (cartBody) {
        cartBody.innerHTML = cartItems.map(item => `
            <div class="cart-sidebar-item">
                <img src="/static/uploads/${item.image || 'placeholder.png'}" 
                     alt="${item.name}" 
                     class="cart-sidebar-item-image"
                     onerror="this.src='/static/images/placeholder.png'">
                <div class="cart-sidebar-item-details">
                    <h4>${item.name}</h4>
                    <p>Rs ${parseFloat(item.price).toFixed(2)} each</p>
                    <div class="cart-sidebar-item-quantity">
                        <button class="cart-sidebar-qty-btn" onclick="updateCartQuantity(${item.id}, ${parseInt(item.quantity) - 1})">-</button>
                        <span class="cart-sidebar-qty-value">${item.quantity}</span>
                        <button class="cart-sidebar-qty-btn" onclick="updateCartQuantity(${item.id}, ${parseInt(item.quantity) + 1})">+</button>
                    </div>
                    <div class="cart-sidebar-item-remove">
                        <button class="cart-sidebar-remove-btn" onclick="removeFromCart(${item.id})">
                            <i class="fas fa-trash"></i> Remove
                        </button>
                    </div>
                </div>
            </div>
        `).join('');
    }
}

function updateCartQuantity(cartId, newQuantity) {
    if (newQuantity < 1) {
        removeFromCart(cartId);
        return;
    }
    
    const formData = new URLSearchParams();
    formData.append('cart_id', cartId);
    formData.append('quantity', newQuantity);
    
    fetch('/update-cart', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
            'X-Requested-With': 'XMLHttpRequest'
        },
        body: formData.toString()
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            renderCartSidebar(data.cart_items || [], data.total || 0);
            updateCartCount(data.cart_count || 0);
        } else {
            showNotification('Error updating cart quantity', 'error');
        }
    })
    .catch(error => {
        console.error('Error updating cart:', error);
        showNotification('Error updating cart. Please try again.', 'error');
    });
}

function removeFromCart(cartId) {
    fetch(`/remove-from-cart/${cartId}`, {
        method: 'GET'
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            renderCartSidebar(data.cart_items, data.total);
            updateCartCount(data.cart_count);
            showNotification('Item removed from cart', 'success');
        }
    })
    .catch(error => {
        console.error('Error removing from cart:', error);
        showNotification('Error removing item. Please try again.', 'error');
    });
}

function updateCartCount(count) {
    const cartCountEl = document.getElementById('cart-count');
    if (cartCountEl) {
        cartCountEl.textContent = count || 0;
    }
    
    // If count is not provided, fetch it
    if (count === undefined || count === null) {
        fetch('/cart-data')
            .then(response => response.json())
            .then(data => {
                if (data.cart_count !== undefined) {
                    const cartCountEl = document.getElementById('cart-count');
                    if (cartCountEl) {
                        cartCountEl.textContent = data.cart_count || 0;
                    }
                }
            })
            .catch(error => console.error('Error fetching cart count:', error));
    }
}

// ================================ ADD TO CART (NEW VERSION) ===================================
function addToCart(dishId, quantity = 1) {
    const formData = new URLSearchParams();
    formData.append('dish_id', dishId);
    formData.append('quantity', quantity);
    
    fetch('/add-to-cart', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
            'X-Requested-With': 'XMLHttpRequest'
        },
        body: formData.toString()
    })
    .then(response => {
        const contentType = response.headers.get("content-type");
        if (contentType && contentType.includes("application/json")) {
            return response.json();
        } else {
            // If not JSON, fetch cart data separately
            return fetch('/cart-data').then(r => r.json());
        }
    })
    .then(data => {
        if (data && data.success !== undefined && data.success) {
            updateCartCount(data.cart_count || 0);
            toggleCartSidebar();
            showNotification('Item added to cart!', 'success');
        } else if (data && data.cart_count !== undefined) {
            updateCartCount(data.cart_count);
            toggleCartSidebar();
            showNotification('Item added to cart!', 'success');
        } else {
            // Fallback: reload cart data
            setTimeout(() => {
                loadCartSidebar();
                fetch('/cart-data')
                    .then(r => r.json())
                    .then(cartData => {
                        if (cartData.cart_count !== undefined) {
                            updateCartCount(cartData.cart_count);
                        }
                    });
            }, 100);
            toggleCartSidebar();
            showNotification('Item added to cart!', 'success');
        }
    })
    .catch(error => {
        console.error('Error:', error);
        showNotification('An error occurred. Please try again.', 'error');
    });
}

// ================================ NOTIFICATION ===================================
function showNotification(message, type = 'success') {
    const notification = document.createElement('div');
    notification.className = `notification notification-${type}`;
    notification.innerHTML = `
        <i class="fas fa-${type === 'success' ? 'check-circle' : 'exclamation-circle'}"></i>
        <span>${message}</span>
    `;
    document.body.appendChild(notification);
    
    setTimeout(() => {
        notification.classList.add('show');
    }, 10);
    
    setTimeout(() => {
        notification.classList.remove('show');
        setTimeout(() => notification.remove(), 300);
    }, 3000);
}

// ================================ FOOD CAROUSEL ===================================
let carouselIndex = 0;

function initFoodCarousel() {
    const track = document.querySelector('.food-carousel-track');
    const items = document.querySelectorAll('.food-carousel-item');
    const dots = document.querySelectorAll('.food-carousel-dot');
    
    if (!track || items.length === 0) return;
    
    function updateCarousel() {
        const itemWidth = items[0].offsetWidth + 24; // 24px for gap
        track.style.transform = `translateX(-${carouselIndex * itemWidth}px)`;
        
        dots.forEach((dot, index) => {
            dot.classList.toggle('active', index === carouselIndex);
        });
    }
    
    // Auto-play carousel
    setInterval(() => {
        carouselIndex = (carouselIndex + 1) % Math.max(1, items.length - 2);
        updateCarousel();
    }, 4000);
    
    // Navigation buttons
    const prevBtn = document.querySelector('.food-carousel-btn.prev');
    const nextBtn = document.querySelector('.food-carousel-btn.next');
    
    if (prevBtn) {
        prevBtn.addEventListener('click', () => {
            carouselIndex = Math.max(0, carouselIndex - 1);
            updateCarousel();
        });
    }
    
    if (nextBtn) {
        nextBtn.addEventListener('click', () => {
            carouselIndex = Math.min(items.length - 3, carouselIndex + 1);
            updateCarousel();
        });
    }
    
    // Dot navigation
    dots.forEach((dot, index) => {
        dot.addEventListener('click', () => {
            carouselIndex = index;
            updateCarousel();
        });
    });
    
    updateCarousel();
}

// Make functions globally available
window.toggleCartSidebar = toggleCartSidebar;
window.addToCart = addToCart;
window.updateCartQuantity = updateCartQuantity;
window.removeFromCart = removeFromCart;
window.updateCartCount = updateCartCount;

// Initialize on page load
document.addEventListener('DOMContentLoaded', () => {
    initFoodCarousel();
    
    // Close cart sidebar when clicking overlay or outside
    const overlay = document.querySelector('.cart-sidebar-overlay');
    const sidebar = document.getElementById('cart-sidebar');
    const sidebarContent = document.querySelector('.cart-sidebar-content');
    
    if (overlay) {
        overlay.addEventListener('click', toggleCartSidebar);
    }
    
    // Close cart when clicking outside (on the sidebar container but not on content)
    if (sidebar) {
        sidebar.addEventListener('click', (e) => {
            // If click is on the sidebar itself (not on content), close it
            if (e.target === sidebar || e.target === overlay) {
                toggleCartSidebar();
            }
        });
    }
    
    // Prevent clicks inside cart content from closing the cart
    if (sidebarContent) {
        sidebarContent.addEventListener('click', (e) => {
            e.stopPropagation();
        });
    }
    
    // Close cart on Escape key
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && sidebar && sidebar.classList.contains('active')) {
            toggleCartSidebar();
        }
    });
    
    // Initialize slider if it exists
    if (slider && slides.length > 0) {
        updateSlider();
    }
});

