# Fictional Sales fixture

The pure-Python fixture specification contains deterministic fictional inputs.
Its independent calculator uses integer cents and does not connect to Odoo.
The optional date argument makes the expected reports reproducible.

The seed script is idempotent by stable Odoo external identifiers. It creates
two isolated companies and salesperson users, 20 customers, 30 product
templates, 31 product variants, 100 confirmed orders, 30 draft quotations,
5 sent quotations, and 5 cancelled quotations. The fixture includes US and
German company addresses for country-bound taxes, two similarly named
customers, two Product B variants, cross-company users, USD/EUR records,
10% sale tax, a discount, and a compatible Pack of 6 UoM.
All email addresses use the reserved example.invalid domain. Expected order
totals use integer cents with the fixture tax/discount inputs.

Run it only against the isolated local project database after Odoo base and
sale_management are installed. It uses standard Odoo models, so it can run
before the custom addon is installed. From the repository root:

    docker compose run --rm -T \
      -v "$PWD/demo:/mnt/demo:ro" \
      -e AI_SALES_DEMO_PATH=/mnt/demo \
      odoo odoo shell -d odoo19_ai_sales_demo < demo/seed_demo.py

The script uses the superuser environment provided by Odoo shell, commits its
own transaction, and prints actual ORM counts alongside independently
calculated expected metrics. Run it a second time and compare the actual
counts to verify that the external-ID upserts did not add duplicates. It
does not install demo data in production or modify records outside its stable
fixture external IDs.

To inspect expected figures for a reference date without starting Odoo:

    python3 demo/expected_metrics.py --date 2026-12-09

Compare actual ORM reporting with the independent calculator using each
seeded salesperson's restricted Odoo environment:

    docker compose run --rm -T \
      -v "$PWD/demo:/mnt/demo:ro" \
      -e AI_SALES_DEMO_PATH=/mnt/demo \
      odoo odoo shell -d odoo19_ai_sales_demo < demo/verify_sales_tools.py

The salesperson users are restricted to one demo company each and receive the
standard Salesperson group. Assigning the fictional country addresses can
cause Odoo to install its matching free localization modules. The seed does
not set or print passwords.
