<template>
    <div class="v2-not-found">
        <div class="v2-auth-card">
            <header class="v2-auth-brand">
                <object class="v2-auth-mark" data="/icon.svg" />
                <span class="v2-auth-name">Observer</span>
            </header>

            <div class="message">
                <p class="lead">{{ code }}</p>
                <p class="title">{{ title }}</p>
                <p class="sub">{{ message }}</p>
            </div>

            <div class="actions">
                <button v-if="retry" type="button" class="btn-primary" @click="retry">
                    try again
                </button>
                <router-link v-if="showDashboard" to="/dashboard" :class="retry ? 'btn-secondary' : 'btn-primary'">
                    back to dashboard
                </router-link>
                <button v-if="canGoBack" type="button" class="btn-secondary" @click="goBack">
                    previous page
                </button>
            </div>
        </div>
    </div>
</template>

<script>
export default {
    props: {
        code: {
            type: [ String, Number ],
            default: 404,
        },
        title: {
            type: String,
            default: "Page not found",
        },
        message: {
            type: String,
            default: "This address doesn't match anything in Observer. It may have been moved or deleted.",
        },
        retry: {
            type: Function,
            default: null,
        },
        // Public pages hide it from visitors: for them the dashboard is only a login screen.
        dashboard: {
            type: Boolean,
            default: true,
        },
    },
    computed: {
        showDashboard() {
            return this.dashboard || this.$root.loggedIn;
        },
        canGoBack() {
            return window.history.length > 1;
        },
    },
    methods: {
        goBack() {
            history.back();
        },
    },
};
</script>

<style lang="scss" scoped>
@use "./_auth" as *;

.v2-not-found { @include v2-auth-shell; }
.v2-auth-card { @include v2-auth-card; }
.v2-auth-brand { @include v2-auth-brand; }

.message {
    text-align: center;
    display: flex;
    flex-direction: column;
    gap: 4px;

    .lead {
        margin: 0;
        font-size: 56px;
        font-weight: 700;
        letter-spacing: -0.04em;
        color: var(--text);
        font-feature-settings: "tnum";
    }

    .title {
        margin: 0;
        font-size: 16px;
        font-weight: 600;
        color: var(--text);
    }

    .sub {
        margin: 0;
        font-size: 14px;
        color: var(--text-muted);
    }
}

.actions {
    display: flex;
    flex-direction: column;
    gap: 8px;
}

.btn-primary {
    @include v2-auth-button;

    text-align: center;
    text-decoration: none;
}

.btn-secondary {
    appearance: none;
    text-align: center;
    text-decoration: none;
    background: var(--bg-hover);
    border: 1px solid var(--border);
    color: var(--text-muted);
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    padding: 11px 16px;
    border-radius: 9px;
    cursor: pointer;
    transition: background 140ms ease, color 140ms ease, border-color 140ms ease;

    &:hover {
        background: var(--control);
        color: var(--text);
        border-color: var(--border-strong);
    }
}
</style>
