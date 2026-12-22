<template>
    <button
        type="button"
        class="toggle"
        :class="{ on: modelValue }"
        role="switch"
        :aria-checked="modelValue ? 'true' : 'false'"
        :disabled="disabled"
        @click="$emit('update:modelValue', !modelValue)"
    >
        <span class="toggle-track"><span class="toggle-thumb"></span></span>
        <span class="toggle-label">{{ modelValue ? "on" : "off" }}</span>
    </button>
</template>

<script>
export default {
    name: "Toggle",
    props: {
        modelValue: {
            type: Boolean,
            default: false,
        },
        disabled: {
            type: Boolean,
            default: false,
        },
    },
    emits: [ "update:modelValue" ],
};
</script>

<style lang="scss" scoped>
@use "../pages/_base" as *;

// Override --toggle-on on an ancestor for a different "on" hue (maintenance uses amber).
.toggle {
    appearance: none;
    background: transparent;
    border: none;
    cursor: pointer;
    display: inline-flex;
    flex-shrink: 0;
    align-items: center;
    gap: 10px;
    color: var(--text-muted);
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    padding: 0;

    .toggle-track {
        box-sizing: border-box;
        position: relative;
        width: 38px;
        height: 22px;
        background: var(--control);
        border: 1px solid var(--border);
        border-radius: 999px;
        transition: background 160ms ease, border-color 160ms ease;
    }

    .toggle-thumb {
        position: absolute;
        top: 2px;
        left: 2px;
        width: 16px;
        height: 16px;
        background: var(--text-faint);
        border-radius: 50%;
        transition: transform 220ms $v2-ease, background 160ms ease;
    }

    .toggle-label {
        min-width: 2.2em;
    }

    &.on {
        color: hsl(var(--toggle-on, 142 71%) calc(var(--text-l-sign) * 70% + var(--text-l-base)));

        .toggle-track {
            background: hsl(var(--toggle-on, 142 71%) 45% / 0.22);
            border-color: hsl(var(--toggle-on, 142 71%) 45% / 0.5);
        }

        .toggle-thumb {
            transform: translateX(16px);
            background: hsl(var(--toggle-on, 142 71%) 60%);
        }
    }

    &:disabled {
        cursor: not-allowed;
        opacity: 0.5;
    }
}
</style>
