/* ==========================================================================
   AI-Based E-Commerce Product Recommendation System - Global Scripts
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
    // 1. Hide Loader
    const loader = document.querySelector('.loader-wrapper');
    if (loader) {
        window.addEventListener('load', () => {
            loader.style.opacity = '0';
            setTimeout(() => {
                loader.style.display = 'none';
            }, 500);
        });
        
        // Safety timeout to ensure loader disappears even if load event delays
        setTimeout(() => {
            if (loader.style.display !== 'none') {
                loader.style.opacity = '0';
                setTimeout(() => { loader.style.display = 'none'; }, 500);
            }
        }, 2000);
    }

    // 2. Dark Mode Toggle
    const themeToggleBtn = document.getElementById('theme-toggle');
    const currentTheme = localStorage.getItem('theme') || 'light';
    
    // Set initial theme
    document.documentElement.setAttribute('data-theme', currentTheme);
    updateThemeIcon(currentTheme);
    
    if (themeToggleBtn) {
        themeToggleBtn.addEventListener('click', () => {
            let theme = document.documentElement.getAttribute('data-theme');
            let newTheme = theme === 'dark' ? 'light' : 'dark';
            
            document.documentElement.setAttribute('data-theme', newTheme);
            localStorage.setItem('theme', newTheme);
            updateThemeIcon(newTheme);
            showToast(`Theme switched to ${newTheme} mode!`, 'info');
        });
    }

    function updateThemeIcon(theme) {
        const icon = document.querySelector('#theme-toggle i');
        if (icon) {
            if (theme === 'dark') {
                icon.className = 'fas fa-sun text-warning';
            } else {
                icon.className = 'fas fa-moon text-primary';
            }
        }
    }
});

// 3. Global Toast Notification System
function showToast(message, type = 'success') {
    let container = document.querySelector('.toast-container');
    if (!container) {
        container = document.createElement('div');
        container.className = 'toast-container';
        document.body.appendChild(container);
    }
    
    const toast = document.createElement('div');
    toast.className = `custom-toast animated-fade-in`;
    
    let iconClass = 'fas fa-check-circle text-success';
    if (type === 'danger' || type === 'error') {
        iconClass = 'fas fa-times-circle text-danger';
    } else if (type === 'info') {
        iconClass = 'fas fa-info-circle text-info';
    } else if (type === 'warning') {
        iconClass = 'fas fa-exclamation-circle text-warning';
    }
    
    toast.innerHTML = `
        <i class="${iconClass}" style="font-size: 1.25rem;"></i>
        <div class="toast-body-text" style="font-size: 0.9rem; font-weight: 500; color: var(--text-primary);">${message}</div>
    `;
    
    container.appendChild(toast);
    
    // Trigger animation
    setTimeout(() => {
        toast.classList.add('show');
    }, 10);
    
    // Auto-remove toast
    setTimeout(() => {
        toast.classList.remove('show');
        setTimeout(() => {
            toast.remove();
        }, 400);
    }, 3500);
}
