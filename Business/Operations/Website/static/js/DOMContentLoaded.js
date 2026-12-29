/**
 * Bootstrap navbar accordion behavior on smaller screens: closing a parent
 * dropdown hides its submenus, and submenu parent links toggle instead of
 * navigating. DOM hooks (.navbar .dropdown, .dropdown-menu a, .submenu) and
 * the <992px breakpoint are unchanged.
 */
document.addEventListener("DOMContentLoaded", () => {
  if (window.innerWidth >= 992) return;

  // Close all inner dropdowns when a parent dropdown is closed.
  document.querySelectorAll(".navbar .dropdown").forEach((dropdown) => {
    dropdown.addEventListener("hidden.bs.dropdown", () => {
      dropdown.querySelectorAll(".submenu").forEach((submenu) => {
        submenu.style.display = "none";
      });
    });
  });

  document.querySelectorAll(".dropdown-menu a").forEach((link) => {
    link.addEventListener("click", (event) => {
      const nextElement = link.nextElementSibling;
      if (nextElement?.classList.contains("submenu")) {
        // Prevent opening the link when it needs to open a dropdown.
        event.preventDefault();
        nextElement.style.display =
          nextElement.style.display === "block" ? "none" : "block";
      }
    });
  });
});
