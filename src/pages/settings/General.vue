<template>
    <div class="settings-page">
        <header class="page-head">
            <h2 class="page-title">General</h2>
            <p class="page-sub">core workspace settings: timezone, entry page, base URL.</p>
        </header>

        <div v-if="loading" class="page-loading">
            <LoaderBars size="md" />
        </div>

        <form v-else class="form" @submit.prevent>
            <label class="field">
                <span class="field-label">display timezone</span>
                <select v-model="userTimezone" class="input">
                    <option value="auto">auto · {{ guessTimezone }}</option>
                    <option v-for="tz in timezoneList" :key="tz.value" :value="tz.value">
                        {{ tz.name }}
                    </option>
                </select>
                <span class="field-help">how dates and times render in your dashboard.</span>
            </label>

            <label class="field">
                <span class="field-label">server timezone</span>
                <select v-model="settings.serverTimezone" class="input" @change="save('serverTimezone', $event.target.value)">
                    <option value="UTC">UTC</option>
                    <option v-for="tz in timezoneList" :key="tz.value" :value="tz.value">
                        {{ tz.name }}
                    </option>
                </select>
                <span class="field-help">used internally by the probe scheduler. utc is a safe default.</span>
            </label>

            <div class="field row-toggle">
                <div class="toggle-text">
                    <span class="field-label">search engine indexing</span>
                    <span class="field-help">when discouraged, the dashboard and status pages send a noindex directive so search engines skip them.</span>
                </div>
                <Toggle
                    :model-value="settings.searchEngineIndex"
                    aria-label="allow search engine indexing"
                    @update:model-value="save('searchEngineIndex', $event)"
                />
            </div>

            <div class="field">
                <span class="field-label">entry page</span>
                <span class="field-help">where logged-out visitors land when they hit the root URL.</span>
                <div class="radio-group">
                    <label class="radio-row">
                        <input
                            v-model="settings.entryPage"
                            type="radio"
                            name="entryPage"
                            value="dashboard"
                            @change="save('entryPage', 'dashboard')"
                        >
                        <span class="radio-label">
                            <span class="radio-title">dashboard</span>
                            <span class="radio-help">redirect to the dashboard (login required).</span>
                        </span>
                    </label>
                    <label
                        v-for="page in statusPages"
                        :key="page.slug"
                        class="radio-row"
                    >
                        <input
                            v-model="settings.entryPage"
                            type="radio"
                            name="entryPage"
                            :value="`statusPage-${page.slug}`"
                            @change="save('entryPage', `statusPage-${page.slug}`)"
                        >
                        <span class="radio-label">
                            <span class="radio-title">status page · {{ page.title }}</span>
                            <span class="radio-help">/status/{{ page.slug }}</span>
                        </span>
                    </label>
                </div>
            </div>

            <label class="field">
                <span class="field-label">primary base URL</span>
                <div class="input-action-row">
                    <input
                        v-model="settings.primaryBaseURL"
                        type="text"
                        class="input"
                        placeholder="https://"
                        pattern="https?://.+"
                        autocomplete="off"
                        @change="saveBaseUrl($event.target)"
                    >
                    <button type="button" class="action ghost" @click="autoBaseUrl">
                        auto-detect
                    </button>
                </div>
                <span class="field-help">used in notification messages and external links.</span>
            </label>

            <div v-if="$root.info?.isContainer" class="field row-toggle">
                <div class="toggle-text">
                    <span class="field-label">DNS cache (nscd)</span>
                    <span class="field-help">recommended on docker. caches DNS lookups so transient resolver hiccups don't trigger false alarms.</span>
                </div>
                <Toggle
                    :model-value="settings.nscd"
                    aria-label="DNS cache"
                    @update:model-value="save('nscd', $event)"
                />
            </div>

            <p v-if="error" class="form-error" role="alert">{{ error }}</p>
        </form>
    </div>
</template>

<script>
import dayjs from "dayjs";
import { timezoneList } from "../../util-frontend";
import LoaderBars from "../LoaderBars.vue";
import Toggle from "../../components/Toggle.vue";

