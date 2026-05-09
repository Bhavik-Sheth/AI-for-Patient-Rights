/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: "class",
  theme: {
    extend: {
      "colors": {
        "on-secondary-fixed": "#00006e",
        "on-tertiary-fixed-variant": "#035300",
        "background": "#fff8f5",
        "surface-dim": "#e8d7cb",
        "on-secondary": "#ffffff",
        "secondary-fixed": "#e0e0ff",
        "primary-fixed-dim": "#ffb77a",
        "outline-variant": "#dbc2b0",
        "surface-container-high": "#f7e5d9",
        "surface-container-low": "#fff1e8",
        "on-secondary-container": "#1b218f",
        "on-error": "#ffffff",
        "error": "#ba1a1a",
        "primary-container": "#ff9933",
        "surface-tint": "#8f4e00",
        "on-primary-fixed": "#2e1500",
        "primary-fixed": "#ffdcc2",
        "tertiary-container": "#5dc849",
        "secondary": "#4b53bc",
        "on-primary-container": "#693800",
        "surface-bright": "#fff8f5",
        "on-tertiary": "#ffffff",
        "on-background": "#231a13",
        "on-surface": "#231a13",
        "inverse-surface": "#392e27",
        "on-primary-fixed-variant": "#6d3a00",
        "surface-container-lowest": "#ffffff",
        "tertiary": "#056e00",
        "secondary-container": "#8991fe",
        "surface-container-highest": "#f1dfd3",
        "surface-container": "#fdebdf",
        "outline": "#887364",
        "on-tertiary-fixed": "#012200",
        "inverse-primary": "#ffb77a",
        "on-primary": "#ffffff",
        "primary": "#8f4e00",
        "on-tertiary-container": "#035000",
        "error-container": "#ffdad6",
        "on-secondary-fixed-variant": "#3239a3",
        "tertiary-fixed": "#8dfc75",
        "on-error-container": "#93000a",
        "tertiary-fixed-dim": "#72de5c",
        "secondary-fixed-dim": "#bfc2ff",
        "surface-variant": "#f1dfd3",
        "on-surface-variant": "#554336",
        "surface": "#fff8f5",
        "inverse-on-surface": "#ffeee2"
      },
      "borderRadius": {
        "DEFAULT": "0.25rem",
        "lg": "0.5rem",
        "xl": "0.75rem",
        "full": "9999px"
      },
      "spacing": {
        "sm": "12px",
        "gutter": "24px",
        "lg": "40px",
        "xs": "4px",
        "margin": "32px",
        "md": "24px",
        "base": "8px",
        "xl": "64px"
      },
      "fontFamily": {
        "h3": ["Manrope"],
        "h2": ["Manrope"],
        "body-lg": ["Inter"],
        "label-caps": ["Inter"],
        "h1": ["Manrope"],
        "body-md": ["Inter"]
      },
      fontSize: {
        "h3": ["24px", { "lineHeight": "1.4", "fontWeight": "600" }],
        "h2": ["32px", { "lineHeight": "1.3", "fontWeight": "600" }],
        "body-lg": ["18px", { "lineHeight": "1.6", "fontWeight": "400" }],
        "label-caps": ["12px", { "lineHeight": "1.0", "letterSpacing": "0.05em", "fontWeight": "700" }],
        "h1": ["40px", { "lineHeight": "1.2", "letterSpacing": "-0.02em", "fontWeight": "700" }],
        "body-md": ["16px", { "lineHeight": "1.6", "fontWeight": "400" }]
      },
      keyframes: {
        "fade-in": {
          "0%": { opacity: "0", transform: "translateY(5px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        }
      },
      animation: {
        "fade-in": "fade-in 0.3s ease-out forwards",
      }
    },
  },
  plugins: [],
}
