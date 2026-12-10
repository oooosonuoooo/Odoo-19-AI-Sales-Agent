# Odoo 19 Community Compatibility & Low-Resource Install Report (`ODOO-001`)

**Owner:** `antigravity-01`  
**Status:** Verified against upstream Odoo `19.0` source  
**Pinned Source Commit:** [`b2d91ae393ddf57ebb0acc9e6062cf581a35c983`](https://github.com/odoo/odoo/commit/b2d91ae393ddf57ebb0acc9e6062cf581a35c983) (`refs/heads/19.0`)  
**Developer Attribution:** Odoo AI Sales Agent — Developed by Tuhin Das

---

## 1. Python and PostgreSQL Compatibility (Verified in `odoo/release.py` & `requirements.txt`)

From [`odoo/release.py`](https://github.com/odoo/odoo/blob/b2d91ae393ddf57ebb0acc9e6062cf581a35c983/odoo/release.py):
- `version_info = (19, 0, 0, FINAL, 0, '')` (`19.0`, LGPL-3)
- `MIN_PY_VERSION = (3, 10)`, `MAX_PY_VERSION = (3, 14)`
- `MIN_PG_VERSION = 13`

From [`requirements.txt`](https://github.com/odoo/odoo/blob/b2d91ae393ddf57ebb0acc9e6062cf581a35c983/requirements.txt):
- Explicit dependency pins exist for Python 3.11, 3.12 (Ubuntu Noble), 3.13 (Debian Trixie), and 3.14 (Ubuntu Resolute), including `psycopg2==2.9.9` (3.12) / `2.9.10` (3.13+), `lxml`, `Werkzeug==3.0.1` (3.12+), `libsass==0.22.0`, `reportlab`, `python-ldap`, `Pillow`, `cryptography==42.0.8`.
- **Host Compatibility Assessment:**
  - Host PostgreSQL cluster is 18.7 (`>= 13` supported), and cached Docker images `postgres:18-alpine` (304 MB) and `postgres:18.7-bookworm` (458 MB) are already locally available.
  - Host Python interpreters available without `sudo`: Python `3.11.15`, `3.12.13` (via `uv`), `3.13.15`, `3.14.10`, plus `libxml2-dev`, `libldap-dev`, `libpq5`, `libsasl2-2`, `libxslt1.1`.

---

## 2. Verified Odoo 19 Sales & UoM Model Changes (Preventing Legacy Bugs)

Inspection of the pinned Odoo `19.0` source confirmed critical schema changes relative to older Odoo versions:

| Model | Odoo 19 Field / Method | Legacy Trap Avoided | Source Evidence |
|---|---|---|---|
| `sale.order` | `state` (`draft`, `sent`, `sale`, `cancel`) + `locked` (`Boolean`) | Legacy `'done'` state is gone; locked confirmed orders keep `state='sale'` and `locked=True` | `addons/sale/models/sale_order.py#L26-L82` |
| `sale.order` | `date_order` + `_prepare_confirmation_values()` | Confirmation sets `state='sale'` and `date_order=fields.Datetime.now()`; SQL check enforces `date_order IS NOT NULL` when `state='sale'` | `addons/sale/models/sale_order.py#L42-L97,L1233-L1244` |
| `sale.order` | `amount_untaxed`, `amount_tax`, `amount_total`, `currency_id`, `company_id`, `fiscal_position_id` | Monetary totals are tax-excluded/tax/tax-included in order `currency_id`; never sum unlike currencies without explicit `res.currency._convert` | `addons/sale/models/sale_order.py#L233-L235,L527-L529`; `odoo/addons/base/models/res_currency.py#L284-L303` |
| `sale.order.line` | `product_uom_id` (Many2one `uom.uom`), `product_uom_qty`, `allowed_uom_ids` | **NOT** `product_uom` | `addons/sale/models/sale_order_line.py#L127-L138` |
| `sale.order.line` | `tax_ids` (Many2many `account.tax`) | **NOT** `tax_id` | `addons/sale/models/sale_order_line.py#L162-L170` |
| `sale.order.line` | `display_type`, `is_downpayment`, `is_expense`, `price_subtotal`, `price_tax`, `price_total` | Must filter `display_type = False` for product quantity rankings | `addons/sale/models/sale_order_line.py#L63-L201` |
| `uom.uom` | `relative_uom_id`, `relative_factor`, `factor`, `parent_path`, `_has_common_reference(other_uom)`, `_compute_quantity(qty, to_unit, round=False)` | **`uom.category` / `uom.category_id` was removed in Odoo 19!** Always use `_has_common_reference()` instead of `.category_id` | `addons/uom/models/uom_uom.py#L17-L45,L144-L173,L215-L227` |
| `product.template` / `product.product` | `type` (`consu`, `service`, `combo`), `uom_id`, `uom_ids` (Packagings), `list_price` / `lst_price`, `active`, `sale_ok`, `default_code` | `product.packaging` merged into `uom.uom` / `uom_ids` on template | `addons/product/models/product_template.py#L59-L128`; `addons/product/models/product_product.py#L35-L60` |
| Security (`sale`) | `sales_team.group_sale_salesman`, `group_sale_salesman_all_leads`, `group_sale_manager` + `ir.rule` (`sale_order_comp_rule`, `sale_order_personal_rule`, `sale_order_see_all`) | Personal rule restricts salesmen to `['|', ('user_id','=',user.id), ('user_id','=',False)]`; `res.partner` is read-only for salesmen | `addons/sale/security/ir.model.access.csv`; `addons/sale/security/ir_rules.xml` |

### Defects Caught During `ODOO-001` Audit
1. **`addons/ai_sales_agent/services/sales_tools.py:307` (`top_selling_products`)**: References `line_uom.category_id != base_uom.category_id`, which raises `AttributeError` in Odoo 19 because `uom.uom` no longer has `category_id`. Must use `not line_uom._has_common_reference(base_uom)` (verified in `addons/uom/models/uom_uom.py#L215-L227`).
2. **`addons/ai_sales_agent/services/sales_tools.py:142` (`_order_record`)**: Calls `datetime.strptime(when, "%Y-%m-%d %H:%M:%S")` on `read(["date_order"])` output; Odoo ORM `read()` returns Python `datetime` objects for `Datetime` fields (strings only appear over JSON/XML-RPC). Must accept both `datetime` and `str`.
3. **`addons/ai_sales_agent/tests/test_rag_engine.py:116`**: Fails after new knowledge files (`04_quotation_creation.md`) were added to `addons/ai_sales_agent/knowledge/` without adjusting corpus titles/chunk ranking expectations.

---

## 3. Low-Resource Isolated Install Path Recommendation

Host memory constraints (~1.6–1.7 GiB free RAM, 4 cores, no passwordless `sudo`) require minimal footprint and strict isolation from existing host Postgres (`5432`), `n8n` (`5678`), `open-webui` (`3000`), and `avant-postgres-1` (`54329`):

- **Database:** Run the already-cached `postgres:18-alpine` (304 MB) container on an isolated Docker bridge network (`odoo_internal`) with no public port exposure (`compose.yaml`).
- **Odoo 19 Application Runtime (Primary vs. Fallback):**
  - **Primary (`compose.yaml`):** Official `odoo:19.0` image (`proxy_mode = True`, `list_db = False`, `without_demo = True`, bound strictly to `127.0.0.1:8069`), tuned down to `workers = 0` or `1` and `limit_memory_soft = 536870912` (~512 MB) to stay comfortably within available host RAM.
  - **Observed Docker Hub Bottleneck & Native Fallback:** Multiple concurrent `docker pull odoo:19` / `odoo:19.0` commands have stalled for >25 minutes on this host without completing image download, whereas `git clone --depth 1` from GitHub completes in seconds (~1–2 MB/s). If Docker Hub blob transfer continues to fail/stall, deploy Odoo `19.0` via shallow Git checkout (`b2d91ae393ddf57ebb0acc9e6062cf581a35c983`) inside a dedicated Python 3.12 `uv` virtual environment connecting over loopback (`127.0.0.1:5439`) to the isolated `postgres:18-alpine` Docker container.
- **AI Runtime Boundary:** Keep `antigravity_worker` outside Odoo/Postgres containers on the host, communicating over an HMAC-SHA256-authenticated Unix domain socket (`runtime/sockets/antigravity.sock`) with `bwrap` sandboxing and scrubbed environment variables.
