export default {

    data() {
        return {
            system: (window.matchMedia("(prefers-color-scheme: dark)").matches) ? "dark" : "light",
            userTheme: localStorage.theme || "auto",
            styleElapsedTime: localStorage.styleElapsedTime,
            primaryColor: localStorage.primaryColor || "#5cdd8b",
            accentColor: localStorage.accentColor || "#7ce8a4",
        };
    },

    mounted() {
        if (!this.styleElapsedTime) {
            this.styleElapsedTime = "no-line";
        }

        // Keep `system` in sync with the OS preference so "auto" reacts
        // live instead of being frozen at page-load time.
        const mq = window.matchMedia("(prefers-color-scheme: dark)");
        const onSystemChange = (e) => {
            this.system = e.matches ? "dark" : "light";
        };
        if (mq.addEventListener) {
            mq.addEventListener("change", onSystemChange);
        } else if (mq.addListener) {
            mq.addListener(onSystemChange);
        }

        this.applyTheme();
        this.updateThemeColorMeta();
    },

    computed: {
        theme() {
            return this.userTheme === "auto" ? this.system : this.userTheme;
        },

        isDark() {
            return this.theme === "dark";
        }
    },

    watch: {
        userTheme(to, from) {
            localStorage.theme = to;
        },

        styleElapsedTime(to, from) {
            localStorage.styleElapsedTime = to;
        },

        theme() {
            this.applyTheme();
            this.updateThemeColorMeta();
        },

        primaryColor(to) {
            localStorage.primaryColor = to;
            this.updateThemeColorMeta();
        },

        accentColor(to) {
            localStorage.accentColor = to;
        },
    },

    methods: {
        /**
         * Reflect the resolved theme onto the document root so the themed
         * CSS custom properties (defined in app.scss under
         * :root[data-theme="..."]) take effect across the whole app,
         * including teleported overlays (modals, toasts, command palette).
         * @returns {void}
         */
        applyTheme() {
            document.documentElement.setAttribute("data-theme", this.theme);
        },

        /**
         * Update the theme color meta tag
         * @returns {void}
         */
        updateThemeColorMeta() {
            if (this.theme === "dark") {
                document.querySelector("#theme-color").setAttribute("content", "#161B22");
            } else {
                document.querySelector("#theme-color").setAttribute("content", this.primaryColor);
            }
        }
    }
};

