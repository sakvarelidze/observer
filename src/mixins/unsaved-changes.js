/**
 * Warn before leaving a settings form with unsaved edits to `this.settings`.
 * Call markSaved() after loading and after saving. The component must also
 * declare `beforeRouteLeave() { return this.confirmLeave(); }`: Vue Router
 * reads that guard from the component itself, not from mixins.
 */
export default {
    data() {
        return { savedSnapshot: null };
    },
    computed: {
        hasUnsavedChanges() {
            return this.savedSnapshot !== null && JSON.stringify(this.settings) !== this.savedSnapshot;
        },
    },
    mounted() {
        window.addEventListener("beforeunload", this.warnBeforeUnload);
    },
    beforeUnmount() {
        window.removeEventListener("beforeunload", this.warnBeforeUnload);
    },
    methods: {
        markSaved() {
            this.savedSnapshot = JSON.stringify(this.settings);
        },
        confirmLeave() {
            return !this.hasUnsavedChanges || window.confirm("You have unsaved changes. Leave without saving?");
        },
        warnBeforeUnload(event) {
            if (this.hasUnsavedChanges) {
                event.preventDefault();
                event.returnValue = "";
            }
        },
    },
};
