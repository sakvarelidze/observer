<template>
    <div class="settings-page">
        <header class="page-head">
            <h2 class="page-title">LDAP</h2>
            <p class="page-sub">optional fall-through directory auth. when configured, sign-ins that don't match a local user are tried against the directory.</p>
        </header>

        <div v-if="loading" class="page-loading">
            <LoaderBars size="md" />
        </div>

        <form v-else class="form" autocomplete="off" @submit.prevent="onSave">
            <div class="info-banner" :class="configured ? 'tone-on' : 'tone-off'">
                <span class="info-dot"></span>
                <span class="info-text">
                    <span class="info-status">{{ configured ? "configured" : "disabled" }}</span>
                    <span class="info-help">{{ configured
                        ? "sign-ins falling through local accounts will hit your directory."
                        : "leave both fields blank to keep LDAP off." }}</span>
                </span>
            </div>

            <label class="field">
                <span class="field-label">LDAP URL</span>
                <input
                    v-model="settings.ldapURL"
                    type="text"
                    class="input mono"
                    placeholder="ldap://example.com"
                    autocomplete="off"
                >
                <span class="field-help">connection URL to your directory server. supports <code>ldap://</code> or <code>ldaps://</code>. the server's certificate must be trusted by this machine.</span>
            </label>

            <label class="field">
                <span class="field-label">DN template</span>
                <input
                    v-model="settings.ldapDNTemplate"
                    type="text"
                    class="input mono"
                    placeholder="uid={username},ou=people,dc=example,dc=com"
                    autocomplete="off"
                >
                <span class="field-help">user binding template. <code>{username}</code> is replaced with whatever the user types into the login form.</span>
            </label>

            <div class="field row-toggle">
                <div class="toggle-text">
                    <span class="field-label">StartTLS</span>
                    <span class="field-help">encrypt an <code>ldap://</code> connection before sending the password. not needed with <code>ldaps://</code>.</span>
                </div>
                <Toggle v-model="settings.ldapStartTLS" aria-label="use StartTLS" />
            </div>

            <details class="help">
                <summary>how to set it up</summary>
                <p>the DN template is the bind name your directory expects, with <code>{username}</code> where the login name goes. common shapes:</p>
                <pre>OpenLDAP / FreeIPA   uid={username},ou=people,dc=example,dc=com
Active Directory     {username}@corp.example.com</pre>
                <p>LDAP users sign in without admin rights. changing these settings or clearing them signs every LDAP user out.</p>
            </details>

            <footer class="form-foot">
                <span v-if="error" class="form-error">{{ error }}</span>
                <span v-else-if="savedRecently" class="form-saved">saved</span>
                <span v-else-if="hasUnsavedChanges" class="form-unsaved">unsaved changes</span>
                <button
                    type="button"
                    class="action ghost"
                    :disabled="saving || !configured"
                    @click="clearLdap"
                >
                    clear &amp; disable
                </button>
                <button type="submit" class="action primary" :disabled="saving">
                    <span v-if="!saving">save</span>
                    <span v-else>saving…</span>
                </button>
            </footer>
        </form>
    </div>
</template>

<script>
import LoaderBars from "../LoaderBars.vue";
import unsavedChanges from "../../mixins/unsaved-changes.js";
import Toggle from "../../components/Toggle.vue";

