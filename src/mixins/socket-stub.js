import { useToast } from "vue-toastification";
import mitt from "mitt";

const toast = useToast();
const emitter = mitt();

export default {
    data() {
        return {
            emitter,
        };
    },
    methods: {
        /**
         * Show a toast based on API response.
         * @param {object} res Response object
         * @returns {void}
         */
        toastRes(res) {
            if (!res) {
                return;
            }

            // Do not show a toast if there is no message to display
            if (!res.msg && !res.msgi18n) {
                return;
            }

            let msg = res.msg;
            if (res.msgi18n) {
                const t = res.msgi18n;
                if (typeof t === "object") {
                    msg = this.$t(t.key, t.values);
                } else {
                    msg = this.$t(t);
                }
            }

            if (res.ok) {
                toast.success(msg);
            } else {
                toast.error(msg);
            }
        },

        /**
         * Show error toast.
         * @param {string} msg Message key
         * @returns {void}
         */
        toastError(msg) {
            toast.error(this.$t(msg));
        },
    },
};
