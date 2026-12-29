/** @type {import('tailwindcss').Config} */
// CBA (independent demo) design tokens: luxury black, metallic gold, neon lime.
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        // Premium dark identity: deep black grounds, metallic gold for emphasis, neon lime for primary actions.
        // The tint scales are inverted for the dark theme: "-50" is a dark tinted surface and "-600/700/800" are
        // light enough to read on it, so every existing "bg-x-50 text-x-700" pairing keeps working.
        ground: "#08090A",
        surface: { DEFAULT: "#101114", 2: "#17191D", 3: "#1E2025" },
        brand: {
          DEFAULT: "#D6B36A", 50: "#1C1810", 100: "#262014", 200: "#3D321C", 300: "#8F7646", 400: "#E9C982",
          500: "#D6B36A", 600: "#B8944C", 700: "#E2C27E", 800: "#EBD29B", 900: "#F4E5C2",
        },
        gold: { DEFAULT: "#D6B36A", light: "#E9C982", deep: "#8F6E2F" },
        lime: { DEFAULT: "#C6FF00", 300: "#DBFF66", 400: "#D2FF3A", 500: "#C6FF00", 600: "#A9DA00", 900: "#1B2300" },
        charcoal: { DEFAULT: "#1A1C20", 950: "#050506", 900: "#0C0D0F", 800: "#1A1C20", 700: "#23262B", 600: "#2D3036", 500: "#3B3F46" },
        navy: { DEFAULT: "#131B26", 950: "#06090D", 900: "#0B1119", 800: "#131B26", 700: "#1B2635", 600: "#26354A", 500: "#3A4E68" },
        canvas: "#141519",
        line: "#26282D",
        muted: "#A3A3A0",
        ink: "#F5F3EE",
        risk: { DEFAULT: "#F0524F", 50: "#2B1314", 600: "#FF8582" },
        high: { DEFAULT: "#FF7A45", 50: "#2B180F", 600: "#FF9B70" },
        warn: { DEFAULT: "#F2AE40", 50: "#2A1F0D", 700: "#F7C46E" },
        ok: { DEFAULT: "#34C38F", 50: "#0D2219", 700: "#6BDDB0" },
      },
      fontFamily: {
        sans: ["Manrope", "Inter", "system-ui", "-apple-system", "Segoe UI", "sans-serif"],
        display: ["Manrope", "Inter", "system-ui", "sans-serif"],
        serif: ["'Cormorant Garamond'", "'Cormorant'", "Georgia", "serif"],
      },
      boxShadow: {
        card: "0 1px 0 rgba(255,255,255,0.03) inset, 0 1px 2px rgba(0,0,0,0.4)",
        lift: "0 18px 40px -20px rgba(0,0,0,0.85), 0 0 0 1px rgba(214,179,106,0.18)",
        glass: "0 30px 80px -30px rgba(0,0,0,0.9)",
        lime: "0 0 0 1px rgba(198,255,0,0.4), 0 10px 30px -10px rgba(198,255,0,0.45)",
      },
      borderRadius: { lg: "8px", xl: "10px", "2xl": "14px" },
      keyframes: {
        "fade-in": { from: { opacity: 0, transform: "translateY(4px)" }, to: { opacity: 1, transform: "none" } },
        "slide-up": { from: { opacity: 0, transform: "translateY(14px)" }, to: { opacity: 1, transform: "none" } },
        shimmer: { "100%": { transform: "translateX(100%)" } },
        pulseDot: { "0%,100%": { opacity: 1 }, "50%": { opacity: 0.35 } },
        float: { "0%,100%": { transform: "translateY(0)" }, "50%": { transform: "translateY(-10px)" } },
        sheen: { "0%": { backgroundPosition: "-200% 0" }, "100%": { backgroundPosition: "200% 0" } },
        rise: { from: { opacity: 0, transform: "translateY(24px)" }, to: { opacity: 1, transform: "none" } },
      },
      animation: { "fade-in": "fade-in .25s ease-out both", "slide-up": "slide-up .45s cubic-bezier(.2,.7,.2,1) both", "pulse-dot": "pulseDot 1.6s ease-in-out infinite",
        float: "float 7s ease-in-out infinite", "float-slow": "float 9s ease-in-out infinite", sheen: "sheen 6s linear infinite",
        rise: "rise .8s cubic-bezier(.2,.7,.2,1) both" },
    },
  },
  plugins: [],
};
