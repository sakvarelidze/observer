// Form <-> API mapping for the mongodb, rabbitmq, snmp and manual types,
// shared by the add, edit and clone flows.

export const EXTRA_TYPES = [ "mongodb", "rabbitmq", "snmp", "manual" ];

/**
 * Form fields for the extra types, from a camelCased API monitor (or none).
 * @param {object} m Monitor (omit for an empty form)
 * @returns {object} Form fields
 */
export function typeFormFields(m = {}) {
    return {
        databaseConnectionString: m.databaseConnectionString ?? "",
        databaseQuery: m.databaseQuery ?? "",
        jsonPath: m.jsonPath ?? "",
        jsonPathOperator: m.jsonPathOperator ?? "==",
        expectedValue: m.expectedValue ?? "",
        rabbitmqNodesText: (m.rabbitmqNodes ?? []).join("\n"),
        rabbitmqUsername: m.rabbitmqUsername ?? "",
        rabbitmqPassword: m.rabbitmqPassword ?? "",
        snmpOid: m.snmpOid ?? "",
        snmpCommunity: m.snmpCommunity ?? "public",
        manualStatus: m.manual_status ?? null,
    };
}

/**
 * Snake_case payload fields for the form's type.
 * @param {object} f Form
 * @returns {object} Payload fields
 */
export function typePayload(f) {
    const text = (v) => v?.trim() || null;
    const check = {
        json_path: text(f.jsonPath),
        json_path_operator: f.jsonPathOperator || "==",
        expected_value: text(f.expectedValue),
    };
    switch (f.type) {
        case "mongodb":
            return {
                database_connection_string: f.databaseConnectionString.trim(),
                database_query: text(f.databaseQuery),
                ...check,
            };
        case "rabbitmq":
            return {
                rabbitmq_nodes: f.rabbitmqNodesText.split("\n").map(s => s.trim()).filter(Boolean),
                rabbitmq_username: text(f.rabbitmqUsername),
                rabbitmq_password: f.rabbitmqPassword || null,
            };
        case "snmp":
            return {
                hostname: f.hostname.trim(),
                port: f.port,
                snmp_oid: f.snmpOid.trim(),
                snmp_community: f.snmpCommunity || "public",
                ...check,
            };
        case "manual":
            return { manual_status: f.manualStatus };
        default:
            return {};
    }
}

/**
 * Whether the required fields of an extra type are filled in.
 * @param {object} f Form
 * @returns {boolean} Valid
 */
export function typeFieldsValid(f) {
    switch (f.type) {
        case "mongodb":
            return !!f.databaseConnectionString?.trim();
        case "rabbitmq":
            return f.rabbitmqNodesText.split("\n").some(s => s.trim());
        case "snmp":
            return !!f.hostname?.trim() && !!f.snmpOid?.trim() && Number.isFinite(f.port);
        case "manual":
            return true;
        default:
            return false;
    }
}

/**
 * Parse the headers textarea ("Name: value" per line, # comments) into an object.
 * @param {string} text Raw textarea contents
 * @returns {object|null} Header map, or null when the textarea is empty
 */
export function parseHeaders(text) {
    const txt = (text || "").trim();
    if (!txt) {
        return null;
    }
    const out = {};
    for (const line of txt.split(/\r?\n/)) {
        const t = line.trim();
        if (!t || t.startsWith("#")) {
            continue;
        }
        const idx = t.indexOf(":");
        if (idx <= 0) {
            continue;
        }
        const key = t.slice(0, idx).trim();
        const value = t.slice(idx + 1).trim();
        if (key) {
            out[key] = value;
        }
    }
    return out;
}
