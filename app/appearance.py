"""Expose Streamlit's native theme choice from SolarCast's sidebar."""

import streamlit as st


_appearance_switch = st.components.v2.component(
    "solarcast_appearance",
    isolate_styles=False,
    html="""
    <button class="sc-appearance-toggle" type="button">
        <span class="sc-appearance-icon" aria-hidden="true"></span>
        <span class="sc-appearance-label"></span>
    </button>
    """,
    js="""
    export default function ({ parentElement }) {
        const button = parentElement.querySelector(".sc-appearance-toggle");
        const icon = button.querySelector(".sc-appearance-icon");
        const label = button.querySelector(".sc-appearance-label");
        const app = button.closest('[data-testid="stApp"]');
        const root = document.documentElement;
        const nextFrame = () => new Promise(resolve => requestAnimationFrame(resolve));

        const targetTheme = () => getComputedStyle(app).colorScheme === "dark" ? "light" : "dark";
        function updateButton() {
            const target = targetTheme();
            icon.textContent = target === "light" ? "☼" : "☾";
            label.textContent = target === "light" ? "Light mode" : "Dark mode";
            button.title = `Switch to ${target} mode`;
            button.setAttribute("aria-label", button.title);
        }

        // Reuse the native selection so widgets, charts, and the saved browser preference agree.
        async function switchTheme() {
            const menu = document.querySelector('[data-testid="stMainMenuButton"]');
            if (!menu || button.hasAttribute("aria-busy")) return;
            const target = targetTheme();
            button.setAttribute("aria-busy", "true");
            root.dataset.solarcastThemeSwitching = "";
            try {
                if (menu.getAttribute("aria-expanded") !== "true") menu.click();
                for (let frame = 0; frame < 12; frame++) {
                    await nextFrame();
                    const name = target === "light" ? "Light" : "Dark";
                    const option = document.querySelector(
                        `[data-testid="stMainMenuItem-theme-${name}"][role="menuitemradio"]`
                    );
                    if (!option) continue;
                    option.click();
                    await nextFrame();
                    if (menu.getAttribute("aria-expanded") === "true") menu.click();
                    await nextFrame();
                    updateButton();
                    button.focus({ preventScroll: true });
                    break;
                }
            } finally {
                delete root.dataset.solarcastThemeSwitching;
                button.removeAttribute("aria-busy");
            }
        }

        updateButton();
        button.addEventListener("click", switchTheme);
        const observer = new MutationObserver(updateButton);
        observer.observe(app, { attributes: true, attributeFilter: ["class", "style"] });
        return () => {
            button.removeEventListener("click", switchTheme);
            observer.disconnect();
        };
    }
    """,
)


def render_appearance_switch():
    _appearance_switch(key="solarcast_appearance")
