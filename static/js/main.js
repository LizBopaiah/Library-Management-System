/* 
   ========================================================================
   LIBRARY MANAGEMENT SYSTEM - GLOBAL JAVASCRIPT FILE (CORE UTILITIES)
   Provides: Authentication state, dynamic headers, dark mode, toast alerts.
   ========================================================================
*/

// Set Host Base URL (blank since we're using same-origin router)
const API_BASE = "";

// Global Session Variables
let currentUser = null;

// Toast Notifications Helper
function showToast(message, type = "info") {
    // Create toast container if not already exists
    let container = document.querySelector(".toast-container");
    if (!container) {
        container = document.createElement("div");
        container.className = "toast-container";
        document.body.appendChild(container);
    }
    
    const toast = document.createElement("div");
    toast.className = `toast ${type}`;
    
    let icon = "💡";
    if (type === "success") icon = "✨";
    if (type === "error") icon = "⚠️";
    
    toast.innerHTML = `
        <span style="font-size: 1.25rem;">${icon}</span>
        <span class="toast-message">${message}</span>
    `;
    
    container.appendChild(toast);
    
    // Automatically fade out after 4 seconds
    setTimeout(() => {
        toast.style.opacity = "0";
        toast.style.transform = "translateY(20px)";
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

// Fetch Wrapper with Session Headers
async function apiFetch(url, options = {}) {
    const token = localStorage.getItem("token") || getCookie("token");
    
    // Insert Authentication header if token exists
    if (token) {
        options.headers = {
            ...options.headers,
            "Authorization": `Bearer ${token}`
        };
    }
    
    try {
        const response = await fetch(url, options);
        
        // Handle unauthorized token expiries
        if (response.status === 401 && !url.includes("/api/auth/login") && !url.includes("/api/auth/register")) {
            localStorage.removeItem("token");
            deleteCookie("token");
            showToast("Session expired. Please login again.", "error");
            setTimeout(() => {
                window.location.href = "/static/login.html";
            }, 1500);
            return null;
        }
        
        return response;
    } catch (err) {
        console.error("API Fetch Error:", err);
        showToast("Server connection error. Please try again.", "error");
        return null;
    }
}

// Cookie Helpers
function getCookie(name) {
    const value = `; ${document.cookie}`;
    const parts = value.split(`; ${name}=`);
    if (parts.length === 2) return parts.pop().split(';').shift();
    return null;
}

function deleteCookie(name) {
    document.cookie = `${name}=; Max-Age=-99999999; path=/`;
}

// Dark Mode Toggle Logic
function initDarkMode() {
    const toggleBtn = document.getElementById("dark-mode-toggle");
    if (!toggleBtn) return;
    
    // Check local storage preference
    const savedTheme = localStorage.getItem("theme");
    if (savedTheme === "dark") {
        document.body.classList.add("dark-theme");
        toggleBtn.innerHTML = "☀️"; // Sun icon for light mode
    } else {
        document.body.classList.remove("dark-theme");
        toggleBtn.innerHTML = "🌙"; // Moon icon for dark mode
    }
    
    toggleBtn.addEventListener("click", () => {
        document.body.classList.toggle("dark-theme");
        const isDark = document.body.classList.contains("dark-theme");
        localStorage.setItem("theme", isDark ? "dark" : "light");
        toggleBtn.innerHTML = isDark ? "☀️" : "🌙";
        showToast(isDark ? "Dark theme activated!" : "Light theme activated!", "info");
    });
}

// Dynamic Navigation Header Rendering
async function initHeader() {
    const headerElement = document.querySelector("header");
    if (!headerElement) return;
    
    // Fetch profile details to ensure auth sync
    let loggedIn = false;
    currentUser = null;
    
    const token = localStorage.getItem("token") || getCookie("token");
    if (token) {
        const response = await apiFetch("/api/auth/me");
        if (response && response.ok) {
            currentUser = await response.json();
            loggedIn = true;
        } else {
            localStorage.removeItem("token");
            deleteCookie("token");
        }
    }
    
    // Build navigation content based on role
    let navLinksHtml = "";
    
    if (!loggedIn) {
        // Public Visitor
        navLinksHtml = `
            <li><a href="/static/index.html" class="nav-link-home">Home</a></li>
            <li><a href="/static/about.html" class="nav-link-about">About</a></li>
            <li><a href="/static/contact.html" class="nav-link-contact">Contact</a></li>
            <li><a href="/static/login.html" class="btn btn-secondary btn-sm">Sign In</a></li>
            <li><a href="/static/register.html" class="btn btn-primary btn-sm">Sign Up</a></li>
        `;
    } else if (currentUser.role === "student") {
        // Student/User Links
        navLinksHtml = `
            <li><a href="/static/index.html" class="nav-link-home">Home</a></li>
            <li><a href="/static/search-books.html" class="nav-link-search">Books Catalogue</a></li>
            <li><a href="/static/dashboard-user.html" class="nav-link-dashboard">My Dashboard</a></li>
            <li><a href="/static/history.html" class="nav-link-history">Issue Logs</a></li>
            <li><a href="/static/profile.html" class="nav-link-profile">Profile</a></li>
            <li><a href="#" id="logout-link" class="btn btn-secondary btn-sm">Log Out</a></li>
        `;
    } else if (currentUser.role === "librarian") {
        // Librarian Links
        navLinksHtml = `
            <li><a href="/static/index.html" class="nav-link-home">Home</a></li>
            <li><a href="/static/dashboard-admin.html" class="nav-link-dashboard">Admin Panel</a></li>
            <li><a href="/static/manage-books.html" class="nav-link-books">Inventory</a></li>
            <li><a href="/static/issue-tracking.html" class="nav-link-issues">Borrow logs</a></li>
            <li><a href="/static/manage-users.html" class="nav-link-users">Students</a></li>
            <li><a href="/static/reports.html" class="nav-link-reports">Reports</a></li>
            <li><a href="/static/profile.html" class="nav-link-profile">Profile</a></li>
            <li><a href="#" id="logout-link" class="btn btn-secondary btn-sm">Log Out</a></li>
        `;
    }
    
    // Standard beautiful header skeleton
    headerElement.innerHTML = `
        <div class="container">
            <nav class="navbar">
                <a href="/static/index.html" class="brand serif-title">
                    <span class="brand-icon">📚</span>
                    <span>AthenaLib</span>
                </a>
                <button class="hamburger" id="hamburger-menu">☰</button>
                <ul class="nav-links" id="nav-links-menu">
                    ${navLinksHtml}
                    <li>
                        <button id="dark-mode-toggle" class="theme-toggle-btn" title="Toggle Dark/Light Mode">🌙</button>
                    </li>
                </ul>
            </nav>
        </div>
    `;
    
    // Active Tab Highlighting
    const path = window.location.pathname;
    document.querySelectorAll(".nav-links a").forEach(link => {
        const href = link.getAttribute("href");
        if (href && path.endsWith(href.replace("/static", ""))) {
            link.classList.add("active");
        }
    });
    
    // Set Mobile Hamburger Functionality
    const hamburger = document.getElementById("hamburger-menu");
    const menu = document.getElementById("nav-links-menu");
    if (hamburger && menu) {
        hamburger.addEventListener("click", () => {
            menu.classList.toggle("active");
            hamburger.innerHTML = menu.classList.contains("active") ? "✕" : "☰";
        });
    }

    // Initialize dark mode
    initDarkMode();
    
    // Logout Hook
    const logoutBtn = document.getElementById("logout-link");
    if (logoutBtn) {
        logoutBtn.addEventListener("click", async (e) => {
            e.preventDefault();
            const response = await apiFetch("/api/auth/logout", { method: "POST" });
            if (response && response.ok) {
                localStorage.removeItem("token");
                deleteCookie("token");
                showToast("Logged out successfully! See you soon.", "success");
                setTimeout(() => {
                    window.location.href = "/static/index.html";
                }, 1000);
            }
        });
    }
}

// Global Startup
document.addEventListener("DOMContentLoaded", () => {
    initHeader();
});
