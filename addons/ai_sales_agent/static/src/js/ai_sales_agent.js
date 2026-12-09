/** @odoo-module **/

import { Component, onMounted, onPatched, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { rpc } from "@web/core/network/rpc";
import { _t } from "@web/core/l10n/translation";

const PAGINATED_TOOLS = new Set([
    "list_confirmed_sales_orders",
    "list_pending_quotations",
]);
const HIDDEN_COLUMNS = new Set(["id", "url"]);
const MAX_COLUMNS = 10;
const STORAGE_KEY = "ai_sales_agent.last_session_id";

const SUGGESTED_PROMPTS = [
    _t("What was yesterday's confirmed sales order value?"),
    _t("Show me this month's confirmed sales orders."),
    _t("Show me all pending quotations."),
    _t("What are my top five selling products this month by quantity?"),
    _t("How do I create a quotation in Odoo?"),
    _t("What is the difference between a quotation and a confirmed sales order?"),
];

function formatCell(value) {
    if (value === null || value === undefined || value === false || value === "") {
        return "—";
    }
    if (typeof value === "number") {
        return Number.isInteger(value) ? String(value) : value.toFixed(2);
    }
    if (typeof value === "boolean") {
        return value ? _t("Yes") : _t("No");
    }
    if (typeof value === "object") {
        return JSON.stringify(value).slice(0, 120);
    }
    return String(value);
}

function tableView(tableData) {
    if (!Array.isArray(tableData) || !tableData.length) {
        return null;
    }
    const columns = [];
    const seen = new Set();
    for (const row of tableData) {
        if (!row || typeof row !== "object") {
            continue;
        }
        for (const key of Object.keys(row)) {
            if (HIDDEN_COLUMNS.has(key) || seen.has(key)) {
                continue;
            }
            seen.add(key);
            columns.push(key);
            if (columns.length >= MAX_COLUMNS) {
                break;
            }
        }
        if (columns.length >= MAX_COLUMNS) {
            break;
        }
    }
    if (!columns.length) {
        return null;
    }
    const rows = tableData
        .filter((row) => row && typeof row === "object")
        .map((row) => columns.map((col) => formatCell(row[col])));
    return { columns, rows };
}

function columnLabel(key) {
    return key
        .replace(/_/g, " ")
        .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

let localIdCounter = 0;

export class AiSalesAgentChat extends Component {
    static template = "ai_sales_agent.Chat";
    static props = {
        action: { type: Object, optional: true },
        actionId: { type: Number, optional: true },
        className: { type: String, optional: true },
    };

    setup() {
        this.messagesArea = useRef("messagesArea");
        this.state = useState({
            sessionId: null,
            messages: [],
            input: "",
            loading: false,
            health: null,
            pagination: null,
            resolvedActions: {},
        });
        onMounted(() => this.boot());
        onPatched(() => this.scrollToBottom());
    }

    scrollToBottom() {
        const el = this.messagesArea.el;
        if (el) {
            el.scrollTop = el.scrollHeight;
        }
    }

    async apiCall(url, params = {}) {
        const result = await rpc(url, params);
        if (result && typeof result === "object" && result.error) {
            const err = new Error(String(result.error));
            err.isApiError = true;
            throw err;
        }
        return result;
    }

    async boot() {
        try {
            this.state.health = await this.apiCall("/ai_sales_agent/health");
        } catch {
            this.state.health = { available: false, reason: _t("Assistant service unreachable.") };
        }
        const stored = window.sessionStorage.getItem(STORAGE_KEY);
        if (stored) {
            try {
                const history = await this.apiCall("/ai_sales_agent/session/history", {
                    session_id: parseInt(stored, 10),
                });
                this.state.sessionId = history.session_id;
                this.state.messages = (history.messages || []).map((m) => this.decorate(m));
                this.refreshPagination();
                return;
            } catch {
                window.sessionStorage.removeItem(STORAGE_KEY);
            }
        }
        await this.newConversation(false);
    }

    decorate(message) {
        const copy = Object.assign({}, message);
        copy._key = copy.id ? "m" + copy.id : "l" + ++localIdCounter;
        copy._table = tableView(copy.table_data);
        copy._cards = Array.isArray(copy.summary_cards) ? copy.summary_cards : [];
        copy._citations = Array.isArray(copy.citations) ? copy.citations : [];
        copy._links = Array.isArray(copy.record_links) ? copy.record_links : [];
        copy._resolved = !!(copy.pending_action && this.state.resolvedActions[copy.pending_action.id]);
        return copy;
    }

    refreshPagination() {
        const msgs = this.state.messages;
        const last = [...msgs].reverse().find((m) => m.role === "assistant" && !m.is_error);
        if (!last || !PAGINATED_TOOLS.has(last.tool_name)) {
            this.state.pagination = null;
            return;
        }
        // Sum rows across trailing pages of the same report so offsets stay absolute.
        let offset = 0;
        let seen = false;
        for (let i = msgs.length - 1; i >= 0; i--) {
            const msg = msgs[i];
            if (msg.role !== "assistant" || msg.tool_name !== last.tool_name) {
                if (seen) {
                    break;
                }
                continue;
            }
            if (Array.isArray(msg.table_data)) {
                offset += msg.table_data.length;
                seen = true;
            }
        }
        this.state.pagination = offset > 0
            ? { tool: last.tool_name, offset, exhausted: false }
            : null;
    }

    async newConversation(announce = true) {
        try {
            const result = await this.apiCall("/ai_sales_agent/session/create", {});
            this.state.sessionId = result.session_id;
            this.state.messages = [];
            this.state.pagination = null;
            this.state.resolvedActions = {};
            window.sessionStorage.setItem(STORAGE_KEY, String(result.session_id));
            if (announce) {
                this.pushLocal({
                    role: "assistant",
                    body_text: _t("Started a new conversation. How can I help with your sales data?"),
                });
            }
        } catch (error) {
            this.pushLocal({
                role: "assistant",
                is_error: true,
                body_text: _t("Could not start a new conversation. Please refresh and try again."),
            });
        }
    }

    pushLocal(message) {
        this.state.messages = [...this.state.messages, this.decorate(message)];
    }

    async sendMessage() {
        const text = (this.state.input || "").trim();
        if (!text || this.state.loading || !this.state.sessionId) {
            return;
        }
        this.state.input = "";
        this.pushLocal({ role: "user", body_text: text });
        this.state.loading = true;
        try {
            const result = await this.apiCall("/ai_sales_agent/chat", {
                session_id: this.state.sessionId,
                message: text,
                request_id: (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + "-" + Math.random()),
            });
            for (const msg of result.messages || []) {
                this.state.messages = [...this.state.messages, this.decorate(msg)];
            }
            this.refreshPagination();
        } catch (error) {
            this.pushLocal({
                role: "assistant",
                is_error: true,
                body_text: _t("The assistant did not respond. Please try again."),
            });
        } finally {
            this.state.loading = false;
        }
    }

    onInputKeydown(event) {
        if (event.key === "Enter" && !event.shiftKey) {
            event.preventDefault();
            this.sendMessage();
        }
    }

    useSuggestion(prompt) {
        this.state.input = prompt;
        this.sendMessage();
    }

    async confirmAction(message) {
        const action = message.pending_action;
        if (!action || this.state.loading) {
            return;
        }
        this.state.loading = true;
        try {
            const result = await this.apiCall("/ai_sales_agent/action/confirm", {
                session_id: this.state.sessionId,
                action_id: action.id,
                token: action.token,
            });
            this.state.resolvedActions[action.id] = true;
            for (const msg of result.messages || []) {
                this.state.messages = [...this.state.messages, this.decorate(msg)];
            }
            this.refreshResolved(message);
        } catch {
            this.pushLocal({
                role: "assistant",
                is_error: true,
                body_text: _t("The confirmation request failed. Please try again."),
            });
        } finally {
            this.state.loading = false;
        }
    }

    async cancelAction(message) {
        const action = message.pending_action;
        if (!action || this.state.loading) {
            return;
        }
        this.state.loading = true;
        try {
            const result = await this.apiCall("/ai_sales_agent/action/cancel", {
                session_id: this.state.sessionId,
                action_id: action.id,
                token: action.token,
            });
            this.state.resolvedActions[action.id] = true;
            for (const msg of result.messages || []) {
                this.state.messages = [...this.state.messages, this.decorate(msg)];
            }
            this.refreshResolved(message);
        } catch {
            this.pushLocal({
                role: "assistant",
                is_error: true,
                body_text: _t("The cancellation request failed. Please try again."),
            });
        } finally {
            this.state.loading = false;
        }
    }

    refreshResolved(message) {
        message._resolved = true;
        this.state.messages = [...this.state.messages];
    }

    async loadMore() {
        const pagination = this.state.pagination;
        if (!pagination || pagination.exhausted || !this.state.sessionId) {
            return;
        }
        try {
            const result = await this.apiCall("/ai_sales_agent/report/page", {
                session_id: this.state.sessionId,
                offset: pagination.offset,
            });
            const records = result.records || [];
            if (records.length) {
                this.pushLocal({
                    role: "assistant",
                    body_text: _t("Additional records (%s).", records.length),
                    table_data: records,
                    record_links: result.record_links || [],
                    tool_name: pagination.tool,
                });
            }
            if (result.next_offset === null || result.next_offset === undefined || !records.length) {
                this.state.pagination = null;
            } else {
                pagination.offset = pagination.offset + records.length;
            }
        } catch {
            this.state.pagination.exhausted = true;
            this.pushLocal({
                role: "assistant",
                is_error: true,
                body_text: _t("No further pages are available for this report."),
            });
        }
    }

    openRecord(url) {
        if (!url) {
            return;
        }
        try {
            const hash = url.includes("#") ? url.split("#")[1] : "";
            const params = new URLSearchParams(hash);
            const resId = parseInt(params.get("id"), 10);
            const resModel = params.get("model");
            if (resId && resModel) {
                this.env.services.action.doAction({
                    type: "ir.actions.act_window",
                    name: resModel,
                    res_model: resModel,
                    res_id: resId,
                    views: [[false, "form"]],
                    target: "current",
                });
                return;
            }
        } catch {
            // fall through to plain navigation
        }
        window.location.href = url;
    }

    citationUrl(citation) {
        const url = citation && citation.source_url ? String(citation.source_url) : "";
        return /^https?:\/\//i.test(url) ? url : null;
    }

    columnLabel = columnLabel;
    suggestedPrompts = SUGGESTED_PROMPTS;
}

registry.category("actions").add("ai_sales_agent.chat", AiSalesAgentChat);
