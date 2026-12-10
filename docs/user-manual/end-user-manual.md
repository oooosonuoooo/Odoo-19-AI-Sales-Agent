# End User Manual

## Before using the assistant

Sign in to Odoo with your own account and open the Sales application. The assistant menu is provided by the `ai_sales_agent` add-on. You must already have the separate assistant group and appropriate Sales permissions. The assistant group is not intended to grant extra Sales access.

The latest project status still has integrated add-on acceptance in progress. Use the following steps after the module is installed and the owner confirms the test build is ready.

## Ask a question

1. Open **Sales → AI Assistant**.
2. Start a new session or continue your own existing session.
3. Enter a supported request, such as asking for yesterday's confirmed order value or this month's confirmed orders.
4. Review the date range, timezone, order state, currency, and record references in the response.
5. Use pagination controls to retrieve the next page when the result indicates more records.

The total is confirmed order value including taxes. It is not invoiced revenue or payments received. If the result contains multiple currencies, each currency is shown separately.

## Ask about Odoo Sales

Ask how to create a quotation or how a quotation differs from a confirmed order. The response should cite local Sales knowledge references. A citation is supporting documentation, not live business data and not authorization to change a record.

## Create a quotation

1. Ask for a quotation using a customer, product, and quantity.
2. Resolve any customer or product clarification before proceeding.
3. Review the preview carefully: customer, item, quantity, unit of measure, Odoo unit price, taxes, currency, and estimated total.
4. Choose **Confirm** only if the preview is exactly what you intended. Choose **Cancel** to discard it.
5. Open the returned quotation reference and verify its current lines in Odoo.

The assistant does not automatically confirm the quote into a Sales order. If the Antigravity runtime or configuration is unavailable, the assistant should report an error and leave business records unchanged.

## Update a draft quotation

Select an existing draft quotation and ask for the requested product and quantity. If it is unclear whether to add to an existing line or create a separate line, answer the clarification question. Review the exact target quotation and revised quantity/price/tax/total, then confirm or cancel. The target must remain a draft quotation; stale or changed records should be rejected for a fresh preview.

## Conversation privacy

Conversation history is tied to the Odoo user and company. Do not paste secrets or real customer data into the proof-of-concept chat. Use fictional records for demonstrations. Report any response that exposes a record you cannot open through Odoo access controls.