export default {
    name: "SettingsGeneral",
    components: {
        LoaderBars,
        Toggle,
    },
    data() {
        return {
            settings: {
                serverTimezone: "UTC",
                searchEngineIndex: false,
                entryPage: "dashboard",
                primaryBaseURL: "",
                nscd: false,
            },
            loading: true,
            error: null,
            timezoneList: timezoneList(),
        };
    },
    computed: {
        userTimezone: {
            get() {
                return this.$root.userTimezone || "auto";
            },
            set(v) {
                this.$root.userTimezone = v;
                localStorage.timezone = v;
            },
        },
        guessTimezone() {
            return dayjs.tz.guess();
        },
        statusPages() {
            const list = this.$root.statusPageList || {};
            return Object.values(list);
        },
    },
    mounted() {
        this.fetchSettings();
    },
    methods: {
        async fetchSettings() {
            this.loading = true;
            this.error = null;
            try {
                const { data } = await this.$root.api.get("/settings");
                const incoming = data?.data || {};
                this.settings = {
                    serverTimezone: incoming.serverTimezone || "UTC",
                    searchEngineIndex: !!incoming.searchEngineIndex,
                    entryPage: incoming.entryPage || "dashboard",
                    primaryBaseURL: incoming.primaryBaseURL || "",
                    nscd: !!incoming.nscd,
                };
            } catch (e) {
                this.error = e?.response?.data?.detail || e?.message || "could not load settings";
            } finally {
                this.loading = false;
            }
        },
        autoBaseUrl() {
            this.save("primaryBaseURL", window.location.protocol + "//" + window.location.host);
        },
        saveBaseUrl(input) {
            if (!input.checkValidity()) {
                this.error = "the base URL must start with http:// or https://";
                return;
            }
            this.save("primaryBaseURL", input.value.trim());
        },
        // Every field saves on its own as soon as it changes; a failed save puts the old value back.
        async save(key, value) {
            const previous = this.settings[key];
            this.settings[key] = value;
            this.error = null;
            try {
                await this.$root.api.post("/settings", { settings: { [key]: value } });
            } catch (e) {
                this.settings[key] = previous;
                this.error = e?.response?.data?.detail || e?.message || "could not save settings";
            }
        },
    },
};
</script>

<style lang="scss" scoped>
@use "../_base" as *;

.settings-page {
    @include v2-surface-tokens;

    color: var(--text);
    display: flex;
    flex-direction: column;
    gap: 24px;
}

.page-head {
    display: flex;
    flex-direction: column;
    gap: 4px;

    .page-title {
        margin: 0;
        font-size: 22px;
        font-weight: 600;
        letter-spacing: -0.015em;
    }

    .page-sub {
        margin: 0;
        color: var(--text-muted);
        font-size: 13px;
    }
}

.page-loading {
    display: flex;
    justify-content: center;
    padding: 40px 0;
}

.form {
    display: flex;
    flex-direction: column;
    gap: 18px;
}

.field {
    display: flex;
    flex-direction: column;
    gap: 6px;
}

.field-label {
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--text-muted);
}

.field-help {
    font-size: 11px;
    color: var(--text-faint);
    line-height: 1.5;
}

.input {
    appearance: none;
    background: var(--bg-soft);
    border: 1px solid var(--border);
    border-radius: 8px;
    color: var(--text);
    font-size: 14px;
    font-family: inherit;
    padding: 10px 12px;
    transition: border-color 140ms ease, background 140ms ease, box-shadow 140ms ease;

    &::placeholder { color: var(--text-faint); }
    &:hover { border-color: var(--border-strong); }

    &:focus {
        outline: none;
        background: var(--bg-hover);
        border-color: hsl(142 71% 45%);
        box-shadow: 0 0 0 3px hsl(142 71% 45% / 0.15);
    }
}

.input-action-row {
    display: flex;
    gap: 6px;

    .input { flex: 1; }
}

.row-toggle {
    flex-direction: row;
    align-items: center;
    justify-content: space-between;
    padding: 12px 16px;
    background: var(--bg-soft);
    border: 1px solid var(--border);
    border-radius: 10px;
    gap: 16px;

    .toggle-text {
        flex: 1;
        display: flex;
        flex-direction: column;
        gap: 4px;
    }
}

.radio-group {
    display: flex;
    flex-direction: column;
    gap: 6px;
}

.radio-row {
    display: flex;
    align-items: flex-start;
    gap: 12px;
    padding: 12px 14px;
    background: var(--bg-soft);
    border: 1px solid var(--border);
    border-radius: 10px;
    cursor: pointer;
    transition: background 140ms ease, border-color 140ms ease;

    &:hover {
        background: var(--bg-hover);
        border-color: var(--border-strong);
    }

    input[type="radio"] {
        accent-color: hsl(142 71% 45%);
        margin-top: 4px;
    }

    .radio-label {
        flex: 1;
        display: flex;
        flex-direction: column;
        gap: 2px;
    }

    .radio-title {
        font-size: 13px;
        color: var(--text);
        font-weight: 500;
    }

    .radio-help {
        font-size: 11px;
        color: var(--text-faint);
    }
}

.form-error {
    margin: 0;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: theme-text(0, 84%, 65%);
}

.action {
    appearance: none;
    background: var(--bg-soft);
    border: 1px solid var(--border);
    color: var(--text-muted);
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    padding: 9px 16px;
    border-radius: 8px;
    cursor: pointer;
    text-decoration: none;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    transition: background 140ms ease, color 140ms ease, border-color 140ms ease,
        transform 140ms ease;

    &:hover:not(:disabled) {
        background: var(--bg-hover);
        border-color: var(--border-strong);
        color: var(--text);
    }

    &:disabled {
        opacity: 0.45;
        cursor: not-allowed;
    }

    &.ghost { background: transparent; }
}
</style>