export default {
    name: "SettingsLdap",
    components: { LoaderBars,
        Toggle },
    mixins: [ unsavedChanges ],
    beforeRouteLeave() {
        return this.confirmLeave();
    },
    data() {
        return {
            settings: {
                ldapURL: "",
                ldapDNTemplate: "",
                ldapStartTLS: false,
            },
            loading: true,
            saving: false,
            error: null,
            savedRecently: false,
            savedTimer: null,
        };
    },
    computed: {
        configured() {
            return !!this.settings.ldapURL?.trim() || !!this.settings.ldapDNTemplate?.trim();
        },
    },
    mounted() {
        this.fetchSettings();
    },
    beforeUnmount() {
        clearTimeout(this.savedTimer);
    },
    methods: {
        async fetchSettings() {
            this.loading = true;
            this.error = null;
            try {
                const { data } = await this.$root.api.get("/settings");
                const incoming = data?.data || {};
                this.settings = {
                    ldapURL: incoming.ldapURL || "",
                    ldapDNTemplate: incoming.ldapDNTemplate || "",
                    ldapStartTLS: incoming.ldapStartTLS === true || incoming.ldapStartTLS === "true",
                };
                this.markSaved();
            } catch (e) {
                this.error = e?.response?.data?.detail || e?.message || "could not load settings";
            } finally {
                this.loading = false;
            }
        },
        async onSave() {
            this.saving = true;
            this.error = null;
            this.savedRecently = false;
            try {
                await this.$root.api.post("/settings", { settings: { ...this.settings } });
                this.markSaved();
                this.savedRecently = true;
                clearTimeout(this.savedTimer);
                this.savedTimer = setTimeout(() => {
                    this.savedRecently = false;
                }, 2400);
            } catch (e) {
                this.error = e?.response?.data?.detail || e?.message || "could not save settings";
            } finally {
                this.saving = false;
            }
        },
        async clearLdap() {
            this.settings.ldapURL = "";
            this.settings.ldapDNTemplate = "";
            this.settings.ldapStartTLS = false;
            await this.onSave();
        },
    },
};
</script>

<style lang="scss" scoped>
@use "../_base" as *;

.help {
    border: 1px solid var(--border);
    border-radius: 10px;
    background: var(--bg-soft);
    padding: 10px 14px;
    font-size: 13px;
    color: var(--text-muted);

    summary {
        cursor: pointer;
        color: var(--text);
    }

    p {
        margin: 10px 0 6px;
    }

    pre {
        margin: 0;
        padding: 10px 12px;
        overflow-x: auto;
        border-radius: 8px;
        background: var(--bg);
        color: var(--text);
        font-size: 12px;
    }
}

.settings-page {
    @include v2-surface-tokens;

    color: var(--text);
    display: flex;
    flex-direction: column;
    gap: 24px;
}

.field.row-toggle {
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
        max-width: 60ch;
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

.info-banner {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 12px 16px;
    background: var(--bg-soft);
    border: 1px solid var(--border);
    border-radius: 10px;

    .info-dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: var(--text-faint);
        flex: none;
    }

    .info-text {
        display: flex;
        flex-direction: column;
        gap: 2px;
    }

    .info-status {
        font-size: 11px;
        text-transform: uppercase;
        letter-spacing: 0.1em;
        font-weight: 600;
        color: var(--text);
    }

    .info-help {
        font-size: 12px;
        color: var(--text-muted);
    }

    &.tone-on {
        border-color: hsl(142 71% 45% / 0.4);
        background: hsl(142 71% 45% / 0.06);

        .info-dot {
            background: hsl(142 71% 45%);
            box-shadow: 0 0 0 4px hsl(142 71% 45% / 0.15);
        }

        .info-status { color: theme-text(142, 71%, 75%); }
    }

    &.tone-off {
        .info-dot {
            background: var(--text-faint);
        }
    }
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

    code {
        font-family: ui-monospace, SFMono-Regular, "JetBrains Mono", Menlo,
            Monaco, Consolas, monospace;
        font-size: 11px;
        padding: 1px 5px;
        background: var(--bg-soft);
        border: 1px solid var(--border);
        border-radius: 4px;
        color: var(--text-muted);
    }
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

    &.mono {
        font-family: ui-monospace, SFMono-Regular, "JetBrains Mono", Menlo,
            Monaco, Consolas, monospace;
        font-size: 13px;
    }
}

.form-foot {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 8px;
    margin-top: 8px;

    .form-error,
    .form-saved,
    .form-unsaved {
        flex: 1;
        font-size: 12px;
    }

    .form-error { color: theme-text(0, 84%, 65%); }
    .form-saved { color: theme-text(142, 71%, 65%); }
    .form-unsaved { color: var(--text-muted); }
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
    display: inline-flex;
    align-items: center;
    gap: 6px;
    transition: background 140ms ease, color 140ms ease, border-color 140ms ease, transform 140ms ease;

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

    &.primary {
        background: hsl(142 71% 45% / 0.18);
        border-color: hsl(142 71% 45% / 0.5);
        color: theme-text(142, 71%, 70%);

        &:hover:not(:disabled) {
            background: hsl(142 71% 45% / 0.28);
            border-color: hsl(142 71% 45% / 0.75);
            color: theme-text(142, 71%, 80%);
            transform: translateY(-1px);
        }
    }
}
</style>
